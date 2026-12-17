"""
Standalone Playwright step-by-step auto-apply runner for local or Docker worker environments.

Usage:
    python -m app.workers.playwright_runner --url https://boards.greenhouse.io/... --email you@example.com
"""

import argparse
import asyncio
import json

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.engine.auto_apply import execute_playwright_auto_apply
from app.models.entities import CandidateProfile, CandidateSkill, User


async def _run(url: str, email: str, submit: bool) -> int:
    async with AsyncSessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == email))
        if user is None:
            print(json.dumps({"error": f"User not found for email {email}"}))
            return 1
        profile = await db.scalar(
            select(CandidateProfile).where(CandidateProfile.user_id == user.id)
        )
        skills = (
            await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == user.id))
        ).all()
        result = await execute_playwright_auto_apply(
            url, user, profile, list(skills), submit=submit
        )
        # Avoid dumping huge base64 screenshot in terminal stdout
        summary = {k: v for k, v in result.items() if k != "screenshot_b64"}
        summary["has_screenshot"] = bool(result.get("screenshot_b64"))
        print(json.dumps(summary, indent=2))
        return 0 if result.get("executed") else 2


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Playwright Auto-Apply for a job URL")
    parser.add_argument("--url", required=True, help="Target application URL")
    parser.add_argument("--email", required=True, help="Registered user email in DB")
    parser.add_argument("--submit", action="store_true", help="Click submit after filling fields")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_run(args.url, args.email, args.submit)))


if __name__ == "__main__":
    main()
