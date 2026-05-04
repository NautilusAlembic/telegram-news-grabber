import asyncio
import logging
import datetime
from pathlib import Path

from telethon import TelegramClient, events
from telethon.tl.types import (
    Channel,
    MessageMediaPhoto,
    MessageMediaDocument,
    MessageMediaWebPage,
)
from sqlalchemy import select

from app.config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_SESSION_NAME
from app.database import async_session
from app.models import SourceChannel, TargetChannel, ChannelMapping, GrabbedMessage

logger = logging.getLogger(__name__)

client: TelegramClient | None = None
_running = False


async def get_client() -> TelegramClient:
    global client
    if client is None:
        client = TelegramClient(
            TELEGRAM_SESSION_NAME,
            TELEGRAM_API_ID,
            TELEGRAM_API_HASH,
        )
    if not client.is_connected():
        await client.connect()
    return client


async def start_client() -> TelegramClient:
    c = await get_client()
    if not await c.is_user_authorized():
        logger.warning(
            "Telegram client is not authorized. "
            "Run 'python -m app.auth' to authenticate first."
        )
        raise RuntimeError("Telegram client not authorized. Run: python -m app.auth")
    return c


async def resolve_channel(channel_id_or_username: str) -> tuple[int | None, str]:
    """Resolve a channel by username or numeric ID. Returns (entity_id, title)."""
    c = await start_client()
    try:
        if channel_id_or_username.lstrip("-").isdigit():
            entity_id = int(channel_id_or_username)
            entity = await c.get_entity(entity_id)
        else:
            username = channel_id_or_username.lstrip("@")
            entity = await c.get_entity(username)
            entity_id = entity.id

        title = getattr(entity, "title", None) or getattr(entity, "username", "") or str(entity_id)
        return entity_id, title
    except Exception as e:
        logger.error(f"Failed to resolve channel '{channel_id_or_username}': {e}")
        return None, ""


async def grab_and_post() -> dict:
    """Grab new messages from source channels and post to target channels."""
    stats = {"grabbed": 0, "posted": 0, "errors": 0}

    try:
        c = await start_client()
    except RuntimeError:
        logger.error("Cannot grab: Telegram client not authorized")
        return stats

    async with async_session() as session:
        mappings_result = await session.execute(
            select(ChannelMapping)
            .where(ChannelMapping.is_active.is_(True))
            .options()
        )
        mappings = mappings_result.scalars().all()

        if not mappings:
            logger.debug("No active mappings found")
            return stats

        source_ids = {m.source_channel_id for m in mappings}

        sources_result = await session.execute(
            select(SourceChannel)
            .where(SourceChannel.id.in_(source_ids))
            .where(SourceChannel.is_active.is_(True))
        )
        sources = {s.id: s for s in sources_result.scalars().all()}

        target_ids = {m.target_channel_id for m in mappings}
        targets_result = await session.execute(
            select(TargetChannel)
            .where(TargetChannel.id.in_(target_ids))
            .where(TargetChannel.is_active.is_(True))
        )
        targets = {t.id: t for t in targets_result.scalars().all()}

        for source_id, source in sources.items():
            try:
                channel_entity = await _resolve_entity(c, source.channel_id)
                if channel_entity is None:
                    continue

                min_id = source.last_message_id or 0
                messages = await c.get_messages(
                    channel_entity, limit=50, min_id=min_id
                )

                if not messages:
                    continue

                messages = sorted(messages, key=lambda m: m.id)

                source_mappings = [
                    m for m in mappings
                    if m.source_channel_id == source_id and m.target_channel_id in targets
                ]

                max_msg_id = source.last_message_id or 0

                for msg in messages:
                    if msg.id <= (source.last_message_id or 0):
                        continue
                    if not msg.text and not msg.media:
                        continue

                    has_media = msg.media is not None and not isinstance(
                        msg.media, MessageMediaWebPage
                    )

                    grabbed = GrabbedMessage(
                        source_channel_id=source_id,
                        original_message_id=msg.id,
                        text=msg.text or "",
                        has_media=has_media,
                    )
                    session.add(grabbed)
                    stats["grabbed"] += 1

                    for mapping in source_mappings:
                        target = targets[mapping.target_channel_id]
                        try:
                            target_entity = await _resolve_entity(c, target.channel_id)
                            if target_entity is None:
                                continue

                            if has_media:
                                await c.send_message(
                                    target_entity,
                                    msg.text or "",
                                    file=msg.media,
                                )
                            else:
                                await c.send_message(
                                    target_entity,
                                    msg.text or "",
                                )

                            grabbed.is_posted = True
                            grabbed.posted_at = datetime.datetime.utcnow()
                            stats["posted"] += 1
                        except Exception as e:
                            logger.error(
                                f"Error posting to {target.channel_id}: {e}"
                            )
                            stats["errors"] += 1

                    if msg.id > max_msg_id:
                        max_msg_id = msg.id

                source.last_message_id = max_msg_id
                await session.commit()

            except Exception as e:
                logger.error(f"Error grabbing from {source.channel_id}: {e}")
                stats["errors"] += 1

    return stats


async def _resolve_entity(c: TelegramClient, channel_id: str):
    """Resolve a Telegram entity from a channel_id string."""
    try:
        if channel_id.lstrip("-").isdigit():
            return await c.get_entity(int(channel_id))
        return await c.get_entity(channel_id.lstrip("@"))
    except Exception as e:
        logger.error(f"Cannot resolve entity '{channel_id}': {e}")
        return None


async def grabber_loop() -> None:
    """Main loop that periodically grabs and posts messages."""
    global _running
    from app.config import GRAB_INTERVAL_SECONDS

    _running = True
    logger.info(f"Grabber loop started (interval: {GRAB_INTERVAL_SECONDS}s)")

    while _running:
        try:
            stats = await grab_and_post()
            if stats["grabbed"] or stats["posted"]:
                logger.info(
                    f"Cycle complete: grabbed={stats['grabbed']}, "
                    f"posted={stats['posted']}, errors={stats['errors']}"
                )
        except Exception as e:
            logger.error(f"Grabber loop error: {e}")

        await asyncio.sleep(GRAB_INTERVAL_SECONDS)


def stop_grabber() -> None:
    global _running
    _running = False
    logger.info("Grabber loop stop requested")
