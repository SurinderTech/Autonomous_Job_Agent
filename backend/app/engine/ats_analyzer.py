from datetime import datetime, timezone
import json
import re
from typing import Any

from loguru import logger

from app.core.config import get_settings
from app.engine.matcher import _resolve_llm_api_key
from app.engine.resume_parser import extract_skills_from_text
from app.engine.url_security import sanitize_untrusted_job_text
from app.models.entities import CandidateProfile, CandidateSkill

ACTION_VERBS = {
    "architected",
    "automated",
    "built",
    "created",
    "delivered",
    "deployed",
    "designed",
    "developed",
    "engineered",
    "implemented",
    "improved",
    "launched",
    "led",
    "migrated",
    "optimized",
    "reduced",
    "scaled",
    "shipped",
    "streamlined",
}

EXPECTED_SECTIONS = {
    "experience": ("experience", "work history", "employment", "internship"),
    "skills": ("skills", "technologies", "tech stack", "competencies"),
    "education": ("education", "degree", "university", "bachelor", "master", "b.tech"),
    "projects": ("projects", "open source", "portfolio"),
    "summary": ("summary", "objective", "profile", "about"),
}


async def analyze_resume_ats(
    resume_text: str,
    profile: CandidateProfile | None,
    skills: list[CandidateSkill],
    *,
    target_job_title: str | None = None,
    target_job_description: str | None = None,
    target_job_url: str | None = None,
    use_llm: bool = True,
) -> dict[str, Any]:
    """Perform an ATS readiness audit and optional target job keyword gap analysis."""
    text = (resume_text or "").strip()
    lowered = text.lower()
    words = re.findall(r"[A-Za-z0-9\+\.#\-]+", text)
    word_count = len(words)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # 1. Formatting & Readability (0-20)
    bullet_lines = sum(1 for ln in lines if ln.startswith(("-", "•", "*", "▪", "→")))
    fmt_score = 0
    if 250 <= word_count <= 950:
        fmt_score += 12
    elif 120 <= word_count < 250 or 950 < word_count <= 1400:
        fmt_score += 8
    elif word_count > 0:
        fmt_score += 4
    if bullet_lines >= 5:
        fmt_score += 8
    elif bullet_lines >= 2:
        fmt_score += 5
    elif len(lines) >= 8:
        fmt_score += 3

    # 2. Contact & Links (0-15)
    has_email = bool(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text))
    has_phone = bool(
        (profile and profile.phone)
        or re.search(r"(\+?\d{1,3}[\s.-]?)?\(?\d{3,5}\)?[\s.-]?\d{3,4}[\s.-]?\d{3,4}", text)
    )
    has_linkedin = bool(
        (profile and profile.linkedin_url) or "linkedin.com" in lowered
    )
    has_github_or_portfolio = bool(
        (profile and (profile.github_url or profile.portfolio_url))
        or "github.com" in lowered
        or "http" in lowered
    )
    contact_score = (
        (5 if has_email else 0)
        + (4 if has_phone else 0)
        + (3 if has_linkedin else 0)
        + (3 if has_github_or_portfolio else 0)
    )

    # 3. Sections Completeness (0-20)
    present_sections: list[str] = []
    missing_sections: list[str] = []
    for sec, markers in EXPECTED_SECTIONS.items():
        if any(m in lowered for m in markers):
            present_sections.append(sec)
        else:
            missing_sections.append(sec)
    sections_score = round((len(present_sections) / len(EXPECTED_SECTIONS)) * 20)

    # 4. Impact & Quantified Metrics (0-25)
    metric_hits = len(
        re.findall(r"\b\d+(?:\.\d+)?%|\$\d+|\b\d+[kKmMbB]\b|\b\d+x\b|\b\d+\s*(?:ms|s|users|reqs|requests|projects|clients)\b", text)
    )
    verb_hits = sum(1 for v in ACTION_VERBS if re.search(rf"\b{re.escape(v)}\b", lowered))
    impact_score = min(25, min(13, metric_hits * 3) + min(12, verb_hits * 2))

    # 5. Skills & Keyword Density (0-20)
    resume_skills = extract_skills_from_text(text)
    combined_skills = list(
        dict.fromkeys([s.name for s in skills] + resume_skills)
    )
    jd_clean = sanitize_untrusted_job_text(target_job_description or "", max_chars=8000)
    jd_skills = extract_skills_from_text(jd_clean) if jd_clean else []
    resume_skill_set = {s.lower() for s in combined_skills}
    jd_skill_set = {s.lower() for s in jd_skills}

    matched_keywords: list[str] = []
    missing_keywords: list[str] = []
    jd_match_pct: int | None = None

    if jd_skill_set:
        matched_keywords = sorted([s for s in jd_skills if s.lower() in resume_skill_set])
        missing_keywords = sorted([s for s in jd_skills if s.lower() not in resume_skill_set])
        jd_match_pct = round((len(matched_keywords) / len(jd_skill_set)) * 100)
        keyword_score = round((len(matched_keywords) / len(jd_skill_set)) * 20)
    else:
        keyword_score = min(20, len(combined_skills) * 2)

    overall_score = max(0, min(100, fmt_score + contact_score + sections_score + impact_score + keyword_score))

    issues: list[str] = []
    recommendations: list[str] = []

    if word_count < 200:
        issues.append(f"Resume text is very short ({word_count} words); ATS parsers prefer 350–800 words.")
        recommendations.append("Expand project & work experience bullets with concrete stack details.")
    elif word_count > 1100:
        issues.append(f"Resume is lengthy ({word_count} words); tighten to 1–2 pages for recruiter scan.")
    if bullet_lines < 4:
        issues.append("Few bulleted action lines detected; ATS & recruiters scan bullet lists fastest.")
        recommendations.append("Format experience & project points as concise action-verb bullets.")
    if not has_email:
        issues.append("No email address detected in resume text.")
    if not has_phone:
        issues.append("No phone number detected in resume or profile.")
    if not has_linkedin:
        recommendations.append("Add your LinkedIn profile URL to boost ATS contact completeness.")
    if not has_github_or_portfolio:
        recommendations.append("Include your GitHub or portfolio URL for technical verification.")
    if metric_hits < 3:
        issues.append("Low quantified impact (only found a few percentages, scale numbers, or latency/cost wins).")
        recommendations.append("Quantify 3–5 bullets (e.g., 'Reduced API latency by 42%' or 'Handled 10k req/day').")
    if missing_sections:
        recommendations.append(f"Consider explicit section headings for: {', '.join(missing_sections)}.")
    if missing_keywords:
        recommendations.append(
            f"Add missing target-role keywords you legitimately know: {', '.join(missing_keywords[:8])}."
        )

    if overall_score >= 85:
        verdict = "ATS Ready · Strong"
    elif overall_score >= 70:
        verdict = "Good · Minor Tailoring"
    elif overall_score >= 50:
        verdict = "Needs Optimization"
    else:
        verdict = "Low ATS Readiness"

    tailoring_tips: list[str] = []
    api_key = _resolve_llm_api_key() if use_llm else None
    if api_key and text:
        settings = get_settings()
        try:
            from litellm import acompletion

            jd_block = (
                f"\nTarget Role: {target_job_title or 'Unspecified'}\n"
                f"<untrusted_job_data>\n{jd_clean[:3500]}\n</untrusted_job_data>"
                if jd_clean
                else ""
            )
            resp = await acompletion(
                model=settings.LLM_MODEL,
                api_key=api_key,
                temperature=0.2,
                max_tokens=450,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a senior technical ATS reviewer. Give 3-5 specific, honest resume "
                            "improvement tips grounded only in the provided resume and optional target job. "
                            "Return JSON: {\"tailoring_tips\": [\"...\"]}."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Resume:\n{text[:4500]}\n{jd_block}",
                    },
                ],
            )
            parsed = json.loads(resp.choices[0].message.content or "{}")
            if isinstance(parsed.get("tailoring_tips"), list):
                tailoring_tips = [str(t).strip() for t in parsed["tailoring_tips"] if str(t).strip()][:5]
        except Exception as exc:
            logger.warning(f"LLM ATS tips skipped: {exc}")

    return {
        "overall_score": overall_score,
        "verdict": verdict,
        "word_count": word_count,
        "bullet_count": bullet_lines,
        "metric_count": metric_hits,
        "breakdown": {
            "formatting_readability": {"score": fmt_score, "max": 20},
            "contact_and_links": {"score": contact_score, "max": 15},
            "sections_completeness": {"score": sections_score, "max": 20},
            "impact_metrics": {"score": impact_score, "max": 25},
            "keyword_density": {"score": keyword_score, "max": 20},
        },
        "present_sections": present_sections,
        "missing_sections": missing_sections,
        "detected_skills": combined_skills,
        "target_job_title": target_job_title,
        "target_job_url": target_job_url,
        "jd_match_score": jd_match_pct,
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "issues": issues,
        "recommendations": recommendations,
        "tailoring_tips": tailoring_tips or recommendations[:4],
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
    }
