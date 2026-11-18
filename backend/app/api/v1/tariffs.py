from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.core.security import get_current_user_id
from app.models.tariff import Tariff, TariffType
from app.schemas.tariff import TariffCreate, TariffUpdate, TariffResponse
from datetime import datetime, timezone
import uuid

router = APIRouter(prefix="/tariffs", tags=["Tariffs"])


@router.get("", response_model=list[TariffResponse])
async def list_tariffs(db: AsyncSession = Depends(get_db), _: str = Depends(get_current_user_id)):
    result = await db.execute(select(Tariff).order_by(Tariff.created_at.desc()))
    return [TariffResponse.model_validate(t) for t in result.scalars().all()]


@router.post("", response_model=TariffResponse, status_code=201)
async def create_tariff(
    data: TariffCreate, 
    db: AsyncSession = Depends(get_db), 
    admin_id: str = Depends(get_current_user_id)
):
    tariff = Tariff(id=str(uuid.uuid4()), **data.model_dump())
    db.add(tariff)
    
    from app.models.log import AccessLog, Direction
    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type="TARIFF_CREATED",
        admin_on_duty_id=admin_id,
        note=f"Yangi tarif qo'shildi: {tariff.name}",
    )
    db.add(log)
    await db.commit()
    return TariffResponse.model_validate(tariff)


@router.patch("/{tariff_id}", response_model=TariffResponse)
async def update_tariff(
    tariff_id: str,
    data: TariffUpdate,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(get_current_user_id),
):
    tariff = await db.get(Tariff, tariff_id)
    if not tariff:
        raise HTTPException(status_code=404, detail="Tariff not found")

    updates = data.model_dump(exclude_unset=True)
    if tariff.type == TariffType.UNLIMITED_DAYS and "visit_limit" in updates:
        # An unlimited-days tariff has no visit limit; normalize like create so
        # a stray value can never make visits deduct from an unlimited plan.
        updates["visit_limit"] = None
    new_visit_limit = updates.get("visit_limit", tariff.visit_limit)
    if tariff.type == TariffType.LIMITED_VISITS and (
        new_visit_limit is None or new_visit_limit <= 0
    ):
        raise HTTPException(
            status_code=400,
            detail="Tashriflar soni cheklangan tarif uchun visit_limit majburiy",
        )

    changed = []
    for field, val in updates.items():
        if getattr(tariff, field) != val:
            changed.append(field)
            setattr(tariff, field, val)
            
    if changed:
        from app.models.log import AccessLog, Direction
        log = AccessLog(
            id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc),
            direction=Direction.UNKNOWN,
            event_type="TARIFF_UPDATED",
            admin_on_duty_id=admin_id,
            note=f"Tarif tahrirlandi ({tariff.name}): {', '.join(changed)}",
        )
        db.add(log)
        
    await db.commit()
    return TariffResponse.model_validate(tariff)


@router.delete("/{tariff_id}", status_code=204)
async def delete_tariff(
    tariff_id: str, 
    db: AsyncSession = Depends(get_db), 
    admin_id: str = Depends(get_current_user_id)
):
    tariff = await db.get(Tariff, tariff_id)
    if not tariff:
        raise HTTPException(status_code=404, detail="Tariff not found")
    tariff.is_active = False
    
    from app.models.log import AccessLog, Direction
    log = AccessLog(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        direction=Direction.UNKNOWN,
        event_type="TARIFF_DELETED",
        admin_on_duty_id=admin_id,
        note=f"Tarif o'chirildi (arxivlandi): {tariff.name}",
    )
    db.add(log)
    
    await db.commit()

