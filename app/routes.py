import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Form, Request
from sqlalchemy import delete, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import SourceChannel, TargetChannel, ChannelMapping, GrabbedMessage
from app.grabber import resolve_channel, grab_and_post

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


async def require_auth(request: Request) -> None:
    if request.session.get("user_id") is None:
        raise HTTPException(status_code=401, detail="Требуется авторизация")


Session = Annotated[AsyncSession, Depends(get_session)]
Auth = Annotated[None, Depends(require_auth)]


# ──────────────── Source Channels ────────────────

@router.get("/sources")
async def list_sources(session: Session, _auth: Auth = None):
    result = await session.execute(
        select(SourceChannel).order_by(SourceChannel.created_at.desc())
    )
    sources = result.scalars().all()
    return [
        {
            "id": s.id,
            "channel_id": s.channel_id,
            "title": s.title,
            "is_active": s.is_active,
            "last_message_id": s.last_message_id,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in sources
    ]


@router.post("/sources")
async def add_source(
    session: Session,
    channel_id: Annotated[str, Form()],
    _auth: Auth = None,
):
    channel_id = channel_id.strip()
    if not channel_id:
        raise HTTPException(400, "Channel ID is required")

    existing = await session.execute(
        select(SourceChannel).where(SourceChannel.channel_id == channel_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(400, f"Source channel '{channel_id}' already exists")

    entity_id, title = await resolve_channel(channel_id)
    if entity_id is None:
        raise HTTPException(400, f"Cannot resolve channel '{channel_id}'. Check the username or ID.")

    final_channel_id = str(entity_id) if channel_id.lstrip("-").isdigit() is False else channel_id
    if not channel_id.lstrip("-").isdigit():
        final_channel_id = channel_id

    source = SourceChannel(
        channel_id=channel_id,
        title=title or channel_id,
        is_active=True,
        last_message_id=0,
    )
    session.add(source)
    await session.commit()
    await session.refresh(source)

    return {"id": source.id, "channel_id": source.channel_id, "title": source.title}


@router.delete("/sources/{source_id}")
async def delete_source(source_id: int, session: Session, _auth: Auth = None):
    result = await session.execute(
        select(SourceChannel).where(SourceChannel.id == source_id)
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(404, "Source channel not found")
    await session.delete(source)
    await session.commit()
    return {"ok": True}


@router.post("/sources/{source_id}/toggle")
async def toggle_source(source_id: int, session: Session, _auth: Auth = None):
    result = await session.execute(
        select(SourceChannel).where(SourceChannel.id == source_id)
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(404, "Source channel not found")
    source.is_active = not source.is_active
    await session.commit()
    return {"id": source.id, "is_active": source.is_active}


# ──────────────── Target Channels ────────────────

@router.get("/targets")
async def list_targets(session: Session, _auth: Auth = None):
    result = await session.execute(
        select(TargetChannel).order_by(TargetChannel.created_at.desc())
    )
    targets = result.scalars().all()
    return [
        {
            "id": t.id,
            "channel_id": t.channel_id,
            "title": t.title,
            "is_active": t.is_active,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in targets
    ]


@router.post("/targets")
async def add_target(
    session: Session,
    channel_id: Annotated[str, Form()],
    _auth: Auth = None,
):
    channel_id = channel_id.strip()
    if not channel_id:
        raise HTTPException(400, "Channel ID is required")

    existing = await session.execute(
        select(TargetChannel).where(TargetChannel.channel_id == channel_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(400, f"Target channel '{channel_id}' already exists")

    entity_id, title = await resolve_channel(channel_id)
    if entity_id is None:
        raise HTTPException(400, f"Cannot resolve channel '{channel_id}'. Check the username or ID.")

    target = TargetChannel(
        channel_id=channel_id,
        title=title or channel_id,
        is_active=True,
    )
    session.add(target)
    await session.commit()
    await session.refresh(target)

    return {"id": target.id, "channel_id": target.channel_id, "title": target.title}


@router.delete("/targets/{target_id}")
async def delete_target(target_id: int, session: Session, _auth: Auth = None):
    result = await session.execute(
        select(TargetChannel).where(TargetChannel.id == target_id)
    )
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(404, "Target channel not found")
    await session.delete(target)
    await session.commit()
    return {"ok": True}


@router.post("/targets/{target_id}/toggle")
async def toggle_target(target_id: int, session: Session, _auth: Auth = None):
    result = await session.execute(
        select(TargetChannel).where(TargetChannel.id == target_id)
    )
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(404, "Target channel not found")
    target.is_active = not target.is_active
    await session.commit()
    return {"id": target.id, "is_active": target.is_active}


# ──────────────── Mappings ────────────────

@router.get("/mappings")
async def list_mappings(session: Session, _auth: Auth = None):
    result = await session.execute(
        select(ChannelMapping).order_by(ChannelMapping.created_at.desc())
    )
    mappings = result.scalars().all()

    items = []
    for m in mappings:
        src = await session.get(SourceChannel, m.source_channel_id)
        tgt = await session.get(TargetChannel, m.target_channel_id)
        items.append({
            "id": m.id,
            "source_channel_id": m.source_channel_id,
            "target_channel_id": m.target_channel_id,
            "source_title": src.title if src else "Unknown",
            "source_channel": src.channel_id if src else "?",
            "target_title": tgt.title if tgt else "Unknown",
            "target_channel": tgt.channel_id if tgt else "?",
            "is_active": m.is_active,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        })
    return items


@router.post("/mappings")
async def add_mapping(
    session: Session,
    source_id: Annotated[int, Form()],
    target_id: Annotated[int, Form()],
    _auth: Auth = None,
):
    src = await session.get(SourceChannel, source_id)
    if not src:
        raise HTTPException(400, "Source channel not found")
    tgt = await session.get(TargetChannel, target_id)
    if not tgt:
        raise HTTPException(400, "Target channel not found")

    existing = await session.execute(
        select(ChannelMapping).where(
            ChannelMapping.source_channel_id == source_id,
            ChannelMapping.target_channel_id == target_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(400, "This mapping already exists")

    mapping = ChannelMapping(
        source_channel_id=source_id,
        target_channel_id=target_id,
        is_active=True,
    )
    session.add(mapping)
    await session.commit()
    await session.refresh(mapping)

    return {
        "id": mapping.id,
        "source_title": src.title,
        "target_title": tgt.title,
    }


@router.delete("/mappings/{mapping_id}")
async def delete_mapping(mapping_id: int, session: Session, _auth: Auth = None):
    result = await session.execute(
        select(ChannelMapping).where(ChannelMapping.id == mapping_id)
    )
    mapping = result.scalar_one_or_none()
    if not mapping:
        raise HTTPException(404, "Mapping not found")
    await session.delete(mapping)
    await session.commit()
    return {"ok": True}


@router.post("/mappings/{mapping_id}/toggle")
async def toggle_mapping(mapping_id: int, session: Session, _auth: Auth = None):
    result = await session.execute(
        select(ChannelMapping).where(ChannelMapping.id == mapping_id)
    )
    mapping = result.scalar_one_or_none()
    if not mapping:
        raise HTTPException(404, "Mapping not found")
    mapping.is_active = not mapping.is_active
    await session.commit()
    return {"id": mapping.id, "is_active": mapping.is_active}


# ──────────────── Stats & Actions ────────────────

@router.get("/stats")
async def get_stats(session: Session, _auth: Auth = None):
    sources_count = await session.scalar(select(func.count(SourceChannel.id)))
    targets_count = await session.scalar(select(func.count(TargetChannel.id)))
    mappings_count = await session.scalar(select(func.count(ChannelMapping.id)))
    grabbed_count = await session.scalar(select(func.count(GrabbedMessage.id)))
    posted_count = await session.scalar(
        select(func.count(GrabbedMessage.id)).where(GrabbedMessage.is_posted.is_(True))
    )

    return {
        "sources": sources_count or 0,
        "targets": targets_count or 0,
        "mappings": mappings_count or 0,
        "grabbed": grabbed_count or 0,
        "posted": posted_count or 0,
    }


@router.post("/grab-now")
async def trigger_grab(_auth: Auth = None):
    """Manually trigger a grab cycle."""
    try:
        stats = await grab_and_post()
        return {"ok": True, "stats": stats}
    except RuntimeError as e:
        raise HTTPException(500, str(e))


@router.get("/messages")
async def list_messages(session: Session, limit: int = 50, offset: int = 0, _auth: Auth = None):
    result = await session.execute(
        select(GrabbedMessage)
        .order_by(GrabbedMessage.grabbed_at.desc())
        .limit(limit)
        .offset(offset)
    )
    messages = result.scalars().all()

    items = []
    for m in messages:
        src = await session.get(SourceChannel, m.source_channel_id)
        items.append({
            "id": m.id,
            "source_title": src.title if src else "Unknown",
            "original_message_id": m.original_message_id,
            "text": (m.text[:200] + "...") if m.text and len(m.text) > 200 else m.text,
            "has_media": m.has_media,
            "is_posted": m.is_posted,
            "grabbed_at": m.grabbed_at.isoformat() if m.grabbed_at else None,
            "posted_at": m.posted_at.isoformat() if m.posted_at else None,
        })
    return items
