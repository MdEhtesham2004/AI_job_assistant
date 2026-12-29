"""Phase 27: read every company board (Beat, nightly) into the shared catalog."""

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

import structlog
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.integrations.job_boards import BOARDS, BoardError, board_client, fetch_board
from app.services.job_catalog import store_board

logger = structlog.get_logger("app.job_boards")
LAST_RUN_KEY = "job_boards:last_run"  # shown in Admin › System
PAUSE_SECONDS = 1.0  # between boards: both providers are read politely


async def refresh_boards(session: AsyncSession, settings: Settings, redis: Redis) -> dict[str, Any]:
    """One board after another. A board that fails keeps its jobs and never stops the others."""
    jobs = added = closed = 0
    failed: list[str] = []
    async with board_client() as client:
        for board in BOARDS:
            try:
                items = await fetch_board(client, board)
                new, gone = await store_board(
                    session, board.prefix, items, dedupe_days=settings.job_dedupe_days
                )
            except Exception as exc:
                await session.rollback()
                failed.append(board.company)
                reason = str(exc) if isinstance(exc, BoardError) else type(exc).__name__
                logger.warning("job_boards.failed", board=board.company, error=reason)
            else:
                jobs, added, closed = jobs + len(items), added + new, closed + gone
            await asyncio.sleep(PAUSE_SECONDS)
    summary = {
        "finished_at": datetime.now(UTC).isoformat(),
        "boards": len(BOARDS),
        "failed": failed,
        "jobs": jobs,
        "added": added,
        "closed": closed,
    }
    await redis.set(LAST_RUN_KEY, json.dumps(summary))
    logger.info("job_boards.done", **summary)
    return summary
