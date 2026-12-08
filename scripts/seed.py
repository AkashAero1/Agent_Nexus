"""Create tables, demo users, the demo company database and an indexed sample library.

    python -m scripts.seed            # idempotent
    python -m scripts.seed --reset    # also rebuild the demo company database

Demo accounts (password from DEMO_PASSWORD, default shown in .env.example):
    admin    – admin     (everything, can approve anyone's actions)
    olivia   – operator  (read + write tools, can approve others' actions)
    alice    – user      (read + write tools, approves her own actions)
    victor   – viewer    (read-only tools)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import shutil
import uuid
from pathlib import Path

from sqlalchemy import select

from backend.app.config import PROJECT_ROOT, get_settings
from backend.app.database.connection import async_engine, async_session_factory, init_db
from backend.app.database.models import Document, User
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


async def seed_documents(user: User) -> None:
    settings = get_settings()
    async with async_session_factory() as session:
        existing = set((await session.execute(
            select(Document.filename).where(Document.uploaded_by == user.id,
                                            Document.status == "ready")
        )).scalars())
        for source in sorted(SAMPLE_DOCS.glob("*.md")):
            if source.name in existing:
                continue
            doc_id = uuid.uuid4()
            target = Path(settings.UPLOAD_DIR) / str(user.id) / f"{doc_id}{source.suffix}"
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            doc = Document(id=doc_id, uploaded_by=user.id, filename=source.name,
                           file_path=str(target), file_type=source.suffix.lstrip("."),
                           file_size_bytes=target.stat().st_size, status="pending")
            session.add(doc)
            await session.flush()
            chunks = await ingest_document(session, doc)
            logger.info("Indexed %s for %s (%d chunks)", source.name, user.username, chunks)
        await session.commit()


async def main(reset: bool) -> None:
    settings = get_settings()
    await init_db()
    build_demo_database(settings.DEMO_DB_PATH, overwrite=reset)
    logger.info("Demo company database: %s", settings.DEMO_DB_PATH)

    users = await seed_users(os.environ.get("DEMO_PASSWORD", "NexusDemo2026!"))
    for user in users:
        await seed_documents(user)
    await async_engine.dispose()
    logger.info("Seed complete")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    asyncio.run(main(parser.parse_args().reset))
