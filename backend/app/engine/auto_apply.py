import base64
import json
import os
from pathlib import Path
import tempfile
from typing import Any
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup
import httpx
from loguru import logger

from app.core.config import get_settings
from app.engine.matcher import _resolve_llm_api_key
from app.engine.resume_parser import extract_profile_insights
from app.engine.url_security import validate_external_url
from app.models.entities import CandidateProfile, CandidateSkill, User


def detect_ats_platform(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if "greenhouse.io" in host:
        return "greenhouse"
    if "lever.co" in host:
        return "lever"
    if "ashbyhq.com" in host:
        return "ashby"
    if "workable.com" in host:
        return "workable"
    if "smartrecruiters.com" in host:
        return "smartrecruiters"
    if "recruitee.com" in host:
        return "recruitee"
    if "personio." in host:
        return "personio"
    if "linkedin.com" in host:
        return "linkedin"
    return "generic"


def _resolved_candidate_links(profile: CandidateProfile | None) -> tuple[str, str, str]:
    resume_text = (profile.resume_text if profile else "") or ""
    insights = extract_profile_insights(resume_text) if resume_text else {}
    linkedin = ((profile.linkedin_url if profile and profile.linkedin_url else None) or insights.get("linkedin_url") or "").strip()
    github = ((profile.github_url if profile and profile.github_url else None) or insights.get("github_url") or "").strip()
    portfolio = ((profile.portfolio_url if profile and profile.portfolio_url else None) or insights.get("portfolio_url") or "").strip()
    return linkedin, github, portfolio


def _guess_field_value(
    field_name: str,
    field_label: str,
    user: User,
    profile: CandidateProfile | None,
) -> str:
    text = f"{field_name} {field_label}".lower()
    full_name = (user.full_name or user.email.split("@")[0]).strip()
    parts = full_name.split(None, 1)
    first_name = parts[0] if parts else full_name
    last_name = parts[1] if len(parts) > 1 else ""
    linkedin, github, portfolio = _resolved_candidate_links(profile)

    if "first" in text and "name" in text:
        return first_name
    if "last" in text and "name" in text:
        return last_name or first_name
    if "full" in text and "name" in text or text.strip() == "name":
        return full_name
    if "email" in text:
        return user.email
    if "phone" in text or "mobile" in text or "tel" in text:
        return (profile.phone if profile and profile.phone else "") or ""
    if "linkedin" in text:
        return linkedin
    if "github" in text:
        return github or portfolio
    if "portfolio" in text or "website" in text or "personal" in text or "blog" in text:
        return portfolio or github
    if "url" in text or "link" in text:
        return portfolio or linkedin or github
    if "location" in text or "city" in text or "address" in text:
        return (profile.location if profile and profile.location else "") or ""
    if "years" in text and "experience" in text:
        return str(profile.experience_years if profile else 0)
    return ""


async def _answer_custom_questions_with_llm(
    questions: list[dict[str, Any]],
    user: User,
    profile: CandidateProfile | None,
    skills: list[CandidateSkill],
) -> dict[str, str]:
    api_key = _resolve_llm_api_key()
    if not api_key or not questions:
        return {}
    settings = get_settings()
    linkedin, github, portfolio = _resolved_candidate_links(profile)
    try:
        from litellm import acompletion

        skill_str = ", ".join(s.name for s in skills)
        resp = await acompletion(
            model=settings.LLM_MODEL,
            api_key=api_key,
            temperature=0.2,
            max_tokens=500,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Answer job application form fields concisely and truthfully from the candidate profile. "
                        "Use only exact verified URLs provided for LinkedIn, GitHub, and Portfolio. "
                        "Return JSON mapping each field key to its suggested value."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Candidate: {user.full_name} ({user.email})\n"
                        f"Phone: {profile.phone if profile else ''}\n"
                        f"Location: {profile.location if profile else ''}\n"
                        f"LinkedIn: {linkedin}\n"
                        f"GitHub: {github}\n"
                        f"Portfolio: {portfolio}\n"
                        f"Headline: {profile.headline if profile else ''}\n"
                        f"Experience years: {profile.experience_years if profile else 0}\n"
                        f"Skills: {skill_str}\n"
                        f"Resume excerpt: {(profile.resume_text or '')[:2500] if profile else ''}\n"
                        f"Questions: {json.dumps(questions)}"
                    ),
                },
            ],
        )
        parsed = json.loads(resp.choices[0].message.content or "{}")
        return {str(k): str(v) for k, v in parsed.items()} if isinstance(parsed, dict) else {}
    except Exception as exc:
        logger.warning(f"LLM custom form answer generation skipped: {exc}")
        return {}


