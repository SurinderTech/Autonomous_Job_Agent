from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re
from typing import Any

from loguru import logger

from app.core.config import get_settings
from app.engine.url_security import sanitize_untrusted_job_text
from app.models.entities import CandidateProfile, CandidateSkill, Job, JobMatch, JobPreference

# Canonical role families -> (title patterns, reinforcing skills)
ROLE_FAMILIES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "ai_ml": (
        (
            "ai engineer",
            "ai developer",
            "agentic",
            "llm",
            "generative ai",
            "genai",
            "gen ai",
            "machine learning",
            "ml engineer",
            "deep learning",
            "nlp",
            "computer vision",
            "ai/ml",
            "mlops",
            "applied scientist",
            "ai researcher",
            "prompt engineer",
            "ai systems",
            "rag",
        ),
        ("llm", "langchain", "langgraph", "pytorch", "tensorflow", "openai", "anthropic", "rag", "hugging face", "ai"),
    ),
    "python_backend": (
        (
            "python developer",
            "python engineer",
            "backend developer",
            "backend engineer",
            "back-end",
            "fastapi",
            "django",
            "flask",
            "api developer",
            "api engineer",
        ),
        ("python", "fastapi", "django", "flask", "postgresql", "sqlalchemy", "redis", "celery"),
    ),
    "fullstack_web": (
        (
            "full stack",
            "fullstack",
            "full-stack",
            "web developer",
            "frontend developer",
            "front-end developer",
            "frontend engineer",
            "react developer",
            "next.js",
            "nextjs",
            "typescript developer",
            "mern",
            "javascript developer",
        ),
        ("react", "next.js", "nextjs", "typescript", "javascript", "tailwind", "node.js", "html", "css"),
    ),
    "software_general": (
        (
            "software engineer",
            "software developer",
            "sde",
            "associate software",
            "graduate engineer",
            "trainee engineer",
            "product engineer",
            "application developer",
            "founding engineer",
            "automation engineer",
        ),
        ("python", "typescript", "react", "next.js", "fastapi", "sql", "postgresql", "git", "docker"),
    ),
    "data": (
        (
            "data scientist",
            "data engineer",
            "data analyst",
            "analytics engineer",
            "bi developer",
            "etl",
        ),
        ("sql", "pandas", "numpy", "spark", "snowflake", "python", "scikit-learn"),
    ),
    "devops_cloud": (
        (
            "devops",
            "site reliability",
            "sre",
            "cloud engineer",
            "platform engineer",
            "infrastructure engineer",
            "kubernetes engineer",
        ),
        ("kubernetes", "terraform", "ansible", "aws", "gcp", "azure", "docker", "linux"),
    ),
    "mobile": (
        (
            "mobile developer",
            "android developer",
            "ios developer",
            "flutter",
            "react native",
            "swift developer",
            "kotlin developer",
        ),
        ("android", "ios", "flutter", "react native", "swift", "kotlin"),
    ),
    "qa_test": (
        (
            "qa engineer",
            "quality assurance",
            "test engineer",
            "sdet",
            "manual tester",
        ),
        ("playwright", "selenium", "cypress", "pytest", "jest"),
    ),
    "security": (
        (
            "security engineer",
            "cybersecurity",
            "appsec",
            "infosec",
            "soc analyst",
            "penetration tester",
        ),
        ("security", "cybersecurity", "oauth", "jwt"),
    ),
}

