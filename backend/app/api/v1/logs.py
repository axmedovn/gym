from datetime import datetime, timedelta
from typing import Optional
import io
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
import openpyxl

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.core.time import TASHKENT_TZ, UTC, ensure_utc
from app.models.log import AccessLog, EventType
from app.schemas.log import AccessLogResponse, LogNoteUpdate

router = APIRouter(prefix="/logs", tags=["Logs"])

# The live feed is an attendance feed; subscription/member/tariff audit rows
# must not crowd out turnstile events before the row limit is applied.
_LOG_CATEGORY_EVENT_TYPES = {
    "kirish": (
        "FACE_VERIFIED", "MANUAL_BUTTON", "DENIED_EXPIRED", "DENIED_UNKNOWN",
        "AUTO_CHECKOUT", "MANUAL_CHECKOUT",
    ),
    "obuna": (
        "SUBSCRIPTION_CREATED", "SUBSCRIPTION_DELETED", "SUBSCRIPTION_UPDATED",
        "SUBSCRIPTION_FROZEN", "SUBSCRIPTION_UNFROZEN",
    ),
    "admin": (
        "MANUAL_VISIT_ADD", "MEMBER_CREATED", "MEMBER_UPDATED", "MEMBER_DELETED",
        "TARIFF_CREATED", "TARIFF_UPDATED", "MEMBER_BLOCKED",
        "MEMBER_UNBLOCKED", "TARIFF_DELETED",
    ),
}


