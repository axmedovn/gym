from pydantic import BaseModel
from typing import Optional
from app.models.log import EventType, Direction
from app.schemas.common import UTCDatetime


class AccessLogResponse(BaseModel):
    id: str
    timestamp: UTCDatetime
    direction: Direction
    device_id: str
    event_type: str  # String to support all event types without migration
    member_id: Optional[str]
    snapshot_url: Optional[str]
    admin_on_duty_id: Optional[str]
    note: Optional[str]
    member_name: Optional[str] = None
    admin_name: Optional[str] = None

    model_config = {"from_attributes": True}


class LogNoteUpdate(BaseModel):
    note: str
