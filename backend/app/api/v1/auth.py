from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import timedelta
from app.core.database import get_db
from app.core.config import settings
from app.core.security import (
    verify_password,
    create_access_token,
    get_current_user_id,
    hash_password,
    login_throttle,
)
from app.models.admin import Admin, AdminRole
from app.models.setting import AppSetting
from app.schemas.admin import LoginRequest, TokenResponse, AdminResponse, AdminCreate
import uuid

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    throttle_key = f"{client_ip}:{data.username.strip().lower()}"

    retry_after = login_throttle.retry_after(throttle_key)
    if retry_after:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Juda ko'p urinish. {retry_after} soniyadan keyin qayta urinib ko'ring.",
            headers={"Retry-After": str(retry_after)},
        )

    username = data.username.strip()
    result = await db.execute(select(Admin).where(Admin.username == username, Admin.is_active == True))
    admin = result.scalar_one_or_none()
    if not admin or not verify_password(data.password, admin.password_hash):
        login_throttle.record_failure(throttle_key)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    login_throttle.reset(throttle_key)
    expires = (
        timedelta(minutes=settings.REMEMBER_ME_EXPIRE_MINUTES)
        if data.remember_me
        else None
    )
    token = create_access_token({"sub": admin.id, "role": admin.role.value}, expires_delta=expires)
    return TokenResponse(access_token=token, admin=AdminResponse.model_validate(admin))


@router.post("/register", response_model=AdminResponse)
async def register(
    data: AdminCreate,
    admin_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """Create admin — OWNER only."""
    caller = await db.get(Admin, admin_id)
    if not caller or caller.role != AdminRole.OWNER:
        raise HTTPException(status_code=403, detail="Only OWNER can create admins")
    username = data.username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Username cannot be empty")
    result = await db.execute(select(Admin).where(Admin.username == username))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Username already exists")
    admin = Admin(
        id=str(uuid.uuid4()),
        username=username,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role=data.role,
    )
    db.add(admin)
    await db.commit()
    return AdminResponse.model_validate(admin)


@router.get("/me", response_model=AdminResponse)
async def me(user_id: str = Depends(get_current_user_id), db: AsyncSession = Depends(get_db)):
    admin = await db.get(Admin, user_id)
    if not admin or not admin.is_active:
        raise HTTPException(status_code=401, detail="Admin account is inactive")
    return AdminResponse.model_validate(admin)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

@router.post("/change-password")
async def change_password(
    data: ChangePasswordRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    admin = await db.get(Admin, user_id)
    if not admin:
        raise HTTPException(status_code=404, detail="Admin not found")
    if not verify_password(data.current_password, admin.password_hash):
        raise HTTPException(status_code=400, detail="Joriy parol noto'g'ri")
    if len(data.new_password) < 8:
        raise HTTPException(status_code=400, detail="Yangi parol kamida 8 ta belgidan iborat bo'lishi kerak")
    if len(data.new_password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="Yangi parol 72 baytdan oshmasligi kerak")
    if data.new_password == data.current_password:
        raise HTTPException(status_code=400, detail="Yangi parol joriy paroldan farq qilishi kerak")
    admin.password_hash = hash_password(data.new_password)
    await db.commit()
    return {"ok": True, "message": "Parol muvaffaqiyatli o'zgartirildi"}


# ── Profit PIN ──────────────────────────────────────────────

class PinRequest(BaseModel):
    pin: str


async def _get_profit_pin_hash(db: AsyncSession) -> str:
    row = await db.get(AppSetting, "profit_pin_hash")
    return row.value if row else ""

@router.post("/verify-profit-pin")
async def verify_profit_pin(
    data: PinRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """Verify the profit section PIN. Returns ok:true on success."""
    pin_hash = await _get_profit_pin_hash(db)
    if not pin_hash or not verify_password(data.pin, pin_hash):
        raise HTTPException(status_code=403, detail="Noto'g'ri PIN")
    return {"ok": True}


@router.post("/set-profit-pin")
async def set_profit_pin(
    data: PinRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """Change the profit section PIN. OWNER only."""
    caller = await db.get(Admin, user_id)
    if not caller or caller.role != AdminRole.OWNER:
        raise HTTPException(status_code=403, detail="Faqat Owner PIN o'zgartira oladi")
    if len(data.pin) < 1:
        raise HTTPException(status_code=400, detail="PIN bo'sh bo'lishi mumkin emas")
    existing = await db.get(AppSetting, "profit_pin_hash")
    new_hash = hash_password(data.pin)
    if existing:
        existing.value = new_hash
    else:
        db.add(AppSetting(key="profit_pin_hash", value=new_hash))
    await db.commit()
    return {"ok": True, "message": "PIN muvaffaqiyatli o'zgartirildi"}

