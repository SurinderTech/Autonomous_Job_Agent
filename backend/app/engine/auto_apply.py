import base64
import json
import os
from pathlib import Path
import tempfile
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup
import httpx
from loguru import logger

from app.core.config import get_settings
from app.engine.matcher import _resolve_llm_api_key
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
    if "linkedin.com" in host:
        return "linkedin"
    return "generic"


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
        return (profile.linkedin_url if profile and profile.linkedin_url else "") or ""
    if "github" in text:
        return (profile.github_url if profile and profile.github_url else "") or ""
    if "portfolio" in text or "website" in text or "url" in text:
        return (profile.portfolio_url if profile and profile.portfolio_url else "") or ""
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
                        "Return JSON mapping each field key to its suggested value."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Candidate: {user.full_name} ({user.email})\n"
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
        detected_fields = [
            {"key": "first_name", "label": "First Name", "type": "text", "selector": 'input[name*="first"]', "value": parts[0]},
            {"key": "last_name", "label": "Last Name", "type": "text", "selector": 'input[name*="last"]', "value": parts[1] if len(parts) > 1 else parts[0]},
            {"key": "email", "label": "Email", "type": "email", "selector": 'input[type="email"]', "value": user.email},
            {"key": "phone", "label": "Phone", "type": "tel", "selector": 'input[type="tel"]', "value": (profile.phone if profile else "") or ""},
            {"key": "linkedin", "label": "LinkedIn URL", "type": "url", "selector": 'input[name*="linkedin"]', "value": (profile.linkedin_url if profile else "") or ""},
            {"key": "github", "label": "GitHub / Portfolio", "type": "url", "selector": 'input[name*="github"]', "value": (profile.github_url or profile.portfolio_url if profile else "") or ""},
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


def resolve_playwright_ws_endpoint(user_browserless_secret: str | None = None) -> str | None:
    """Resolve Browserless v2 or custom Playwright CDP WebSocket endpoint."""
    candidate = (user_browserless_secret or "").strip()
    if candidate:
        if candidate.startswith(("ws://", "wss://")):
            return candidate
        return f"wss://production-sfo.browserless.io?token={candidate}"

    settings = get_settings()
    if settings.PLAYWRIGHT_WS_ENDPOINT.strip():
        return settings.PLAYWRIGHT_WS_ENDPOINT.strip()
    if settings.BROWSERLESS_API_KEY.strip():
        token_or_url = settings.BROWSERLESS_API_KEY.strip()
        if token_or_url.startswith(("ws://", "wss://")):
            return token_or_url
        return f"wss://production-sfo.browserless.io?token={token_or_url}"
    return None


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
    Execute step-by-step form filling with Playwright (via Browserless v2 / CDP or local Chromium).
    Returns a transparent status ('filled_preview', 'submitted', 'cloud_browser_token_required',
    or 'playwright_worker_required') without ever fabricating form submission.
    """
    plan = await inspect_application_form(
        url, user, profile, skills, custom_answers=custom_answers
    )
    ws_endpoint = resolve_playwright_ws_endpoint(user_browserless_secret)

    if os.getenv("VERCEL") and not ws_endpoint:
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
        active_resume_b64 = custom_resume_b64 or (profile.resume_file_b64 if profile else None)
        active_resume_name = (
            custom_resume_filename
            or (profile.resume_filename if profile else None)
            or "resume.pdf"
        )
        if active_resume_b64:
            suffix = Path(active_resume_name).suffix or ".pdf"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(base64.b64decode(active_resume_b64))
                temp_resume_path = tmp.name

        async with async_playwright() as p:
            if ws_endpoint:
                browser = await p.chromium.connect_over_cdp(ws_endpoint)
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
            await page.wait_for_timeout(1200)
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

            final_status = "filled_preview"
            if submit:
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

            png_bytes = await page.screenshot(full_page=False)
            screenshot_b64 = base64.b64encode(png_bytes).decode("ascii")
            await browser.close()

        return {
            "url": plan["url"],
            "platform": plan["platform"],
            "fields": plan["fields"],
            "steps": executed_steps,
            "status": final_status,
            "executed": True,
            "message": (
                "Application submitted via Playwright."
                if final_status == "submitted"
                else "Form fields filled in Chromium preview. Review screenshot and click Submit when ready."
            ),
            "screenshot_b64": screenshot_b64,
        }
    except Exception as exc:
        logger.warning(f"Playwright execution error for {plan['url']}: {exc}")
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
