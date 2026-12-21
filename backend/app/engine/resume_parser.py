import io
import json
import re
from typing import Any

from loguru import logger

from app.engine.matcher import _resolve_llm_api_key
from app.core.config import get_settings
from app.sources.base import COMMON_SKILLS_VOCAB

EXTENDED_SKILLS_VOCAB = sorted(
    set(COMMON_SKILLS_VOCAB)
    | {
        "html",
        "css",
        "tailwind css",
        "next.js",
        "express",
        "nest.js",
        "prisma",
        "mongodb",
        "sqlite",
        "sqlalchemy",
        "pydantic",
        "alembic",
        "playwright",
        "selenium",
        "pytest",
        "jest",
        "cypress",
        "terraform",
        "ansible",
        "nginx",
        "kafka",
        "rabbitmq",
        "elasticsearch",
        "snowflake",
        "spark",
        "pandas",
        "numpy",
        "scikit-learn",
        "hugging face",
        "openai",
        "anthropic",
        "vercel",
        "supabase",
        "neon",
        "stripe",
        "oauth",
        "jwt",
        "microservices",
        "system design",
    }
)


def _clean_extracted_url(url: str) -> str:
    return (url or "").strip().rstrip(".,;)>]\"'")


def _extract_pdf_hyperlinks(reader: Any) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for page in getattr(reader, "pages", []):
        try:
            annots = page.get("/Annots") or []
            if hasattr(annots, "get_object"):
                annots = annots.get_object()
            for annot_ref in annots:
                annot = annot_ref.get_object() if hasattr(annot_ref, "get_object") else annot_ref
                if not isinstance(annot, dict):
                    continue
                action = annot.get("/A")
                if hasattr(action, "get_object"):
                    action = action.get_object()
                if isinstance(action, dict):
                    raw_uri = action.get("/URI")
                    if raw_uri is not None:
                        uri = _clean_extracted_url(str(raw_uri))
                        if uri.lower().startswith(("http://", "https://")) and uri.lower() not in seen:
                            seen.add(uri.lower())
                            found.append(uri)
        except Exception:
            continue
    return found


def _extract_docx_hyperlinks(doc: Any) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    try:
        for rel in doc.part.rels.values():
            if "hyperlink" in str(getattr(rel, "reltype", "")).lower():
                uri = _clean_extracted_url(str(getattr(rel, "target_ref", "")))
                if uri.lower().startswith(("http://", "https://")) and uri.lower() not in seen:
                    seen.add(uri.lower())
                    found.append(uri)
    except Exception:
        pass
    return found


