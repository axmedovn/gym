from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload
from typing import Optional
from datetime import datetime, timedelta, timezone

TASHKENT_OFFSET = timedelta(hours=5)

def _to_tashkent_str(ts: datetime) -> str:
    """Convert UTC datetime to Tashkent (UTC+5) string for Excel."""
    if ts is None:
        return ""
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    tashkent_dt = ts + TASHKENT_OFFSET
    return tashkent_dt.strftime("%Y-%m-%d %H:%M:%S")
from app.core.database import get_db
from app.core.security import get_current_user_id
from app.core.time import TASHKENT_TZ, UTC
from app.models.log import AccessLog, EventType
from app.schemas.log import AccessLogResponse, LogNoteUpdate
import io
import openpyxl

router = APIRouter(prefix="/logs", tags=["Logs"])


def _filter_datetime(value: datetime | None) -> datetime | None:
    """Treat naive query datetimes as Tashkent local time, then normalize to UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=TASHKENT_TZ)
    return value.astimezone(UTC)


@router.get("", response_model=list[AccessLogResponse])
async def list_logs(
    event_type: Optional[EventType] = None,
    member_id: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = Query(default=100, le=50000),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    q = select(AccessLog)
    filters = []
    if event_type:
        filters.append(AccessLog.event_type == event_type.value)
    if member_id:
        filters.append(AccessLog.member_id == member_id)
    if date_from:
        filters.append(AccessLog.timestamp >= _filter_datetime(date_from))
    if date_to:
        filters.append(AccessLog.timestamp <= _filter_datetime(date_to))
    if filters:
        q = q.where(and_(*filters))
    q = q.options(selectinload(AccessLog.member), selectinload(AccessLog.admin_on_duty)).order_by(AccessLog.timestamp.desc()).offset(offset).limit(limit)
    result = await db.execute(q)
    logs = result.scalars().all()

    enriched = []
    for log in logs:
        row = AccessLogResponse.model_validate(log)
        if log.member:
            row.member_name = log.member.full_name + (" (O'chirilgan)" if getattr(log.member, 'is_deleted', False) else "")
        if log.admin_on_duty:
            row.admin_name = log.admin_on_duty.full_name
        enriched.append(row)
    return enriched


@router.get("/manual-openings", response_model=list[AccessLogResponse])
async def manual_openings(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
    limit: int = Query(default=100, le=500),
    offset: int = 0,
):
    q = (
        select(AccessLog)
        .options(selectinload(AccessLog.admin_on_duty))
        .where(AccessLog.event_type == EventType.MANUAL_BUTTON.value)
        .order_by(AccessLog.timestamp.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(q)
    logs = result.scalars().all()
    enriched = []
    for log in logs:
        row = AccessLogResponse.model_validate(log)
        if log.admin_on_duty:
            row.admin_name = log.admin_on_duty.full_name
        enriched.append(row)
    return enriched


@router.patch("/{log_id}/note", response_model=AccessLogResponse)
async def update_note(
    log_id: str,
    data: LogNoteUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    log = await db.get(AccessLog, log_id)
    if not log:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Log not found")
    log.note = data.note
    await db.commit()
    return AccessLogResponse.model_validate(log)


@router.get("/export/excel")
async def export_excel(
    event_type: Optional[str] = None,
    member_id: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_user_id),
):
    q = select(AccessLog)
    filters = []
    if event_type:
        filters.append(AccessLog.event_type == event_type)
    if member_id:
        filters.append(AccessLog.member_id == member_id)
    if date_from:
        filters.append(AccessLog.timestamp >= _filter_datetime(date_from))
    if date_to:
        filters.append(AccessLog.timestamp <= _filter_datetime(date_to))
    if filters:
        q = q.where(and_(*filters))
        
    q = q.options(selectinload(AccessLog.member), selectinload(AccessLog.admin_on_duty)).order_by(AccessLog.timestamp.desc()).limit(10000)
    
    result = await db.execute(q)
    logs = result.scalars().all()

    wb = openpyxl.Workbook()
    ws = wb.active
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
        member_name = (log.member.full_name + (" (O'chirilgan)" if getattr(log.member, 'is_deleted', False) else "")) if log.member else "Noma'lum / O'chirilgan"
        admin_name = log.admin_on_duty.full_name if log.admin_on_duty else "Tizim"
        # Convert timestamp to local string if needed, or excel native
        time_str = _to_tashkent_str(log.timestamp)
        
        direction_value = getattr(log.direction, "value", log.direction)
        ws.append([
            log.id,
            time_str,
            log.event_type,
            direction_value,
            log.device_id,
            member_name,
            admin_name,
            log.note or "",
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=access_logs.xlsx"},
    )