async def inspect_application_form(
    url: str,
    user: User,
    profile: CandidateProfile | None,
    skills: list[CandidateSkill],
    *,
    custom_answers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Inspect a job application URL and construct a step-by-step form-fill plan."""
    safe_url = validate_external_url(url.strip())
    platform = detect_ats_platform(safe_url)
    html_text = ""

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                safe_url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; AutonomousJobAgent/1.0)"},
                follow_redirects=True,
            )
            if resp.status_code < 400:
                html_text = resp.text[: 2 * 1024 * 1024]
    except Exception as exc:
        logger.info(f"Direct form HTML inspect fallback for {safe_url}: {exc}")

    soup = BeautifulSoup(html_text or "", "html.parser")
    # Follow embedded ATS iframes (Greenhouse/Ashby embeds often put the form inside an iframe)
    for iframe in soup.find_all("iframe", src=True):
        iframe_src = str(iframe.get("src") or "").strip()
        if iframe_src.startswith(("http://", "https://")) and any(
            d in iframe_src.lower()
            for d in ("greenhouse.io", "lever.co", "ashbyhq.com", "workable.com", "smartrecruiters.com", "recruitee.com")
        ):
            try:
                async with httpx.AsyncClient(timeout=12.0) as client:
                    if_resp = await client.get(
                        validate_external_url(iframe_src),
                        headers={"User-Agent": "Mozilla/5.0 (compatible; AutonomousJobAgent/1.0)"},
                        follow_redirects=True,
                    )
                    if if_resp.status_code < 400 and "<input" in if_resp.text.lower():
                        soup = BeautifulSoup(if_resp.text[: 2 * 1024 * 1024], "html.parser")
                        safe_url = str(if_resp.url)
                        platform = detect_ats_platform(safe_url)
                        break
            except Exception:
                continue

    detected_fields: list[dict[str, Any]] = []
    unresolved_questions: list[dict[str, Any]] = []

    for idx, elem in enumerate(soup.select("input, textarea, select")):
        tag = elem.name
        input_type = str(elem.get("type") or ("textarea" if tag == "textarea" else "text")).lower()
        if input_type in {"hidden", "submit", "button", "reset", "checkbox"}:
            continue
        name = str(elem.get("name") or elem.get("id") or f"field_{idx}")
        label_text = ""
        elem_id = elem.get("id")
        if elem_id:
            lbl = soup.find("label", attrs={"for": elem_id})
            if lbl:
                label_text = lbl.get_text(" ", strip=True)
        if not label_text:
            label_text = str(elem.get("aria-label") or elem.get("placeholder") or name)

        if input_type == "file":
            detected_fields.append(
                {
                    "key": name,
                    "label": label_text or "Resume Upload",
                    "type": "file",
                    "selector": f"#{elem_id}" if elem_id else f'input[name="{name}"]',
                    "value": (profile.resume_filename if profile else None) or "resume.pdf",
                }
            )
            continue

        guessed = (custom_answers or {}).get(name) or _guess_field_value(
            name, label_text, user, profile
        )
        field_item = {
            "key": name,
            "label": label_text,
            "type": input_type,
            "selector": f"#{elem_id}" if elem_id else f'{tag}[name="{name}"]',
            "value": guessed,
        }
        detected_fields.append(field_item)
        if not guessed:
            unresolved_questions.append({"key": name, "label": label_text, "type": input_type})

    # Provide canonical ATS template steps when JS-rendered forms hide inputs from static HTML
    if not detected_fields:
        full_name = (user.full_name or user.email.split("@")[0]).strip()
        parts = full_name.split(None, 1)
        linkedin, github, portfolio = _resolved_candidate_links(profile)
        detected_fields = [
            {"key": "first_name", "label": "First Name", "type": "text", "selector": 'input[name*="first"]', "value": parts[0]},
            {"key": "last_name", "label": "Last Name", "type": "text", "selector": 'input[name*="last"]', "value": parts[1] if len(parts) > 1 else parts[0]},
            {"key": "email", "label": "Email", "type": "email", "selector": 'input[type="email"]', "value": user.email},
            {"key": "phone", "label": "Phone", "type": "tel", "selector": 'input[type="tel"]', "value": (profile.phone if profile else "") or ""},
            {"key": "linkedin", "label": "LinkedIn URL", "type": "url", "selector": 'input[name*="linkedin"]', "value": linkedin},
            {"key": "github", "label": "GitHub URL", "type": "url", "selector": 'input[name*="github"]', "value": github},
            {"key": "portfolio", "label": "Portfolio / Website", "type": "url", "selector": 'input[name*="portfolio"], input[name*="website"]', "value": portfolio},
            {"key": "resume", "label": "Resume File", "type": "file", "selector": 'input[type="file"]', "value": (profile.resume_filename if profile else None) or "Upload PDF/DOCX in Profile"},
        ]

    if unresolved_questions:
        llm_answers = await _answer_custom_questions_with_llm(
            unresolved_questions[:10], user, profile, skills
        )
        for item in detected_fields:
            if not item["value"] and item["key"] in llm_answers:
                item["value"] = llm_answers[item["key"]]

    steps = [{"step": 1, "action": "navigate", "detail": f"Open {safe_url} ({platform})", "status": "planned"}]
    for f in detected_fields:
        steps.append(
            {
                "step": len(steps) + 1,
                "action": "upload_resume" if f["type"] == "file" else "fill_field",
                "key": f["key"],
                "label": f["label"],
                "selector": f["selector"],
                "value": f["value"],
                "status": "planned",
            }
        )
    steps.append(
        {
            "step": len(steps) + 1,
            "action": "submit",
            "detail": "Submit application form (or pause for human review)",
            "status": "planned",
        }
    )

    return {
        "url": safe_url,
        "platform": platform,
        "fields": detected_fields,
        "steps": steps,
    }


def _resolve_raw_browserless_secret(user_browserless_secret: str | None = None) -> tuple[str | None, str]:
    """Return (secret_or_ws_url, source) where source is 'user' | 'env' | 'none'."""
    candidate = (user_browserless_secret or "").strip()
    if candidate:
        return candidate, "user"
    settings = get_settings()
    if settings.PLAYWRIGHT_WS_ENDPOINT.strip():
        return settings.PLAYWRIGHT_WS_ENDPOINT.strip(), "env"
    if settings.BROWSERLESS_API_KEY.strip():
        return settings.BROWSERLESS_API_KEY.strip(), "env"
    return None, "none"


def resolve_playwright_ws_endpoint(user_browserless_secret: str | None = None) -> str | None:
    """Resolve Browserless v2 or custom Playwright WebSocket endpoint."""
    candidate, _ = _resolve_raw_browserless_secret(user_browserless_secret)
    if not candidate:
        return None
    if candidate.startswith(("ws://", "wss://")):
        return candidate
    if candidate.startswith(("http://", "https://")):
        parsed = urlparse(candidate)
        scheme = "wss" if parsed.scheme == "https" else "ws"
        query = f"?{parsed.query}" if parsed.query else ""
        return f"{scheme}://{parsed.netloc}{parsed.path}{query}"
    return f"wss://production-sfo.browserless.io?token={candidate}"


def resolve_browserless_function_url(user_browserless_secret: str | None = None) -> str | None:
    """Resolve Browserless v2 HTTPS /function endpoint for serverless environments."""
    candidate, _ = _resolve_raw_browserless_secret(user_browserless_secret)
    if not candidate:
        return None
    if not candidate.startswith(("ws://", "wss://", "http://", "https://")):
        return f"https://production-sfo.browserless.io/function?token={candidate}"
    parsed = urlparse(candidate)
    if "browserless.io" not in (parsed.hostname or "").lower():
        return None
    token = parse_qs(parsed.query).get("token", [""])[0]
    if not token:
        return None
    return f"https://{parsed.netloc}/function?token={token}"


def get_playwright_diagnostics(user_browserless_secret: str | None = None) -> dict[str, Any]:
    """Return non-secret diagnostics for Playwright & Browserless auto-apply readiness."""
    raw_secret, source = _resolve_raw_browserless_secret(user_browserless_secret)
    ws_endpoint = resolve_playwright_ws_endpoint(user_browserless_secret)
    fn_url = resolve_browserless_function_url(user_browserless_secret)
    is_vercel = bool(os.getenv("VERCEL"))
    try:
        import playwright  # type: ignore  # noqa: F401

        playwright_installed = True
    except ImportError:
        playwright_installed = False

    if fn_url or ws_endpoint:
        mode = "browserless_cloud"
        ready = True
        message = f"Cloud browser ready ({source} credential configured)."
    elif not is_vercel and playwright_installed:
        mode = "local_chromium"
        ready = True
        message = "Local Playwright Chromium runtime ready."
    elif is_vercel:
        mode = "not_configured"
        ready = False
        message = (
            "Browserless token is missing on Vercel. Add BROWSERLESS_API_KEY in Settings & Keys "
            "(or Vercel env vars) to execute real cloud browser fills."
        )
    else:
        mode = "not_configured"
        ready = False
        message = (
            "Playwright is not installed locally and no Browserless token is configured. "
            "Add a Browserless API key in Settings & Keys or run `pip install playwright && playwright install chromium`."
        )

    return {
        "ready": ready,
        "mode": mode,
        "source": source,
        "is_vercel": is_vercel,
        "playwright_installed": playwright_installed,
        "browserless_configured": bool(raw_secret),
        "message": message,
    }


async def _find_field_locator(page: Any, field: dict[str, Any]) -> Any | None:
    selector = str(field.get("selector") or "").strip()
    label = str(field.get("label") or "").strip()
    if selector:
        loc = page.locator(selector).first
        if await loc.count() > 0:
            return loc
    if field.get("type") == "file":
        file_loc = page.locator('input[type="file"]').first
        if await file_loc.count() > 0:
            return file_loc
    if label:
        for getter in (page.get_by_label, page.get_by_placeholder):
            try:
                loc = getter(label, exact=False).first
                if await loc.count() > 0:
                    return loc
            except Exception:
                continue
    return None


async def _execute_via_browserless_function(
    fn_url: str,
    plan: dict[str, Any],
    *,
    submit: bool,
    resume_b64: str | None,
    resume_filename: str,
    candidate_full_name: str = "",
) -> dict[str, Any]:
    """Serverless-safe Browserless v2 /function engine with iframe, Apply-CTA navigation, and React-safe filling."""
    js_code = """
export default async ({ page, context }) => {
  await page.setUserAgent(
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'
  );
  await page.setViewport({ width: 1280, height: 900 });
  await page.goto(context.url, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await new Promise((r) => setTimeout(r, 1500));

  let activePage = page;
  const steps = [{ step: 1, action: 'navigate', detail: context.url, status: 'done' }];

  const detectBlocker = async (targetPage) => {
    try {
      return await targetPage.evaluate(() => {
        const title = (document.title || '').toLowerCase();
        const body = ((document.body && document.body.innerText) || '').toLowerCase().slice(0, 3500);
        const inputs = document.querySelectorAll(
          'input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="reset"]), textarea, select, input[type="file"]'
        ).length;
        if (
          /just a moment|checking your browser|attention required|cloudflare|verify you are human|are you a robot|access denied/i.test(title + ' ' + body) &&
          inputs < 2
        ) {
          return 'blocked_by_protection';
        }
        if (
          /sign in to apply|log in to apply|sign in to continue|log in to continue|create an account to apply|please log in|sign in with google/i.test(body) &&
          inputs < 3
        ) {
          return 'login_required';
        }
        return null;
      });
    } catch {
      return null;
    }
  };

  const countFillableAcrossFrames = async (targetPage) => {
    let total = 0;
    for (const frame of [targetPage.mainFrame(), ...targetPage.frames()]) {
      try {
        const c = await frame.evaluate(() =>
          document.querySelectorAll(
            'input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="reset"]), textarea, select, input[type="file"]'
          ).length
        );
        total += Number(c || 0);
      } catch {}
    }
    return total;
  };

  let blocker = await detectBlocker(activePage);
  let inputCount = await countFillableAcrossFrames(activePage);

  // Many job pages (SimplyHired, Lever, Ashby, career listings) show an "Apply" CTA before revealing form fields.
  if (!blocker && inputCount < 2) {
    try {
      const popupPromise = activePage.browser()
        .waitForTarget((t) => t.opener() === activePage.target(), { timeout: 4500 })
        .catch(() => null);

      const clickedApply = await activePage.evaluate(() => {
        const els = Array.from(document.querySelectorAll('a, button, [role="button"]'));
        const candidates = els.filter((el) => {
          const rect = el.getBoundingClientRect();
          if (rect.width === 0 || rect.height === 0) return false;
          const txt = (el.innerText || el.textContent || el.getAttribute('aria-label') || '').replace(/\\s+/g, ' ').trim();
          if (!txt || txt.length > 55) return false;
          if (/sign in|log in|register|save job|share|report|privacy|cookie/i.test(txt)) return false;
          return /\\b(apply now|apply for this job|apply on company|quick apply|easy apply|continue to apply|apply to job|apply today|apply)\\b/i.test(txt);
        });
        if (!candidates.length) return null;
        // Prefer direct non-nav buttons/links mentioning "apply now" or "company"
        candidates.sort((a, b) => {
          const ta = (a.innerText || a.textContent || '').toLowerCase();
          const tb = (b.innerText || b.textContent || '').toLowerCase();
          const score = (t, node) =>
            (t.includes('company') ? 0 : t.includes('now') || t.includes('this job') ? 1 : 2) +
            (node.closest('nav, header, footer') ? 5 : 0);
          return score(ta, a) - score(tb, b);
        });
        const best = candidates[0];
        const label = (best.innerText || best.textContent || '').replace(/\\s+/g, ' ').trim();
        best.click();
        return label;
      });

      if (clickedApply) {
        await new Promise((r) => setTimeout(r, 2500));
        const popupTarget = await popupPromise;
        if (popupTarget) {
          const newPage = await popupTarget.page().catch(() => null);
          if (newPage) {
            activePage = newPage;
            await new Promise((r) => setTimeout(r, 1800));
          }
        }
        steps[0].detail = `${activePage.url()} (clicked "${clickedApply}")`;
        blocker = await detectBlocker(activePage);
        inputCount = await countFillableAcrossFrames(activePage);
      }
    } catch {}
  }

  const frames = [activePage.mainFrame(), ...activePage.frames()];
  let filledFullNameOnce = false;
  let filledCount = 0;

  for (let i = 0; i < context.fields.length; i++) {
    const f = context.fields[i];
    const stepNo = i + 2;
    try {
      if (f.type === 'file') {
        let uploadRes = 'not_found';
        if (!context.resumeB64) {
          uploadRes = 'no_file';
        } else {
          for (const frame of frames) {
            try {
              const r = await frame.evaluate((sel, b64, name) => {
                const el = (sel ? document.querySelector(sel) : null) || document.querySelector('input[type="file"]');
                if (!el) return 'not_found';
                const bin = atob(b64);
                const arr = new Uint8Array(bin.length);
                for (let k = 0; k < bin.length; k++) arr[k] = bin.charCodeAt(k);
                const file = new File([arr], name || 'resume.pdf', { type: name.endsWith('.docx') ? 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' : 'application/pdf' });
                const dt = new DataTransfer();
                dt.items.add(file);
                el.files = dt.files;
                el.dispatchEvent(new Event('change', { bubbles: true }));
                el.dispatchEvent(new Event('input', { bubbles: true }));
                return 'done';
              }, f.selector || '', context.resumeB64 || '', context.resumeFilename || 'resume.pdf');
              if (r === 'done') {
                uploadRes = 'done';
                break;
              }
            } catch {}
          }
        }
        if (uploadRes === 'done') filledCount += 1;
        steps.push({ ...f, step: stepNo, action: 'upload_resume', status: uploadRes === 'done' ? 'done' : `skipped_${uploadRes}` });
        continue;
      }

      if (!f.value) {
        steps.push({ ...f, step: stepNo, action: 'fill_field', status: 'skipped_empty' });
        continue;
      }

      let fieldRes = 'not_found';
      for (const frame of frames) {
        try {
          const r = await frame.evaluate((sel, key, label, type, val, fullName, alreadyFull) => {
            const setReactValue = (el, v) => {
              el.focus();
              if (el.tagName.toLowerCase() === 'select') {
                const lowV = v.toLowerCase();
                const opt = Array.from(el.options).find((o) => o.value === v || (o.text || '').toLowerCase().includes(lowV));
                if (!opt) return false;
                const setter = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, 'value')?.set;
                if (setter) setter.call(el, opt.value); else el.value = opt.value;
              } else {
                const proto = el.tagName.toLowerCase() === 'textarea' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
                const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
                if (setter) setter.call(el, v); else el.value = v;
              }
              el.dispatchEvent(new Event('input', { bubbles: true }));
              el.dispatchEvent(new Event('change', { bubbles: true }));
              el.dispatchEvent(new Event('blur', { bubbles: true }));
              return true;
            };

            const isUsable = (n) => {
              if (!n) return false;
              const t = (n.getAttribute('type') || '').toLowerCase();
              return !['hidden', 'submit', 'button', 'reset', 'image', 'file'].includes(t) && !n.disabled;
            };

            let el = null;
            if (sel) {
              try {
                const found = document.querySelector(sel);
                if (isUsable(found)) el = found;
              } catch {}
            }

            if (!el) {
              const all = Array.from(document.querySelectorAll('input, textarea, select')).filter(isUsable);
              const metaOf = (n) => {
                const id = n.getAttribute('id') || '';
                const lblFor = id ? document.querySelector(`label[for="${CSS.escape(id)}"]`)?.textContent : '';
                const wrapLbl = n.closest('label')?.textContent || '';
                const groupLbl = n.closest('div, fieldset, li')?.querySelector('label, span')?.textContent || '';
                return [
                  n.getAttribute('name'),
                  id,
                  n.getAttribute('aria-label'),
                  n.getAttribute('placeholder'),
                  n.getAttribute('autocomplete'),
                  n.getAttribute('data-qa'),
                  lblFor,
                  wrapLbl,
                  groupLbl,
                ].filter(Boolean).join(' ').toLowerCase();
              };

              const lowKey = (key || '').toLowerCase();
              const lowLbl = (label || '').toLowerCase();
              const synonyms = [];
              if (lowKey.includes('first')) synonyms.push('first', 'given-name', 'fname');
              if (lowKey.includes('last')) synonyms.push('last', 'family-name', 'lname', 'surname');
              if (lowKey.includes('email') || type === 'email') synonyms.push('email', 'e-mail');
              if (lowKey.includes('phone') || type === 'tel') synonyms.push('phone', 'mobile', 'tel', 'whatsapp');
              if (lowKey.includes('linkedin')) synonyms.push('linkedin');
              if (lowKey.includes('github')) synonyms.push('github');
              if (lowKey.includes('portfolio') || lowKey.includes('website')) synonyms.push('portfolio', 'website', 'personal site', 'blog', 'url');

              el = all.find((n) => {
                if (type === 'email' && (n.getAttribute('type') || '').toLowerCase() === 'email') return true;
                if (type === 'tel' && (n.getAttribute('type') || '').toLowerCase() === 'tel') return true;
                const m = metaOf(n);
                if (lowLbl && m.includes(lowLbl)) return true;
                return synonyms.some((syn) => m.includes(syn));
              }) || null;

              // Full-name single-input fallback (e.g. Lever/Ashby use a single "Full name" field)
              if (!el && !alreadyFull && fullName && (lowKey.includes('first') || lowKey.includes('last'))) {
                const fullInput = all.find((n) => {
                  const m = metaOf(n);
                  const nm = (n.getAttribute('name') || '').toLowerCase();
                  return nm === 'name' || m.includes('full name') || m.includes('your name') || m.includes('candidate name');
                });
                if (fullInput) {
                  return setReactValue(fullInput, fullName) ? 'done_fullname' : 'not_found';
                }
              }
            }

            if (!el) return 'not_found';
            return setReactValue(el, val) ? 'done' : 'not_found';
          }, f.selector || '', f.key || '', f.label || '', f.type || 'text', String(f.value), context.fullName || '', filledFullNameOnce);

          if (r === 'done' || r === 'done_fullname') {
            fieldRes = 'done';
            if (r === 'done_fullname') filledFullNameOnce = true;
            break;
          }
        } catch {}
      }

      if (fieldRes === 'done') filledCount += 1;
      steps.push({ ...f, step: stepNo, action: 'fill_field', status: fieldRes === 'done' ? 'done' : 'skipped_not_found' });
    } catch (err) {
      steps.push({ ...f, step: stepNo, action: 'fill_field', status: 'failed', error: String(err) });
    }
  }

  let finalStatus = 'no_form_found';
  if (filledCount === 0) {
    finalStatus = blocker || 'no_form_found';
  } else {
    finalStatus = 'filled_preview';
    if (context.submit) {
      let submitted = false;
      for (const frame of [activePage.mainFrame(), ...activePage.frames()]) {
        try {
          const clicked = await frame.evaluate(() => {
            const btns = Array.from(document.querySelectorAll('button[type="submit"], input[type="submit"], button'));
            const btn = btns.find((b) => {
              const t = (b.innerText || b.textContent || b.value || '').trim().toLowerCase();
              if (b.matches('button[type="submit"], input[type="submit"]') && !/search|subscribe|newsletter/i.test(t)) return true;
              return /^(submit|submit application|send application|apply now)$/i.test(t);
            });
            if (!btn) return false;
            btn.click();
            return true;
          });
          if (clicked) {
            submitted = true;
            await new Promise((r) => setTimeout(r, 2500));
            finalStatus = 'submitted';
            steps.push({ step: steps.length + 1, action: 'submit', detail: activePage.url(), status: 'done' });
            break;
          }
        } catch {}
      }
      if (!submitted) {
        steps.push({ step: steps.length + 1, action: 'submit', detail: 'Submit button not found automatically', status: 'needs_manual_submit' });
      }
    }
  }

  const screenshotB64 = await activePage.screenshot({ encoding: 'base64', fullPage: false }).catch(() => null);
  return { finalStatus, finalUrl: activePage.url(), filledCount, steps, screenshotB64 };
};
""".strip()

    async with httpx.AsyncClient(timeout=65.0) as client:
        resp = await client.post(
            fn_url,
            headers={"Content-Type": "application/json"},
            json={
                "code": js_code,
                "context": {
                    "url": plan["url"],
                    "fields": plan["fields"],
                    "submit": submit,
                    "resumeB64": resume_b64 or "",
                    "resumeFilename": resume_filename,
                    "fullName": candidate_full_name,
                },
            },
        )
        resp.raise_for_status()
        data = resp.json()

    final_status = str(data.get("finalStatus") or "no_form_found")
    final_url = str(data.get("finalUrl") or plan["url"])
    if "filledCount" in data:
        filled_count = int(data.get("filledCount") or 0)
    else:
        step_done = sum(
            1
            for s in (data.get("steps") or [])
            if s.get("status") == "done" and s.get("action") in {"fill_field", "upload_resume"}
        )
        filled_count = step_done or (1 if final_status in {"filled_preview", "submitted"} else 0)
    total_fields = len(plan.get("fields") or [])
    executed = final_status in {"filled_preview", "submitted"} and filled_count > 0

    if final_status == "submitted":
        msg = f"Application submitted via Browserless cloud browser ({filled_count}/{total_fields} fields filled)."
    elif final_status == "filled_preview":
        msg = f"Filled {filled_count}/{total_fields} field(s) in Browserless cloud preview. Review screenshot and click Auto-Fill & Submit when ready."
    elif final_status == "blocked_by_protection":
        msg = (
            f"Target site ({final_url}) showed Cloudflare / CAPTCHA anti-bot protection before exposing an application form. "
            "Open the direct career link manually or apply by HR email instead."
        )
    elif final_status == "login_required":
        msg = (
            f"Target site ({final_url}) requires signing in before showing its application form. "
            "Open the direct company career URL or apply via HR email instead."
        )
    else:
        msg = (
            f"No fillable application form fields were found at {final_url} (0/{total_fields} matched). "
            "This page appears to be a job board/aggregator listing rather than a direct Greenhouse/Lever/Ashby form — "
            "click 'Apply on company site' in the screenshot link or paste the direct career form URL."
        )

    return {
        "url": final_url,
        "platform": detect_ats_platform(final_url) if final_url != plan["url"] else plan["platform"],
        "fields": plan["fields"],
        "steps": data.get("steps") or plan["steps"],
        "status": final_status,
        "executed": executed,
        "message": msg,
        "screenshot_b64": data.get("screenshotB64"),
    }


async def execute_playwright_auto_apply(
    url: str,
    user: User,
    profile: CandidateProfile | None,
    skills: list[CandidateSkill],
    *,
    custom_answers: dict[str, str] | None = None,
    submit: bool = False,
    user_browserless_secret: str | None = None,
    custom_resume_b64: str | None = None,
    custom_resume_filename: str | None = None,
) -> dict[str, Any]:
    """
    Execute step-by-step form filling with Playwright (via Browserless v2 CDP/Playwright,
    Browserless HTTPS /function fallback on serverless, or local Chromium).
    """
    plan = await inspect_application_form(
        url, user, profile, skills, custom_answers=custom_answers
    )
    ws_endpoint = resolve_playwright_ws_endpoint(user_browserless_secret)
    fn_url = resolve_browserless_function_url(user_browserless_secret)

    active_resume_b64 = custom_resume_b64 or (profile.resume_file_b64 if profile else None)
    active_resume_name = (
        custom_resume_filename
        or (profile.resume_filename if profile else None)
        or "resume.pdf"
    )
    candidate_full_name = (user.full_name or user.email.split("@")[0]).strip()

    if os.getenv("VERCEL") and not ws_endpoint and not fn_url:
        return {
            **plan,
            "status": "cloud_browser_token_required",
            "executed": False,
            "message": (
                "Cloud Playwright needs a Browserless API token (or PLAYWRIGHT_WS_ENDPOINT) to run "
                "real Chromium from Vercel. Add your free Browserless token under Settings & Keys -> "
                "Browserless / Playwright CDP, then re-run."
            ),
            "screenshot_b64": None,
        }

    try:
        from playwright.async_api import async_playwright  # type: ignore
    except ImportError:
        if fn_url:
            try:
                return await _execute_via_browserless_function(
                    fn_url,
                    plan,
                    submit=submit,
                    resume_b64=active_resume_b64,
                    resume_filename=active_resume_name,
                    candidate_full_name=candidate_full_name,
                )
            except Exception as fn_exc:
                logger.warning(f"Browserless /function fallback failed for {plan['url']}: {fn_exc}")
                return {
                    **plan,
                    "status": "playwright_error",
                    "executed": False,
                    "message": f"Browserless cloud error: {fn_exc}",
                    "screenshot_b64": None,
                }
        return {
            **plan,
            "status": "playwright_worker_required",
            "executed": False,
            "message": (
                "Playwright is not installed in this runtime. Install `playwright` or configure "
                "BROWSERLESS_API_KEY / PLAYWRIGHT_WS_ENDPOINT."
            ),
            "screenshot_b64": None,
        }

    executed_steps: list[dict[str, Any]] = []
    screenshot_b64: str | None = None
    temp_resume_path: str | None = None

    try:
        if active_resume_b64:
            suffix = Path(active_resume_name).suffix or ".pdf"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(base64.b64decode(active_resume_b64))
                temp_resume_path = tmp.name

        async with async_playwright() as p:
            browser = None
            try:
                if ws_endpoint:
                    parsed_ws = urlparse(ws_endpoint)
                    if "/playwright" in (parsed_ws.path or "").lower():
                        browser = await p.chromium.connect(ws_endpoint, timeout=30000)
                    else:
                        browser = await p.chromium.connect_over_cdp(ws_endpoint, timeout=30000)
                    context = (
                        browser.contexts[0]
                        if browser.contexts
                        else await browser.new_context(viewport={"width": 1280, "height": 900})
                    )
                else:
                    browser = await p.chromium.launch(headless=True)
                    context = await browser.new_context(viewport={"width": 1280, "height": 900})

                page = await context.new_page()
                await page.goto(plan["url"], wait_until="domcontentloaded", timeout=35000)
                await page.wait_for_timeout(1000)
                executed_steps.append(
                    {"step": 1, "action": "navigate", "detail": plan["url"], "status": "done"}
                )

                for idx, field in enumerate(plan["fields"], start=2):
                    val = str(field.get("value") or "")
                    try:
                        locator = await _find_field_locator(page, field)
                        if locator is None:
                            executed_steps.append(
                                {**field, "step": idx, "action": "fill_field", "status": "skipped_not_found"}
                            )
                            continue
                        if field["type"] == "file":
                            if temp_resume_path:
                                await locator.set_input_files(temp_resume_path)
                                executed_steps.append(
                                    {
                                        **field,
                                        "step": idx,
                                        "action": "upload_resume",
                                        "value": active_resume_name,
                                        "status": "done",
                                    }
                                )
                            else:
                                executed_steps.append(
                                    {**field, "step": idx, "action": "upload_resume", "status": "skipped_no_file"}
                                )
                        elif val:
                            tag_name = (await locator.evaluate("el => el.tagName.toLowerCase()")) or ""
                            if tag_name == "select":
                                try:
                                    await locator.select_option(label=val)
                                except Exception:
                                    await locator.select_option(val)
                            else:
                                await locator.fill(val)
                            executed_steps.append(
                                {**field, "step": idx, "action": "fill_field", "status": "done"}
                            )
                        else:
                            executed_steps.append(
                                {**field, "step": idx, "action": "fill_field", "status": "skipped_empty"}
                            )
                    except Exception as step_exc:
                        executed_steps.append(
                            {
                                **field,
                                "step": idx,
                                "action": "fill_field",
                                "status": "failed",
                                "error": str(step_exc),
                            }
                        )

                filled_count = sum(1 for s in executed_steps if s.get("status") == "done" and s.get("action") in {"fill_field", "upload_resume"})
                final_status = "filled_preview" if filled_count > 0 else "no_form_found"
                if submit and filled_count > 0:
                    submit_btn = page.locator(
                        'button[type="submit"], input[type="submit"], button:has-text("Submit"), button:has-text("Apply")'
                    ).first
                    if await submit_btn.count() > 0:
                        await submit_btn.click()
                        await page.wait_for_timeout(2500)
                        final_status = "submitted"
                        executed_steps.append(
                            {
                                "step": len(executed_steps) + 1,
                                "action": "submit",
                                "detail": f"Submitted form at {page.url}",
                                "status": "done",
                            }
                        )
                    else:
                        executed_steps.append(
                            {
                                "step": len(executed_steps) + 1,
                                "action": "submit",
                                "detail": "Submit button not found automatically",
                                "status": "needs_manual_submit",
                            }
                        )

                png_bytes = await page.screenshot(full_page=False, animations="disabled")
                screenshot_b64 = base64.b64encode(png_bytes).decode("ascii")
            finally:
                if browser is not None:
                    try:
                        await browser.close()
                    except Exception:
                        pass

        return {
            "url": plan["url"],
            "platform": plan["platform"],
            "fields": plan["fields"],
            "steps": executed_steps,
            "status": final_status,
            "executed": filled_count > 0,
            "message": (
                f"Application submitted via Playwright ({filled_count}/{len(plan['fields'])} fields filled)."
                if final_status == "submitted"
                else (
                    f"Filled {filled_count}/{len(plan['fields'])} form field(s) in Chromium preview. Review screenshot and click Submit when ready."
                    if filled_count > 0
                    else f"No fillable form fields found at {plan['url']} (0/{len(plan['fields'])} matched)."
                )
            ),
            "screenshot_b64": screenshot_b64,
        }
    except Exception as exc:
        logger.warning(f"Playwright execution error for {plan['url']}, checking Browserless HTTP fallback: {exc}")
        if fn_url and not executed_steps:
            try:
                return await _execute_via_browserless_function(
                    fn_url,
                    plan,
                    submit=submit,
                    resume_b64=active_resume_b64,
                    resume_filename=active_resume_name,
                    candidate_full_name=candidate_full_name,
                )
            except Exception as fn_exc:
                logger.warning(f"Browserless /function fallback failed: {fn_exc}")
                return {
                    **plan,
                    "steps": executed_steps or plan["steps"],
                    "status": "playwright_error",
                    "executed": False,
                    "message": f"Playwright & Browserless error: {fn_exc}",
                    "screenshot_b64": screenshot_b64,
                }
        return {
            **plan,
            "steps": executed_steps or plan["steps"],
            "status": "playwright_error",
            "executed": False,
            "message": f"Playwright browser error: {exc}",
            "screenshot_b64": screenshot_b64,
        }
    finally:
        if temp_resume_path and os.path.exists(temp_resume_path):
            try:
                os.remove(temp_resume_path)
            except OSError:
                pass
