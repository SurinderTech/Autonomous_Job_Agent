from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re

from loguru import logger

from app.core.config import get_settings
from app.engine.url_security import sanitize_untrusted_job_text
from app.models.entities import CandidateProfile, CandidateSkill, Job, JobMatch, JobPreference

# Canonical role families -> (title patterns, reinforcing skills)
# Used symmetrically: if a user selects ANY track (Engineering, AI, Data, Product, Marketing, Sales, Design, Finance, HR),
# they get roles in THAT chosen track and NEVER unrelated tracks unless they selected them.
ROLE_FAMILIES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "ai_ml": (
        (
            "ai engineer",
            "ai developer",
            "artificial intelligence",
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
            "back end",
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
            "ui engineer",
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
            "apprentice- software",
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
            "business analyst",
        ),
        ("sql", "pandas", "numpy", "spark", "snowflake", "python", "scikit-learn", "tableau", "power bi"),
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
            "automation tester",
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
    "design_product": (
        (
            "product manager",
            "associate product",
            "ui/ux",
            "ux designer",
            "ui designer",
            "product designer",
        ),
        ("figma", "wireframing", "user research", "roadmap"),
    ),
    "marketing_growth": (
        (
            "digital marketing",
            "seo specialist",
            "growth marketer",
            "content writer",
            "social media",
            "performance marketing",
            "marketing manager",
        ),
        ("seo", "sem", "google ads", "meta ads", "content"),
    ),
    "sales_bd": (
        (
            "sales",
            "business development",
            "bde",
            "bdr",
            "sdr",
            "account executive",
            "lead generation",
        ),
        ("crm", "salesforce", "hubspot", "cold calling"),
    ),
    "hr_ops_finance": (
        (
            "recruiter",
            "talent acquisition",
            "human resources",
            "hr executive",
            "chartered accountant",
            "accountant",
            "financial analyst",
            "commercial analyst",
            "customer support",
            "help desk",
            "nurse",
            "pharmacist",
        ),
        ("payroll", "recruiting", "tally", "accounting"),
    ),
}

# Specialized low-level / non-target stacks rejected when job title specifies them AND user didn't ask for them
SPECIALIZED_SUBTRACK_MARKERS = (
    "kernel",
    "embedded",
    "firmware",
    "fpga",
    "vlsi",
    "asic",
    "cobol",
    "mainframe",
    "sap",
    "abap",
    "salesforce",
    "servicenow",
    "wordpress",
    "php",
    "laravel",
    "drupal",
    "magento",
    "shopify",
    ".net",
    "asp.net",
    "c#",
    "java",
    "spring boot",
    "ruby on rails",
    "golang",
    "rust",
    "ios",
    "android",
    "flutter",
    "unity",
    "unreal",
    "systems engineer",
    "unit economics",
    "pricing",
    "commercial analyst",
    "hardware",
)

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
    r"\bengineering manager\b",
    r"\biii\b",
    r"\biv\b",
)

