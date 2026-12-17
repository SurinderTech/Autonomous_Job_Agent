from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.db.session import get_db
from app.models.entities import User, UserIntegration
from app.schemas.api import IntegrationStatusResponse, IntegrationUpsertRequest

router = APIRouter(prefix="/integrations", tags=["integrations"])

PROVIDER_CATALOG: list[dict[str, str]] = [
    {
        "provider": "greenhouse",
        "label": "Greenhouse ATS",
        "category": "ATS Boards",
        "env_attr": "GREENHOUSE_API_KEY",
        "docs_hint": "Optional Harvest/Job Board API key (public board slugs work without a key)",
    },
    {
        "provider": "lever",
        "label": "Lever ATS",
        "category": "ATS Boards",
        "env_attr": "LEVER_API_KEY",
        "docs_hint": "Optional Lever API key (public postings API works without a key)",
    },
    {
        "provider": "ashby",
        "label": "Ashby ATS",
        "category": "ATS Boards",
        "env_attr": "ASHBY_API_KEY",
        "docs_hint": "Optional Ashby Posting API key",
    },
    {
        "provider": "smartrecruiters",
        "label": "SmartRecruiters",
        "category": "ATS Boards",
        "env_attr": "SMARTRECRUITERS_API_KEY",
        "docs_hint": "Optional SmartRecruiters API key",
    },
    {
        "provider": "workable",
        "label": "Workable",
        "category": "ATS Boards",
        "env_attr": "WORKABLE_API_TOKEN",
        "docs_hint": "Optional Workable API access token",
    },
    {
        "provider": "adzuna",
        "label": "Adzuna Search",
        "category": "Job Aggregators",
        "env_attr": "ADZUNA_APP_KEY",
        "docs_hint": "App ID & App Key for Adzuna job search API",
    },
    {
        "provider": "jooble",
        "label": "Jooble Search",
        "category": "Job Aggregators",
        "env_attr": "JOOBLE_API_KEY",
        "docs_hint": "Jooble REST API key",
    },
    {
        "provider": "firecrawl",
        "label": "Firecrawl v2 Scraper",
        "category": "Web Scraping",
        "env_attr": "FIRECRAWL_API_KEY",
        "docs_hint": "Scrapes career pages & job links cleanly into Markdown",
    },
    {
        "provider": "openrouter",
        "label": "OpenRouter LLM",
        "category": "AI Models",
        "env_attr": "OPENROUTER_API_KEY",
        "docs_hint": "Powers ATS tailoring, cover emails & 6-criterion matching",
    },
    {
        "provider": "groq",
        "label": "Groq LLM",
        "category": "AI Models",
        "env_attr": "GROQ_API_KEY",
        "docs_hint": "Ultra-fast inference fallback for matching & form answers",
    },
    {
        "provider": "gemini",
        "label": "Google Gemini",
        "category": "AI Models",
        "env_attr": "GEMINI_API_KEY",
        "docs_hint": "Gemini API key for LiteLLM matching",
    },
    {
        "provider": "brevo",
        "label": "Brevo Email",
        "category": "Outreach & Alerts",
        "env_attr": "BREVO_API_KEY",
        "docs_hint": "Sends application emails with attached resume PDF + instant alerts",
    },
    {
        "provider": "browserless",
        "label": "Browserless / Playwright CDP",
        "category": "Auto-Apply Browser",
        "env_attr": "BROWSERLESS_API_KEY",
        "docs_hint": "Paste Browserless v2 API token or full wss://... Playwright CDP WebSocket URL",
    },
]

VALID_PROVIDERS = {p["provider"] for p in PROVIDER_CATALOG}


@router.get("", response_model=list[IntegrationStatusResponse])
async def list_integrations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[IntegrationStatusResponse]:
    settings = get_settings()
    user_rows = {
        row.provider: row
        for row in (
            await db.scalars(
                select(UserIntegration).where(UserIntegration.user_id == current_user.id)
            )
        ).all()
    }

    result: list[IntegrationStatusResponse] = []
    for meta in PROVIDER_CATALOG:
        pid = meta["provider"]
        row = user_rows.get(pid)
        env_val = str(getattr(settings, meta["env_attr"], "") or "").strip()

        if row is not None and row.is_enabled:
            source = "user"
            is_configured = True
            key_hint = row.key_hint
            extra = row.extra_config
            is_enabled = row.is_enabled
        elif env_val:
            source = "env"
            is_configured = True
            key_hint = mask_secret(env_val)
            extra = {}
            is_enabled = True
        else:
            source = "none"
            is_configured = False
            key_hint = ""
            extra = row.extra_config if row else {}
            is_enabled = row.is_enabled if row else False

        result.append(
            IntegrationStatusResponse(
                provider=pid,
                label=meta["label"],
                category=meta["category"],
                docs_hint=meta["docs_hint"],
                source=source,
                is_configured=is_configured,
                is_enabled=is_enabled,
                key_hint=key_hint,
                extra_config=extra,
            )
        )
    return result


@router.put("/{provider}", response_model=IntegrationStatusResponse)
async def upsert_integration(
    provider: str,
    payload: IntegrationUpsertRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> IntegrationStatusResponse:
    pid = provider.lower().strip()
    if pid not in VALID_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported integration provider '{provider}'.",
        )
    meta = next(m for m in PROVIDER_CATALOG if m["provider"] == pid)

    row = await db.scalar(
        select(UserIntegration).where(
            UserIntegration.user_id == current_user.id,
            UserIntegration.provider == pid,
        )
    )
    encrypted = encrypt_secret(payload.api_key.strip())
    hint = mask_secret(payload.api_key.strip())
    # Verify round-trip encryption works with active SECRET_KEY
    _ = decrypt_secret(encrypted)

    if row is None:
        row = UserIntegration(
            user_id=current_user.id,
            provider=pid,
            encrypted_key=encrypted,
            key_hint=hint,
            extra_config=payload.extra_config,
            is_enabled=payload.is_enabled,
        )
        db.add(row)
    else:
        row.encrypted_key = encrypted
        row.key_hint = hint
        row.extra_config = payload.extra_config
        row.is_enabled = payload.is_enabled

    await db.commit()
    await db.refresh(row)

    return IntegrationStatusResponse(
        provider=pid,
        label=meta["label"],
        category=meta["category"],
        docs_hint=meta["docs_hint"],
        source="user",
        is_configured=True,
        is_enabled=row.is_enabled,
        key_hint=row.key_hint,
        extra_config=row.extra_config,
    )


@router.delete("/{provider}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_integration(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    pid = provider.lower().strip()
    row = await db.scalar(
        select(UserIntegration).where(
            UserIntegration.user_id == current_user.id,
            UserIntegration.provider == pid,
        )
    )
    if row is not None:
        await db.delete(row)
        await db.commit()
