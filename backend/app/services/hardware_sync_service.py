import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import aiofiles
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.websocket import manager as ws_manager
from app.core.time import today_local
from app.models.hardware_queue import HardwareSyncTask
from app.models.member import Member, MemberStatus
from app.models.subscription import Subscription, Freeze, FreezeStatus
from app.services.hikvision_service import hikvision_service

logger = logging.getLogger(__name__)

MAX_RETRIES = 10


class HardwareSyncService:
    def __init__(self) -> None:
        # A gym has one turnstile.  Serializing device calls prevents two
        # tasks for the same member (ADD_USER + ADD_FACE, or SET_USER_TYPE
        # arriving right after member creation) from racing each other.
        self._device_lock: Optional[asyncio.Lock] = None
        # Keep strong references to short-lived background attempts; otherwise
        # the event loop may garbage-collect a task while it is still running.
        self._background_tasks: set[asyncio.Task] = set()

    def _lock(self) -> asyncio.Lock:
        if self._device_lock is None:
            self._device_lock = asyncio.Lock()
        return self._device_lock

    async def enqueue_task(
        self,
        db: AsyncSession,
        action: str,
        device_user_id: str,
        payload: Optional[Dict[str, Any]] = None,
        image_path: Optional[str] = None,
        immediate_attempt: bool = True,
    ) -> HardwareSyncTask:
        """
        Create a sync task in the database.

        Committing is the caller's responsibility.  A short-lived background
        attempt is started only after the caller's transaction becomes visible;
        if the device is offline the task stays PENDING for the retry worker.
        """
        task = HardwareSyncTask(
            action=action,
            device_user_id=device_user_id,
            payload_json=json.dumps(payload) if payload else None,
            image_path=image_path,
            status="PENDING",
            retry_count=0,
            created_at=datetime.now(timezone.utc),
        )
        db.add(task)
        await db.flush()

        if immediate_attempt:
            runner = asyncio.create_task(self._try_execute_task_safe(task.id))
            self._background_tasks.add(runner)
            runner.add_done_callback(self._background_tasks.discard)

        return task

    async def _try_execute_task_safe(self, task_id: str):
        from app.core.database import AsyncSessionLocal

        for _ in range(50):  # up to ~10 seconds
            async with AsyncSessionLocal() as session:
                task = await session.get(HardwareSyncTask, task_id)
                if task:
                    if task.status == "PENDING":
                        await self._execute_task(session, task)
                    return
            await asyncio.sleep(0.2)

    async def _member_for_device(
        self,
        session: AsyncSession,
        device_user_id: str,
    ) -> Optional[Member]:
        result = await session.execute(
            select(Member)
            .where(Member.device_user_id == device_user_id)
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def _refresh_member_sync_status(
        self,
        session: AsyncSession,
        device_user_id: str,
    ) -> None:
        """Derive sync_status from the latest task of every action."""
        member = await self._member_for_device(session, device_user_id)
        if not member:
            return

        # The task that just changed was modified in this session; with
        # autoflush=False the following query would otherwise read stale rows.
        await session.flush()

        result = await session.execute(
            select(HardwareSyncTask.action, HardwareSyncTask.status)
            .where(
                HardwareSyncTask.device_user_id == device_user_id,
                # Ignore tasks from an earlier member that used the same
                # employee number before being deleted.
                HardwareSyncTask.created_at >= member.created_at,
            )
            .order_by(HardwareSyncTask.created_at.asc())
        )
        latest_by_action: dict[str, str] = {}
        for action, status in result.all():
            latest_by_action[action] = status

        statuses = set(latest_by_action.values())
        if "PENDING" in statuses:
            member.sync_status = "PENDING"
        elif "FAILED" in statuses:
            member.sync_status = "FAILED"
        else:
            member.sync_status = "SYNCED"

    async def _desired_access(
        self,
        session: AsyncSession,
        member: Optional[Member],
    ) -> tuple[bool, Optional[str]]:
        """Return (access_enabled, valid_end_time) from the current DB state.

        Sync tasks are retried and may execute long after they were enqueued.
        Recomputing the desired state at execution time prevents an old
        ADD_USER / SET_USER_TYPE task from closing a member whose subscription
        was created in the meantime (or opening one whose subscription has
        already ended).
        """
        if not member or member.is_deleted:
            return False, None
        if member.status in (MemberStatus.BLOCKED, MemberStatus.FROZEN):
            return False, None

        today = today_local()
        freeze_res = await session.execute(
            select(Freeze.id)
            .join(Subscription, Freeze.subscription_id == Subscription.id)
            .where(
                Subscription.member_id == member.id,
                Subscription.is_active == True,
                Subscription.is_deleted == False,
                Subscription.start_date <= today,
                Subscription.end_date >= today,
                Freeze.status == FreezeStatus.ACTIVE,
                Freeze.start_date <= today,
                Freeze.end_date >= today,
            )
            .limit(1)
        )
        if freeze_res.scalar_one_or_none() is not None:
            return False, None

        sub_res = await session.execute(
            select(Subscription)
            .where(
                Subscription.member_id == member.id,
                Subscription.is_active == True,
                Subscription.is_deleted == False,
                Subscription.start_date <= today,
                Subscription.end_date >= today,
                or_(
                    Subscription.remaining_visits.is_(None),
                    Subscription.remaining_visits > 0,
                ),
            )
            .order_by(Subscription.end_date.desc())
            .limit(1)
            .execution_options(populate_existing=True)
        )
        sub = sub_res.scalar_one_or_none()
        if sub is None:
            return False, None
        return True, f"{sub.end_date}T23:59:59"

    async def _ensure_user_exists(
        self,
        session: AsyncSession,
        device_user_id: str,
        end_time: Optional[str] = None,
    ) -> bool:
        """Create the terminal user with the member's current access state."""
        member = await self._member_for_device(session, device_user_id)
        if not member or member.is_deleted:
            return False
        enabled, access_end = await self._desired_access(session, member)
        begin = f"{today_local().isoformat()}T00:00:00"
        end = access_end or end_time or f"{today_local().isoformat()}T23:59:59"
        result = await hikvision_service.add_user(
            employee_no=device_user_id,
            full_name=member.full_name if member else "Member",
            begin_time=begin,
            end_time=end,
            enabled=enabled,
        )
        return "error" not in result

    async def _execute_task(self, session: AsyncSession, task: HardwareSyncTask) -> bool:
        """Execute a single sync task against the Hikvision device."""
        async with self._lock():
            # Another coroutine (immediate attempt or worker) may have handled
            # this row while we were waiting for the lock.
            await session.refresh(task)
            if task.status != "PENDING":
                return task.status == "SYNCED"

            action = task.action
            dev_uid = task.device_user_id
            payload = json.loads(task.payload_json) if task.payload_json else {}
            member = await self._member_for_device(session, dev_uid)

            # A member can be deleted while an ADD_USER/ADD_FACE/SET_USER_TYPE
            # task is still queued.  Running it afterwards would recreate an
            # orphan terminal user or re-upload a deleted member's face.  The
            # DELETE_USER task (if any) remains valid and is still executed.
            if action in {"ADD_USER", "ADD_FACE", "SET_USER_TYPE"} and (
                not member or member.is_deleted
            ):
                task.status = "SYNCED"
                task.synced_at = datetime.now(timezone.utc)
                task.last_error = None
                await self._refresh_member_sync_status(session, dev_uid)
                await session.commit()
                logger.info(
                    "Skipping %s for missing/deleted member %s", action, dev_uid
                )
                return True

            success = False
            err_msg: Optional[str] = None

            try:
                if action == "ADD_USER":
                    enabled, access_end = await self._desired_access(session, member)
                    res = await hikvision_service.add_user(
                        employee_no=dev_uid,
                        full_name=payload.get("full_name")
                        or (member.full_name if member else "Member"),
                        begin_time=payload.get("begin_time", ""),
                        end_time=access_end or payload.get("end_time", ""),
                        enabled=enabled,
                    )
                    if "error" in res:
                        err_msg = res["error"]
                    else:
                        success = True

                elif action == "ADD_FACE":
                    image_data = None
                    if task.image_path:
                        try:
                            async with aiofiles.open(task.image_path, "rb") as handle:
                                image_data = await handle.read()
                        except Exception as exc:
                            err_msg = f"Failed to read image file {task.image_path}: {exc}"

                    if image_data:
                        res = await hikvision_service.add_face(
                            employee_no=dev_uid,
                            image_data=image_data,
                        )
                        if "error" in res and self._is_user_missing(res):
                            # ADD_FACE can be processed before ADD_USER when a
                            # device comes back online.  Provision the user and
                            # retry once.
                            if await self._ensure_user_exists(session, dev_uid):
                                res = await hikvision_service.add_face(
                                    employee_no=dev_uid,
                                    image_data=image_data,
                                )
                        if "error" in res:
                            err_msg = res["error"]
                        else:
                            success = True
                    elif not err_msg:
                        err_msg = "No image data available for face sync"

                elif action == "SET_USER_TYPE":
                    # The task payload records the state at enqueue time; the
                    # DB may have changed since then (retry after an outage).
                    enabled, access_end = await self._desired_access(session, member)
                    wanted_type = "normal" if enabled else "close"
                    res = await hikvision_service.set_user_type(
                        employee_no=dev_uid,
                        user_type=wanted_type,
                        end_time=access_end,
                        full_name=member.full_name if member else None,
                    )
                    if "error" in res and self._is_user_missing(res):
                        # Terminal was reset or ADD_USER was lost; recreate the
                        # user with the currently desired state and retry once.
                        if await self._ensure_user_exists(session, dev_uid, access_end):
                            res = {"statusCode": 1, "statusString": "OK", "subStatusCode": "ok"}
                    if "error" in res:
                        err_msg = res["error"]
                    else:
                        success = True

                elif action == "DELETE_USER":
                    res = await hikvision_service.delete_user(employee_no=dev_uid)
                    if "error" in res:
                        err_msg = res["error"]
                    else:
                        success = True

                else:
                    err_msg = f"Unknown action: {action}"

            except Exception as exc:
                err_msg = str(exc)

            if success:
                task.status = "SYNCED"
                task.synced_at = datetime.now(timezone.utc)
                task.last_error = None
                await self._refresh_member_sync_status(session, dev_uid)
                await session.commit()
                logger.info("Sync task %s (%s) completed for %s", task.id, action, dev_uid)

                await ws_manager.broadcast({
                    "type": "hardware_sync_event",
                    "device_user_id": dev_uid,
                    "action": action,
                    "status": "SYNCED",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                return True

            task.retry_count += 1
            task.last_error = (err_msg or "Unknown device error")[:2000]
            if task.retry_count >= MAX_RETRIES:
                task.status = "FAILED"
            await self._refresh_member_sync_status(session, dev_uid)
            await session.commit()
            logger.warning(
                "Sync task %s failed (%s for %s, retry=%s): %s",
                task.id,
                action,
                dev_uid,
                task.retry_count,
                err_msg,
            )
            return False

    @staticmethod
    def _is_user_missing(result: dict) -> bool:
        haystack = " ".join(
            str(result.get(key, ""))
            for key in ("error", "sub_status")
        ).lower().replace(" ", "")
        return any(
            marker in haystack
            for marker in ("nosuchuser", "usernotexist", "userdoesnotexist", "notexist")
        )

    async def flush_pending_tasks(self) -> int:
        """Background worker loop to flush all pending tasks."""
        from app.core.database import AsyncSessionLocal

        synced_count = 0
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(HardwareSyncTask)
                .where(HardwareSyncTask.status == "PENDING")
                .order_by(HardwareSyncTask.created_at.asc())
                .limit(20)
            )
            pending = result.scalars().all()
            for task in pending:
                if await self._execute_task(session, task):
                    synced_count += 1
                await asyncio.sleep(0.5)  # Throttle device calls
        return synced_count

    async def retry_failed_tasks(self, reset_retry_count: bool = False) -> int:
        """Move FAILED tasks back to PENDING.

        The hourly scheduler retries them without resetting retry_count (one
        attempt per hour after the fast retry budget is exhausted).  The admin
        endpoint resets the counter to start a fresh retry burst.
        """
        from app.core.database import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(HardwareSyncTask).where(HardwareSyncTask.status == "FAILED")
            )
            failed = result.scalars().all()
            for task in failed:
                task.status = "PENDING"
                if reset_retry_count:
                    task.retry_count = 0
            if failed:
                await session.commit()
            return len(failed)

    async def reconcile_sync_statuses(self) -> int:
        """Repair stale member.sync_status values (legacy data or old races)."""
        from app.core.database import AsyncSessionLocal

        fixed = 0
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Member).where(
                    Member.device_user_id.isnot(None),
                    Member.is_deleted == False,
                )
            )
            for member in result.scalars().all():
                previous = member.sync_status
                await self._refresh_member_sync_status(session, member.device_user_id)
                if member.sync_status != previous:
                    fixed += 1
            if fixed:
                await session.commit()
                logger.info("Reconciled sync_status for %s member(s).", fixed)
        return fixed


hardware_sync_service = HardwareSyncService()