# Non-software / mismatched-stack domains filtered out unless candidate targets them
OFF_TRACK_DOMAINS: dict[str, tuple[str, ...]] = {
    "sales_marketing": (
        "sales representative",
        "business development",
        "bde",
        "bdr",
        "sdr",
        "account executive",
        "digital marketing",
        "seo specialist",
        "content writer",
        "social media manager",
        "telecaller",
        "cold caller",
        "lead generation",
    ),
    "hr_admin": (
        "recruiter",
        "talent acquisition",
        "human resources",
        "hr executive",
        "hr generalist",
        "payroll",
        "office administrator",
        "receptionist",
    ),
    "finance_legal": (
        "chartered accountant",
        "accountant",
        "bookkeeper",
        "audit associate",
        "tax consultant",
        "financial analyst",
        "counsel",
        "attorney",
        "paralegal",
    ),
    "support_ops": (
        "customer support",
        "customer service",
        "technical support specialist",
        "help desk",
        "call center",
        "bpo",
        "data entry",
        "virtual assistant",
    ),
    "healthcare": (
        "nurse",
        "registered nurse",
        "pharmacist",
        "physician",
        "medical",
        "clinical",
        "therapist",
    ),
    "sap_erp": (
        "sap ",
        "abap",
        "salesforce developer",
        "salesforce admin",
        "servicenow",
        "oracle erp",
        "workday",
    ),
    "legacy_mismatch": (
        "wordpress",
        "php developer",
        "laravel",
        "drupal",
        "magento",
        "shopify developer",
        ".net developer",
        "c# developer",
        "asp.net",
        "java developer",
        "spring boot",
        "ruby on rails",
        "golang developer",
        "rust engineer",
        "cobol",
        "mainframe",
        "embedded systems",
        "firmware engineer",
        "vlsi",
        "asic",
    ),
}

SENIORITY_REJECT_PATTERNS = (
    r"\bsenior\b",
    r"\bsr\.?\b",
    r"\bstaff\b",
    r"\bprincipal\b",
    r"\blead\b",
    r"\barchitect\b",
    r"\bdirector\b",
    r"\bhead of\b",
    r"\bvp\b",
    r"\bchief\b",
    r"\bmanager\b",
    r"\biii\b",
    r"\biv\b",
)

# Light in-memory cache of LLM-extracted candidate intent keyed by content hash
_INTENT_CACHE: dict[str, "CandidateCareerIntent"] = {}


@dataclass
class CandidateCareerIntent:
    target_roles: list[str] = field(default_factory=list)
    role_families: set[str] = field(default_factory=set)
    core_skills: set[str] = field(default_factory=set)
    experience_ceiling: float = 2.5
    allow_senior: bool = False
    ai_focus_summary: str = ""


def _resolve_llm_key_and_model() -> tuple[str | None, str]:
    settings = get_settings()
    model = settings.LLM_MODEL or "groq/llama-3.3-70b-versatile"
    m_low = model.lower()
    if m_low.startswith("openrouter/") and settings.OPENROUTER_API_KEY:
        return settings.OPENROUTER_API_KEY, model
    if m_low.startswith("groq/") and settings.GROQ_API_KEY:
        return settings.GROQ_API_KEY, model
    if m_low.startswith("gemini/") and settings.GEMINI_API_KEY:
        return settings.GEMINI_API_KEY, model
    if settings.GROQ_API_KEY:
        return settings.GROQ_API_KEY, "groq/llama-3.3-70b-versatile"
    if settings.OPENROUTER_API_KEY:
        return settings.OPENROUTER_API_KEY, "openrouter/openai/gpt-4o-mini"
    if settings.GEMINI_API_KEY:
        return settings.GEMINI_API_KEY, "gemini/gemini-2.0-flash"
    return None, model


def _infer_families_from_phrases(phrases: list[str], skills: set[str]) -> set[str]:
    joined = " ".join(phrases).lower()
    fams: set[str] = set()
    for fam_id, (title_pats, skill_pats) in ROLE_FAMILIES.items():
        if any(pat in joined for pat in title_pats):
            fams.add(fam_id)
        elif sum(1 for sk in skill_pats if sk in skills) >= 2:
            if fam_id in {"ai_ml", "python_backend", "fullstack_web"}:
                fams.add(fam_id)

    if any(k in joined for k in ("software", "developer", "engineer", "sde", "intern")):
        if not fams or "software_general" not in fams:
            fams.add("software_general")
    if "ai_ml" in fams or "fullstack_web" in fams or "python_backend" in fams:
        fams.add("software_general")
    return fams


