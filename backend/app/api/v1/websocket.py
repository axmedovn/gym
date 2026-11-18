import json
import asyncio
from typing import Set, Optional

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from app.core.database import AsyncSessionLocal
from app.core.security import decode_token
from app.models.admin import Admin

router = APIRouter(prefix="/ws", tags=["WebSocket"])


class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active_connections.add(ws)

    def disconnect(self, ws: WebSocket):
        self.active_connections.discard(ws)

    async def broadcast(self, message: dict):
        dead = set()
        for ws in list(self.active_connections):
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.add(ws)
        self.active_connections -= dead


manager = ConnectionManager()


async def _authenticate(token: Optional[str]) -> bool:
    if not token:
        return False
    try:
        payload = decode_token(token)
    except HTTPException:
        return False

    admin_id = payload.get("sub")
    if not admin_id:
        return False

    async with AsyncSessionLocal() as db:
        admin = await db.get(Admin, admin_id)
        return bool(admin and admin.is_active)


@router.websocket("/live-monitor")
async def live_monitor(ws: WebSocket, token: Optional[str] = Query(default=None)):
    """Live monitor socket.

    Browser WebSocket clients cannot send an Authorization header, so the JWT
    is passed as `?token=...`.  Invalid/expired tokens are rejected with close
    code 1008; the frontend uses that code to stop reconnecting and re-login.
    """
    header = ws.headers.get("authorization", "")
    if not token and header.lower().startswith("bearer "):
        token = header[7:].strip()

    if not await _authenticate(token):
        # Accept first so the browser receives an explicit application message
        # and a meaningful close code instead of an opaque handshake failure.
        await ws.accept()
        await ws.send_text(json.dumps({"type": "auth_error", "message": "Invalid or expired token"}))
        await ws.close(code=1008)
        return

    await manager.connect(ws)
    try:
        while True:
            # Keep alive ping
            await asyncio.sleep(25)
            try:
                await ws.send_text(json.dumps({"type": "ping"}))
            except Exception:
                break
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(ws)
