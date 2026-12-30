"""Create tables, demo users, the demo company database and the shared company documents.

    python -m scripts.seed            # idempotent
    python -m scripts.seed --reset    # also rebuild the demo company database

Demo accounts (password from DEMO_PASSWORD, default shown in .env.example):
    admin    – admin     (everything, can approve anyone's actions)
    olivia   – operator  (read + write + finance data, can approve others' actions)
    alice    – user      (read + write tools, no finance data, approves her own actions)
    victor   – viewer    (read-only tools, no finance data)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import shutil
import uuid
from pathlib import Path

from sqlalchemy import delete, select

from backend.app.config import PROJECT_ROOT, get_settings
from backend.app.database.connection import async_engine, async_session_factory, init_db
from backend.app.database.models import Document, DocumentAccess, DocumentChunk, User
from backend.app.mcp.servers.demo_data import build_demo_database
from backend.app.rag.service import ingest_document
from backend.app.security.auth import hash_password
from backend.app.security.demo import DEMO_ACCOUNTS

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("seed")

SAMPLE_DOCS = PROJECT_ROOT / "sample_docs"


async def seed_users(password: str) -> list[User]:
    users = []
    async with async_session_factory() as session:
        for account in DEMO_ACCOUNTS:
            username, role = account.username, account.role
            user = (await session.execute(
                select(User).where(User.username == username)
            )).scalar_one_or_none()
            if user is None:
                user = User(username=username, email=account.email,
                            full_name=account.full_name, role=role,
                            hashed_password=hash_password(password))
                session.add(user)
                logger.info("Created user %s (%s)", username, role)
            users.append(user)
        await session.commit()
    return users


# Company documents: stored once (owned by the admin) and shared by role.
# The board report has company finances, so only admins and operators may read it.
ALL_ROLES = ("admin", "operator", "user", "viewer")
COMPANY_DOC_ACCESS: dict[str, tuple[str, ...]] = {
    "employee_handbook.md": ALL_ROLES,
    "expense_policy.md": ALL_ROLES,
    "it_security_policy.md": ALL_ROLES,
    "board_report_q3_2025.md": ("admin", "operator"),
}


async def seed_documents(owner: User, users: list[User]) -> None:
    settings = get_settings()
    async with async_session_factory() as session:
        # Older seeds copied every sample document into every user's own library,
        # which let any employee read the board report. Remove those copies.
        stale = (await session.execute(
            select(Document).where(Document.filename.in_(COMPANY_DOC_ACCESS),
                                   Document.uploaded_by.in_([u.id for u in users
                                                             if u.id != owner.id]))
        )).scalars().all()
        for doc in stale:
            await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
            await session.delete(doc)
            Path(doc.file_path).unlink(missing_ok=True)
            logger.info("Removed per-user copy of %s", doc.filename)

        existing = {d.filename: d for d in (await session.execute(
            select(Document).where(Document.uploaded_by == owner.id,
                                   Document.filename.in_(COMPANY_DOC_ACCESS))
        )).scalars()}
        for name, roles in COMPANY_DOC_ACCESS.items():
            doc = existing.get(name)
            if doc is None or doc.status != "ready":
                source = SAMPLE_DOCS / name
                doc_id = uuid.uuid4()
                target = Path(settings.UPLOAD_DIR) / str(owner.id) / f"{doc_id}{source.suffix}"
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                doc = Document(id=doc_id, uploaded_by=owner.id, filename=name,
                               file_path=str(target), file_type=source.suffix.lstrip("."),
                               file_size_bytes=target.stat().st_size, status="pending")
                session.add(doc)
                await session.flush()
                chunks = await ingest_document(session, doc)
                logger.info("Indexed %s (%d chunks)", name, chunks)
            # Make the access list exactly match COMPANY_DOC_ACCESS.
            await session.execute(
                delete(DocumentAccess).where(DocumentAccess.document_id == doc.id))
            session.add_all(DocumentAccess(document_id=doc.id, role=r) for r in roles)
            logger.info("%s readable by: %s", name, ", ".join(roles))
        await session.commit()


async def main(reset: bool) -> None:
    settings = get_settings()
    await init_db()
    build_demo_database(settings.DEMO_DB_PATH, overwrite=reset)
    logger.info("Demo company database: %s", settings.DEMO_DB_PATH)

    users = await seed_users(os.environ.get("DEMO_PASSWORD", "NexusDemo2026!"))
    admin = next(u for u in users if u.role == "admin")
    await seed_documents(admin, users)
    await async_engine.dispose()
    logger.info("Seed complete")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    asyncio.run(main(parser.parse_args().reset))