STOPWORDS = {"a", "an", "and", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with", "developer", "engineer"}

_INTENT_CACHE: dict[str, "CandidateCareerIntent"] = {}


@dataclass
class CandidateCareerIntent:
    target_roles: list[str] = field(default_factory=list)
    explicit_targets_only: bool = False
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
    for fam_id, (title_pats, _) in ROLE_FAMILIES.items():
        if any(pat in joined for pat in title_pats):
            fams.add(fam_id)

    if not fams and skills:
        for fam_id, (_, skill_pats) in ROLE_FAMILIES.items():
            if sum(1 for sk in skill_pats if sk in skills) >= 2:
                fams.add(fam_id)

    # Software engineering umbrella ONLY if explicitly targeted or user already picked software/AI/backend/fullstack
    if fams & {"ai_ml", "python_backend", "fullstack_web"}:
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
    Build user-driven career intent from explicit target roles, resume headline/text, and skills.
    Respects WHATEVER target roles any user configures in their filters.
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

    # If the user explicitly set target_roles in filters, respect those FIRST without polluting
    # them with generic unrelated resume buzzwords. Fall back to resume/headline if empty.
    explicit_targets_only = len(pref_roles) > 0
    combined_phrases = list(pref_roles)
    if not combined_phrases:
        if headline:
            combined_phrases.extend(
                p.strip() for p in re.split(r"[|/,&•\-]+", headline) if p.strip()
            )
        combined_phrases.extend(exp_roles)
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
                "headline": headline if not explicit_targets_only else "",
                "resume_head": resume_text[:1500] if not explicit_targets_only else "",
                "skills": sorted(skill_set),
                "exp": exp_ceiling,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    if cache_sig in _INTENT_CACHE:
        return _INTENT_CACHE[cache_sig]

    allow_senior = any(
        any(
            kw in r.lower()
            for kw in ("senior", "sr", "staff", "principal", "lead", "architect", "manager", "director")
        )
        for r in combined_phrases
    ) or exp_ceiling >= 5.0

    deduped_roles: list[str] = []
    seen_r: set[str] = set()
    for r in combined_phrases:
        low = r.lower()
        if len(low) >= 2 and low not in seen_r:
            seen_r.add(low)
            deduped_roles.append(r)

    families = _infer_families_from_phrases(deduped_roles, skill_set)

    api_key, model = _resolve_llm_key_and_model()
    ai_focus = ""
    if allow_llm and api_key and (deduped_roles or resume_text):
        try:
            import litellm  # type: ignore

            prompt = (
                "Summarize this candidate's exact job-role focus from their chosen filters & resume. Return ONLY JSON.\n"
                f"User Selected Target Roles: {pref_roles}\n"
                f"Headline: {headline}\n"
                f"Summary: {summary}\n"
                f"Skills: {sorted(skill_set)}\n"
                f"Max Experience Years: {exp_ceiling}\n"
                f"Resume Excerpt:\n{resume_text[:2500]}\n\n"
                "Return JSON with keys:\n"
                "- ideal_roles (list of 2-5 concise job titles strictly aligned with their target roles)\n"
                "- focus_summary (1 short sentence)."
            )
            resp = await litellm.acompletion(
                model=model,
                api_key=api_key,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.1,
                timeout=12,
            )
            data = json.loads(resp.choices[0].message.content or "{}")
            if not explicit_targets_only:
                for role in data.get("ideal_roles") or []:
                    s = str(role).strip()
                    if s and s.lower() not in seen_r:
                        seen_r.add(s.lower())
                        deduped_roles.append(s)
                families = _infer_families_from_phrases(deduped_roles, skill_set)
            ai_focus = str(data.get("focus_summary") or "").strip()
        except Exception as exc:
            logger.debug(f"LLM intent extraction fallback used: {exc}")

    intent = CandidateCareerIntent(
        target_roles=deduped_roles[:10],
        explicit_targets_only=explicit_targets_only,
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
    100% User-Filter & Resume Driven Role Alignment:
    - Shows ONLY roles matching the user's selected target roles + compatible families + resume skills.
    - Never hardcodes profession bans against users who want Marketing/Sales/Data/Design; instead filters
      strictly to whatever roles the CURRENT user actually selected.
    """
    if existing_match is not None and not existing_match.passed_deterministic_filter:
        return False, existing_match.filter_rejection_reason or "Filtered by your preferences"

    title_raw = (job.title or "").strip()
    title_low = title_raw.lower()
    desc_head = (job.description or "")[:900].lower()
    req_skills = {s.strip().lower() for s in (job.required_skills or []) if s}
    target_joined = " ".join(intent.target_roles).lower()

    # 1. Experience / Seniority check
    if not intent.allow_senior and intent.experience_ceiling <= 3.5:
        for pat in SENIORITY_REJECT_PATTERNS:
            if re.search(pat, title_low):
                return False, f"Seniority mismatch ('{title_raw}')"
        if job.experience_min is not None and job.experience_min > intent.experience_ceiling:
            return False, f"Requires {job.experience_min}+ yrs experience"

    # 2. If user hasn't picked ANY roles, skills, or uploaded a resume yet, allow discovery to show matches
    if not intent.target_roles and not intent.role_families and not intent.core_skills:
        return True, "No role restrictions configured"

    # 3. Direct phrase match against user's explicit target roles ALWAYS wins
    for target in intent.target_roles:
        t_low = target.lower().strip()
        if t_low and t_low in title_low:
            return True, f"Matches selected role '{target}'"

    # 4. Reject specialized stacks / sub-domains when explicitly in title and NOT requested in user's filters/skills
    for marker in SPECIALIZED_SUBTRACK_MARKERS:
        if re.search(rf"(?<![a-z0-9]){re.escape(marker)}(?![a-z0-9])", title_low):
            if marker not in target_joined and marker not in intent.core_skills:
                return False, f"Specialization '{marker}' outside your selected target roles"

    # 5. Classify job title into canonical families
    detected_job_families: set[str] = set()
    for fam_id, (title_pats, _) in ROLE_FAMILIES.items():
        if any(pat in title_low for pat in title_pats):
            detected_job_families.add(fam_id)

    # Reject if job clearly belongs to another family the user didn't pick
    # (e.g., Data Analyst / Marketing / Sales / Nurse / DevOps / Mobile when user asked for AI Engineer + Full Stack Developer)
    specific_job_fams = detected_job_families - {"software_general"}
    specific_user_fams = intent.role_families - {"software_general"}
    if specific_job_fams and not (specific_job_fams & intent.role_families):
        return (
            False,
            f"Role track ({', '.join(sorted(specific_job_fams))}) does not match your selected filters",
        )

    # Custom/Arbitrary user role token matching (works for ANY industry: e.g. Logistics, Supply Chain, Legal, Pharmacist, Video Editor)
    custom_tokens = {
        tok
        for r in intent.target_roles
        for tok in re.findall(r"[a-z0-9\+\.#]{3,}", r.lower())
        if tok not in STOPWORDS
    }
    title_words = set(re.findall(r"[a-z0-9\+\.#]{2,}", title_low))
    if custom_tokens & title_words:
        # Matched non-stopword core domain token from user's filter
        if not specific_job_fams or (specific_job_fams & intent.role_families):
            return True, "Matches your target role keywords"

    # Matching canonical family
    matching_fams = detected_job_families & intent.role_families
    if matching_fams:
        if matching_fams == {"software_general"}:
            # Generic "Software Engineer" title: require resume skill overlap OR explicit internship/junior + compatible stack
            skill_overlap = (req_skills & intent.core_skills) or {
                sk for sk in intent.core_skills if len(sk) >= 2 and sk in desc_head
            }
            if skill_overlap:
                return True, f"Matches Software Engineering + your stack ({', '.join(sorted(skill_overlap)[:3])})"
            if not specific_user_fams and (
                "intern" in title_low or "associate" in title_low or "junior" in title_low
            ):
                return True, "Matches entry Software Engineering focus"
            return False, "Generic Software role lacks overlap with your resume/filter stack"
        return True, f"Matches target track ({', '.join(sorted(matching_fams))})"

    return False, f"Title '{title_raw}' outside your selected target roles"


async def judge_jobs_batch_with_llm(
    jobs: list[Job],
    intent: CandidateCareerIntent,
    *,
    max_items: int = 30,
) -> dict[str, tuple[bool, str]]:
    """
    Use a single structured LLM batch call to semantically filter candidate jobs
    strictly against what the user selected in filters & resume.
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
            "You are a strict job-filter assistant. Evaluate each job ONLY against what THIS user selected in their filters and resume.\n"
            "RULES:\n"
            "1. Keep a job ONLY if its actual role matches the User Selected Target Roles below.\n"
            "2. REJECT roles outside User Selected Target Roles (for example, do not return Commercial Analyst, Kernel C Developer, Data Analyst, Marketing, Sales, etc. unless the user selected those roles).\n"
            "3. REJECT senior/staff/principal/lead/manager titles if Max Experience <= 3.\n"
            f"User Selected Target Roles: {intent.target_roles}\n"
            f"Candidate Resume Skills: {sorted(intent.core_skills)[:18]}\n"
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
            timeout=20,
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