async def extract_candidate_career_intent(
    profile: CandidateProfile | None,
    skills: list[CandidateSkill],
    prefs: JobPreference | None,
    *,
    allow_llm: bool = False,
) -> CandidateCareerIntent:
    """
    Build an intelligent representation of what roles the user wants and qualifies for,
    combining uploaded resume content, skills, and selected preferences.
    """
    pref_roles = [r.strip() for r in (prefs.target_roles if prefs else []) if r and r.strip()]
    resume_text = (profile.resume_text or "").strip() if profile else ""
    headline = (profile.headline or "").strip() if profile else ""
    summary = (profile.summary or "").strip() if profile else ""
    skill_set = {s.name.strip().lower() for s in skills if s.name and s.name.strip()}

    exp_ceiling = (
        float(prefs.max_experience_years)
        if prefs and prefs.max_experience_years is not None
        else (float(profile.experience_years) + 1.5 if profile else 2.5)
    )

    exp_roles: list[str] = []
    if profile and isinstance(profile.experience_history, list):
        for entry in profile.experience_history:
            if isinstance(entry, dict):
                r = str(entry.get("role") or entry.get("title") or "").strip()
                if r:
                    exp_roles.append(r)

    combined_phrases = list(pref_roles)
    if headline:
        combined_phrases.extend(p.strip() for p in re.split(r"[|/,&•\-]+", headline) if p.strip())
    combined_phrases.extend(exp_roles)

    # Extract explicit known role titles mentioned in uploaded resume text
    if resume_text:
        top_resume = resume_text[:3500].lower()
        for fam_pats, _ in ROLE_FAMILIES.values():
            for pat in fam_pats:
                if pat in top_resume and pat not in {x.lower() for x in combined_phrases}:
                    combined_phrases.append(pat.title())

    cache_sig = hashlib.sha256(
        json.dumps(
            {
                "pref_roles": pref_roles,
                "headline": headline,
                "resume_head": resume_text[:2000],
                "skills": sorted(skill_set),
                "exp": exp_ceiling,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    if cache_sig in _INTENT_CACHE:
        return _INTENT_CACHE[cache_sig]

    allow_senior = any(
        any(kw in r.lower() for kw in ("senior", "staff", "principal", "lead", "architect", "manager", "director"))
        for r in pref_roles
    ) or exp_ceiling >= 5.0

    deduped_roles: list[str] = []
    seen_r: set[str] = set()
    for r in combined_phrases:
        low = r.lower()
        if len(low) >= 2 and low not in seen_r:
            seen_r.add(low)
            deduped_roles.append(r)

    families = _infer_families_from_phrases(deduped_roles, skill_set)

    # Optional LLM career-intent enrichment during discovery / recompute
    api_key, model = _resolve_llm_key_and_model()
    ai_focus = ""
    if allow_llm and api_key and (resume_text or deduped_roles):
        try:
            import litellm  # type: ignore

            prompt = (
                "Analyze this job seeker's resume & preferences and return ONLY JSON.\n"
                f"Selected Target Roles: {pref_roles}\n"
                f"Headline: {headline}\n"
                f"Summary: {summary}\n"
                f"Skills: {sorted(skill_set)}\n"
                f"Max Experience Years: {exp_ceiling}\n"
                f"Resume Excerpt:\n{resume_text[:3000]}\n\n"
                "Return JSON with keys:\n"
                "- ideal_roles (list of 3-6 exact concise job titles this candidate is best suited for)\n"
                "- role_families (subset of: ai_ml, python_backend, fullstack_web, software_general, data, devops_cloud, mobile, qa_test, security)\n"
                "- focus_summary (1 short sentence summarizing their role target & stack)."
            )
            resp = await litellm.acompletion(
                model=model,
                api_key=api_key,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.1,
                timeout=15,
            )
            data = json.loads(resp.choices[0].message.content or "{}")
            for role in data.get("ideal_roles") or []:
                s = str(role).strip()
                if s and s.lower() not in seen_r:
                    seen_r.add(s.lower())
                    deduped_roles.append(s)
            for fam in data.get("role_families") or []:
                if fam in ROLE_FAMILIES:
                    families.add(fam)
            ai_focus = str(data.get("focus_summary") or "").strip()
        except Exception as exc:
            logger.debug(f"LLM intent extraction fallback used: {exc}")

    intent = CandidateCareerIntent(
        target_roles=deduped_roles[:10],
        role_families=families,
        core_skills=skill_set,
        experience_ceiling=exp_ceiling,
        allow_senior=allow_senior,
        ai_focus_summary=ai_focus,
    )
    _INTENT_CACHE[cache_sig] = intent
    return intent


def evaluate_job_role_alignment(
    job: Job,
    intent: CandidateCareerIntent,
    existing_match: JobMatch | None = None,
) -> tuple[bool, str]:
    """
    Intelligently decide whether a job genuinely fits the user's resume + target roles.
    Prevents dumping hundreds of unrelated jobs (wrong domain, wrong stack, senior-only).
    """
    # Respect explicit LLM / deterministic filter rejection on stored JobMatch
    if existing_match is not None and not existing_match.passed_deterministic_filter:
        return False, existing_match.filter_rejection_reason or "Filtered by your preferences"

    title_raw = (job.title or "").strip()
    title_low = title_raw.lower()
    desc_head = (job.description or "")[:900].lower()
    req_skills = {s.strip().lower() for s in (job.required_skills or []) if s}
    combined_title_skills = f"{title_low} {' '.join(req_skills)}"

    # 1. Experience / Seniority gate
    if not intent.allow_senior and intent.experience_ceiling <= 3.5:
        for pat in SENIORITY_REJECT_PATTERNS:
            if re.search(pat, title_low):
                return False, f"Seniority mismatch ('{title_raw}') exceeds your experience target"
        if job.experience_min is not None and job.experience_min > intent.experience_ceiling:
            return False, f"Requires {job.experience_min}+ yrs experience"

    # 2. If candidate has no target roles/skills/resume configured yet, stay permissive
    if not intent.target_roles and not intent.role_families and not intent.core_skills:
        return True, "No role restrictions configured"

    # 3. Reject clearly off-track domains unless explicitly part of user's target roles or skills
    user_roles_joined = " ".join(intent.target_roles).lower()
    for domain, bad_terms in OFF_TRACK_DOMAINS.items():
        if domain == "devops_cloud" and "devops_cloud" in intent.role_families:
            continue
        if domain == "qa_test" and "qa_test" in intent.role_families:
            continue
        for term in bad_terms:
            if term in title_low and term.strip() not in user_roles_joined:
                # For legacy stacks (Java, PHP, .NET), allow only if candidate actually knows that skill
                if term.strip().split()[0] in intent.core_skills:
                    continue
                return False, f"Off-track role domain ('{term.strip()}')"

    # 4. Reject if title explicitly demands a family user didn't pick AND doesn't share user's core stack
    detected_job_families: set[str] = set()
    for fam_id, (title_pats, _) in ROLE_FAMILIES.items():
        if any(pat in title_low for pat in title_pats):
            detected_job_families.add(fam_id)

    if detected_job_families and intent.role_families:
        # e.g. Job is purely devops_cloud or mobile or qa_test, while user is ai_ml + fullstack_web + python_backend
        if not (detected_job_families & intent.role_families):
            overlap = req_skills & intent.core_skills
            if len(overlap) < 2:
                return (
                    False,
                    f"Role track ({', '.join(sorted(detected_job_families))}) outside your target focus",
                )

    # 5. Check direct title alignment with user's target roles or resume roles
    for target in intent.target_roles:
        t_low = target.lower().strip()
        if not t_low:
            continue
        if t_low in title_low:
            return True, f"Matches target role '{target}'"

    # Family title match + stack check
    matching_fams = detected_job_families & intent.role_families
    if matching_fams:
        # For broad "software_general" titles (Software Engineer / Developer), require either skill overlap
        # or non-conflicting description so we don't accept random Mainframe/PHP/SAP engineers
        if matching_fams == {"software_general"} and intent.core_skills:
            skill_overlap = (req_skills & intent.core_skills) or {
                sk for sk in intent.core_skills if len(sk) >= 2 and sk in desc_head
            }
            if skill_overlap or "intern" in title_low or "associate" in title_low or "junior" in title_low:
                return True, "Matches Software Engineering role & stack"
            # If JD lists specific incompatible stack skills with zero overlap, skip it
            if req_skills and not (req_skills & intent.core_skills):
                return False, "Tech stack differs from your resume skills"
            return True, "Matches Software Engineering focus"
        return True, f"Matches career track ({', '.join(sorted(matching_fams))})"

    # Fallback: strong overlap in required skills (>= 2 core resume skills matched AND title looks tech-relevant)
    skill_hits = req_skills & intent.core_skills
    if len(skill_hits) >= 2 and any(
        w in combined_title_skills for w in ("engineer", "developer", "ai", "ml", "python", "react", "stack", "data")
    ):
        return True, f"Strong resume skill fit ({', '.join(sorted(skill_hits)[:3])})"

    return False, f"Title '{title_raw}' is outside your target resume roles"


async def judge_jobs_batch_with_llm(
    jobs: list[Job],
    intent: CandidateCareerIntent,
    *,
    max_items: int = 30,
) -> dict[str, tuple[bool, str]]:
    """
    Use a single structured LLM batch call to semantically filter a list of candidate jobs
    strictly against what roles the candidate actually wants & fits according to their resume.
    Returns {job_id: (keep, concise_reason)}. Falls back cleanly to deterministic check if offline.
    """
    if not jobs:
        return {}
    api_key, model = _resolve_llm_key_and_model()
    if not api_key or (not intent.target_roles and not intent.core_skills):
        return {j.id: evaluate_job_role_alignment(j, intent) for j in jobs}

    subset = jobs[:max_items]
    job_cards = [
        {
            "id": j.id,
            "title": sanitize_untrusted_job_text(j.title, max_chars=140),
            "company": sanitize_untrusted_job_text(j.company, max_chars=100),
            "location": (j.location or "")[:80],
            "workplace": j.workplace_type or "",
            "skills": (j.required_skills or [])[:8],
            "snippet": sanitize_untrusted_job_text(j.description, max_chars=240),
        }
        for j in subset
    ]
    try:
        import litellm  # type: ignore

        prompt = (
            "You are an intelligent career-matching gatekeeper. Decide which jobs truly match this candidate.\n"
            "STRICT RULES:\n"
            "1. Keep ONLY roles genuinely matching their target roles & resume skills.\n"
            "2. REJECT wrong domains (Sales, Marketing, HR, Support, Healthcare, SAP, unrelated languages like PHP/Java/.NET/Rust unless in candidate skills).\n"
            "3. REJECT overly senior titles (Senior/Staff/Principal/Lead/Manager/Director) if max_experience <= 3.\n"
            f"Candidate Target Roles: {intent.target_roles}\n"
            f"Candidate Skills: {sorted(intent.core_skills)[:18]}\n"
            f"Max Experience Years: {intent.experience_ceiling}\n"
            f"<untrusted_jobs>\n{json.dumps(job_cards)}\n</untrusted_jobs>\n\n"
            'Return ONLY JSON: {"decisions": [{"id": "...", "keep": true/false, "reason": "short 4-8 word reason"}]}'
        )
        resp = await litellm.acompletion(
            model=model,
            api_key=api_key,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.05,
            timeout=25,
        )
        parsed = json.loads(resp.choices[0].message.content or "{}")
        decisions: dict[str, tuple[bool, str]] = {}
        for item in parsed.get("decisions") or []:
            if isinstance(item, dict) and item.get("id"):
                decisions[str(item["id"])] = (
                    bool(item.get("keep", True)),
                    str(item.get("reason") or "AI role check")[:120],
                )
        for j in jobs:
            if j.id not in decisions:
                decisions[j.id] = evaluate_job_role_alignment(j, intent)
        return decisions
    except Exception as exc:
        logger.warning(f"LLM batch role filter failed, using deterministic role intelligence: {exc}")
        return {j.id: evaluate_job_role_alignment(j, intent) for j in jobs}