def _to_tashkent_str(ts: datetime | None) -> str:
    """Convert a stored UTC timestamp to Tashkent (UTC+5) text for Excel."""
    if ts is None:
        return ""
    return ensure_utc(ts).astimezone(TASHKENT_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _utc_bound(value: datetime | None, *, end: bool) -> datetime | None:
    """Convert a naive Tashkent query datetime to UTC.

    A date-only ``date_to`` (midnight) is treated as the whole day.  Any other
    ``date_to`` is inclusive down to the microsecond.
    """
    if value is None:
        return None
    local = value.replace(tzinfo=TASHKENT_TZ) if value.tzinfo is None else value.astimezone(TASHKENT_TZ)
    if end:
        if (local.hour, local.minute, local.second, local.microsecond) == (0, 0, 0, 0):
            local += timedelta(days=1)
        else:
            local += timedelta(microseconds=1)
    return local.astimezone(UTC)


def _build_log_filters(
    *,
    event_type: str | None,
    category: str | None,
    member_id: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> list:
    filters = []
    if event_type:
        filters.append(AccessLog.event_type == event_type.strip().upper())
    if category and category != "all":
        allowed = _LOG_CATEGORY_EVENT_TYPES.get(category)
        if allowed is None:
            raise HTTPException(status_code=400, detail="Noto'g'ri jurnal kategoriyasi")
        filters.append(AccessLog.event_type.in_(allowed))
    if member_id:
        filters.append(AccessLog.member_id == member_id)
    if date_from:
        filters.append(AccessLog.timestamp >= _utc_bound(date_from, end=False))
    if date_to:
        filters.append(AccessLog.timestamp < _utc_bound(date_to, end=True))
    return filters


def _enrich_log(log: AccessLog) -> AccessLogResponse:
    row = AccessLogResponse.model_validate(log)
    if log.member:
        row.member_name = log.member.full_name + (
            " (O'chirilgan)" if getattr(log.member, "is_deleted", False) else ""
        )
    if log.admin_on_duty:
        row.admin_name = log.admin_on_duty.full_name
    return row


@router.get("", response_model=list[AccessLogResponse])
async def list_logs(
    event_type: Optional[str] = None,
    category: Optional[str] = None,
    member_id: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = Query(default=100, ge=1, le=50000),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    filters = _build_log_filters(
        event_type=event_type,
        category=category,
        member_id=member_id,
        date_from=date_from,
        date_to=date_to,
    )
    q = (
        select(AccessLog)
        .options(selectinload(AccessLog.member), selectinload(AccessLog.admin_on_duty))
        .order_by(AccessLog.timestamp.desc())
        .offset(offset)
        .limit(limit)
    )
    if filters:
        q = q.where(and_(*filters))
    result = await db.execute(q)
    return [_enrich_log(log) for log in result.scalars().all()]


@router.get("/manual-openings", response_model=list[AccessLogResponse])
async def manual_openings(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    q = (
        select(AccessLog)
        .options(selectinload(AccessLog.member), selectinload(AccessLog.admin_on_duty))
        .where(AccessLog.event_type == EventType.MANUAL_BUTTON.value)
        .order_by(AccessLog.timestamp.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(q)
    return [_enrich_log(log) for log in result.scalars().all()]


@router.patch("/{log_id}/note", response_model=AccessLogResponse)
async def update_note(
    log_id: str,
    data: LogNoteUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    result = await db.execute(
        select(AccessLog)
        .options(selectinload(AccessLog.member), selectinload(AccessLog.admin_on_duty))
        .where(AccessLog.id == log_id)
    )
    log = result.scalar_one_or_none()
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")
    log.note = data.note
    await db.commit()
    return _enrich_log(log)


def _localize_log_note_en(note: str | None) -> str:
    """Mirror the frontend's English rendering of legacy Uzbek audit notes."""
    if not note:
        return ""

    status_map = {
        "ACTIVE": "Active", "FROZEN": "Frozen", "EXPIRED": "Expired", "BLOCKED": "Blocked",
    }
    rules = [
        (r"^Qo'lda zaldan chiqarildi \((\d+) daqiqa zalda bo'lgan\)$",
         lambda m: f"Manually checked out (stayed {m[1]} minutes)"),
        (r"^Added (\d+) visits manually\.?\s*(.*)$",
         lambda m: f"Added {m[1]} visit{'' if m[1] == '1' else 's'} manually." + (f" {m[2]}" if m[2] else "")),
        (r"^Yangi obuna qo'shildi:\s*(.*)$", lambda m: f"New subscription added: {m[1]}"),
        (r"^Obuna o'chirildi:\s*(.*)$", lambda m: f"Subscription deleted: {m[1]}"),
        (r"^Yangi mijoz qo'shildi:\s*(.*)$", lambda m: f"New member added: {m[1]}"),
        (r"^Tahrirlandi:\s*(.*)$",
         lambda m: "Edited: " + m[1].replace("full_name", "Full name").replace("phone", "Phone").replace("status", "Status")),
        (r"^Mijoz o'chirildi \(arxivlandi\):\s*(.*)$", lambda m: f"Member deleted (archived): {m[1]}"),
        (r"^Rasm yangilandi$", lambda m: "Photo updated"),
        (r"^Mijoz bloklandi$", lambda m: "Member blocked"),
        (r"^Mijoz blokdan chiqarildi \(holat:\s*(.*)\)$",
         lambda m: f"Member unblocked (status: {status_map.get(m[1], m[1])})"),
        (r"^Yangi obuna:\s*(.*)$", lambda m: f"New subscription: {m[1]}"),
        (r"^Obuna o'chirildi \(arxivda saqlanadi\):\s*(.*)$", lambda m: f"Subscription deleted (archived): {m[1]}"),
        (r"^Obuna muzlatildi:\s*(.*)$", lambda m: f"Subscription frozen: {m[1]}"),
        (r"^Muzlatish bekor qilindi:\s*(.*)$", lambda m: f"Freeze cancelled: {m[1]}"),
        (r"^Obuna tahrirlandi: yangi tariff ->\s*(.*)$", lambda m: f"Subscription edited: new tariff -> {m[1]}"),
        (r"^Yangi tarif qo'shildi:\s*(.*)$", lambda m: f"New tariff added: {m[1]}"),
        (r"^Tarif tahrirlandi \((.*)\):\s*(.*)$", lambda m: f"Tariff edited ({m[1]}): {m[2]}"),
        (r"^Tarif o'chirildi \(arxivlandi\):\s*(.*)$", lambda m: f"Tariff deleted (archived): {m[1]}"),
        (r"^Avtomatik zaldan chiqarish.*$", lambda m: "Automatic checkout (gym closed / stayed over 8 hours)"),
    ]
    for pattern, render in rules:
        match = re.match(pattern, note)
        if match:
            return render(match)
    return note


@router.get("/export/excel")
async def export_excel(
    event_type: Optional[str] = None,
    category: Optional[str] = None,
    member_id: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    lang: str = Query("uz"),
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    filters = _build_log_filters(
        event_type=event_type,
        category=category,
        member_id=member_id,
        date_from=date_from,
        date_to=date_to,
    )
    q = (
        select(AccessLog)
        .options(selectinload(AccessLog.member), selectinload(AccessLog.admin_on_duty))
        .order_by(AccessLog.timestamp.desc())
        .limit(50000)
    )
    if filters:
        q = q.where(and_(*filters))
    result = await db.execute(q)
    logs = result.scalars().all()

    is_en = lang.lower() == "en"
    wb = openpyxl.Workbook()
    ws = wb.active
    if is_en:
        ws.title = "History & Journal"
        ws.append(["ID", "Date/Time", "Event Type", "Direction", "Device ID", "Member Name", "Admin/System", "Note"])
    else:
        ws.title = "Tarix va Jurnallar"
        ws.append(["ID", "Sana/Vaqt", "Hodisa Turi", "Yo'nalish", "Qurilma ID", "Mijoz Ismi", "Admin/Tizim", "Qo'shimcha Izoh"])

    # Auto-adjust column widths
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 25
    ws.column_dimensions['D'].width = 15
    ws.column_dimensions['E'].width = 20
    ws.column_dimensions['F'].width = 30
    ws.column_dimensions['G'].width = 30
    ws.column_dimensions['H'].width = 40

    for log in logs:
        deleted_suffix = " (Deleted)" if is_en else " (O'chirilgan)"
        unknown_member = "Unknown / Deleted" if is_en else "Noma'lum / O'chirilgan"
        system_name = "System" if is_en else "Tizim"
        member_name = (log.member.full_name + (deleted_suffix if getattr(log.member, 'is_deleted', False) else "")) if log.member else unknown_member
        admin_name = log.admin_on_duty.full_name if log.admin_on_duty else system_name
        time_str = _to_tashkent_str(log.timestamp)

        direction_value = getattr(log.direction, "value", log.direction)
        note = _localize_log_note_en(log.note) if is_en else (log.note or "")
        ws.append([
            log.id,
            time_str,
            log.event_type,
            direction_value,
            log.device_id,
            member_name,
            admin_name,
            note,
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=access_logs.xlsx"},
    )