def extract_text_from_resume(
    filename: str | None, content_type: str | None, raw_bytes: bytes
) -> tuple[str, str]:
    """Extract clean plain text (and embedded profile hyperlinks) from PDF, DOCX, or TXT/MD uploads."""
    fname = (filename or "").lower().strip()
    ctype = (content_type or "").lower().strip()

    if fname.endswith(".pdf") or "pdf" in ctype or raw_bytes[:5] == b"%PDF-":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        pages: list[str] = []
        for page in reader.pages:
            txt = page.extract_text() or ""
            if txt.strip():
                pages.append(txt.strip())
        cleaned = _normalize_whitespace("\n\n".join(pages))
        pdf_links = [
            u
            for u in _extract_pdf_hyperlinks(reader)
            if u.lower() not in cleaned.lower()
            and not any(skip in u.lower() for skip in ("w3.org", "schemas.", "adobe.com"))
        ]
        if pdf_links:
            cleaned = _normalize_whitespace(f"{cleaned}\n\nEmbedded Links: " + " | ".join(pdf_links))
        return cleaned, "application/pdf"

    if (
        fname.endswith(".docx")
        or "wordprocessingml" in ctype
        or (raw_bytes[:2] == b"PK" and fname.endswith(".docx"))
    ):
        from docx import Document

        doc = Document(io.BytesIO(raw_bytes))
        chunks: list[str] = []
        for para in doc.paragraphs:
            if para.text.strip():
                chunks.append(para.text.strip())
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    chunks.append(" | ".join(cells))
        cleaned = _normalize_whitespace("\n".join(chunks))
        docx_links = [
            u
            for u in _extract_docx_hyperlinks(doc)
            if u.lower() not in cleaned.lower()
            and not any(skip in u.lower() for skip in ("w3.org", "schemas."))
        ]
        if docx_links:
            cleaned = _normalize_whitespace(f"{cleaned}\n\nEmbedded Links: " + " | ".join(docx_links))
        return (
            cleaned,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    decoded = raw_bytes.decode("utf-8", errors="ignore")
    if not decoded.strip():
        decoded = raw_bytes.decode("latin-1", errors="ignore")
    return _normalize_whitespace(decoded), content_type or "text/plain"


def _normalize_whitespace(text: str) -> str:
    text = re.sub(r"\r\n?", "\n", text or "")
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_skills_from_text(text: str) -> list[str]:
    lowered = f" {(text or '').lower()} "
    found: list[str] = []
    for skill in EXTENDED_SKILLS_VOCAB:
        pattern = r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            found.append(skill.title() if len(skill) > 3 else skill.upper())
    # Deduplicate preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for s in found:
        key = s.lower()
        if key not in seen:
            seen.add(key)
            unique.append(s)
    return unique[:35]


def extract_profile_insights(resume_text: str) -> dict[str, Any]:
    """Deterministically extract structured career fields from parsed resume text."""
    text = resume_text or ""
    phone_match = re.search(
        r"(\+?\d{1,3}[\s.-]?)?\(?\d{3,5}\)?[\s.-]?\d{3,4}[\s.-]?\d{3,4}", text
    )
    linkedin_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_.\-%/]+", text, re.I)
    github_match = re.search(r"https?://(?:www\.)?github\.com/[A-Za-z0-9_.\-]+", text, re.I)
    urls = [_clean_extracted_url(u) for u in re.findall(r"https?://[^\s<>()\"']+", text)]
    coding_profiles = ("linkedin.com", "github.com", "leetcode.com", "hackerrank.com", "codechef.com")
    portfolio_url = next(
        (u for u in urls if not any(dom in u.lower() for dom in coding_profiles)),
        None,
    )
    exp_match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience", text, re.I)
    experience_years = float(exp_match.group(1)) if exp_match else 0.0

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    headline = ""
    for ln in lines[:6]:
        if "@" in ln or "http" in ln.lower() or len(ln) < 6:
            continue
        if len(ln) <= 120:
            headline = ln
            break

    skills = extract_skills_from_text(text)
    summary = " ".join(lines[:4])[:500] if lines else ""

    return {
        "headline": headline[:255],
        "summary": summary,
        "phone": phone_match.group(0).strip() if phone_match else None,
        "linkedin_url": linkedin_match.group(0) if linkedin_match else None,
        "github_url": github_match.group(0) if github_match else None,
        "portfolio_url": portfolio_url,
        "experience_years": experience_years,
        "skills": skills,
    }


async def extract_profile_insights_with_llm(resume_text: str) -> dict[str, Any]:
    """Use LiteLLM when configured to refine extracted resume fields, with deterministic fallback."""
    base = extract_profile_insights(resume_text)
    api_key = _resolve_llm_api_key()
    if not api_key or len(resume_text.strip()) < 60:
        return base

    settings = get_settings()
    try:
        from litellm import acompletion

        resp = await acompletion(
            model=settings.LLM_MODEL,
            api_key=api_key,
            temperature=0.1,
            max_tokens=500,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract structured resume fields into JSON with keys: "
                        "headline (string), summary (2-3 sentence string), "
                        "experience_years (number), skills (array of concise skill strings), "
                        "location (string or null)."
                    ),
                },
                {"role": "user", "content": resume_text[:6000]},
            ],
        )
        raw = resp.choices[0].message.content or "{}"
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            if parsed.get("headline"):
                base["headline"] = str(parsed["headline"])[:255]
            if parsed.get("summary"):
                base["summary"] = str(parsed["summary"])[:1500]
            if isinstance(parsed.get("experience_years"), (int, float)):
                base["experience_years"] = max(0.0, float(parsed["experience_years"]))
            if isinstance(parsed.get("skills"), list) and parsed["skills"]:
                merged = list(
                    dict.fromkeys([str(s).strip() for s in parsed["skills"] if str(s).strip()] + base["skills"])
                )
                base["skills"] = merged[:35]
            if parsed.get("location"):
                base["location"] = str(parsed["location"])[:255]
    except Exception as exc:
        logger.warning(f"LLM resume insight extraction fell back to deterministic parser: {exc}")

    return base
