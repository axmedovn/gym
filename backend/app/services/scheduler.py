import asyncio
import logging
import os
import shutil
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.time import inclusive_days, today_local
from app.models.subscription import Subscription, Freeze, FreezeStatus
from app.models.member import Member, MemberStatus
from app.models.log import AccessLog, Direction
from app.services.hardware_sync_service import hardware_sync_service
from app.services.subscription_service import refresh_member_access, extend_subscription_end
from app.services.visit_simulator import simulate_today_visits
from app.api.v1.websocket import manager as ws_manager

logger = logging.getLogger(__name__)


async def auto_activate_freezes():
    """Freeze members whose scheduled freeze starts today."""
    today = today_local()
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Freeze).where(
                Freeze.status == FreezeStatus.ACTIVE,
                Freeze.start_date <= today,
                Freeze.end_date >= today,
            )
        )
        member_ids: set[str] = set()
        for frz in res.scalars().all():
            sub = await db.get(Subscription, frz.subscription_id)
            # A freeze belonging to an already expired/replaced subscription
            # must not put the member into FROZEN state.
            if sub and not sub.is_deleted and sub.is_active:
                member_ids.add(sub.member_id)

        changed = 0
        for member_id in member_ids:
            member = await db.get(Member, member_id)
            if not member or member.is_deleted or member.status == MemberStatus.BLOCKED:
                continue
            if member.status != MemberStatus.FROZEN:
                member.status = MemberStatus.FROZEN
                member.updated_at = datetime.now(timezone.utc)
                if member.device_user_id:
                    await hardware_sync_service.enqueue_task(
                        db=db,
                        action="SET_USER_TYPE",
                        device_user_id=member.device_user_id,
                        payload={"user_type": "close"},
                    )
                changed += 1
        if changed:
            await db.commit()
            logger.info(f"[SCHEDULER] Activated {changed} scheduled freeze(s).")


async def auto_unfreeze_expired():
    """Complete freezes whose end date has passed and restore access."""
    today = today_local()
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Freeze).where(
                Freeze.status == FreezeStatus.ACTIVE,
                Freeze.end_date < today,
            )
        )
        expired_freezes = res.scalars().all()
        member_ids: set[str] = set()
        for frz in expired_freezes:
            # Freeze dates are inclusive: a one-day freeze starts and ends on
            # the same date and extends the subscription by exactly one day.
            frz.days_count = inclusive_days(frz.start_date, frz.end_date)
            frz.status = FreezeStatus.COMPLETED

            sub = await db.get(Subscription, frz.subscription_id)
            if sub and not sub.is_deleted:
                await extend_subscription_end(db, sub, frz.days_count)
                member_ids.add(sub.member_id)

        await db.flush()
        for member_id in member_ids:
            await refresh_member_access(db, member_id)

        if expired_freezes:
            await db.commit()
            logger.info(f"[SCHEDULER] Auto-unfrozen {len(expired_freezes)} member(s).")


async def auto_activate_subscriptions():
    """Activate queued subscriptions that start today for expired members."""
    today = today_local()
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Subscription.member_id)
            .where(
                Subscription.is_active == True,
                Subscription.is_deleted == False,
                Subscription.start_date <= today,
                Subscription.end_date >= today,
            )
            .distinct()
        )
        member_ids = set(res.scalars().all())

        activated = 0
        for member_id in member_ids:
            member = await db.get(Member, member_id)
            if not member or member.is_deleted:
                continue
            if member.status != MemberStatus.EXPIRED:
                continue
            refreshed = await refresh_member_access(db, member_id)
            if refreshed and refreshed.status == MemberStatus.ACTIVE:
                activated += 1
        if activated:
            await db.commit()
            logger.info(f"[SCHEDULER] Activated {activated} queued subscription(s).")


async def auto_expire_subscriptions():
    """Expire subscriptions whose end_date has passed or visits are exhausted."""
    today = today_local()
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Subscription).where(
                Subscription.is_active == True,
                Subscription.is_deleted == False,
                (Subscription.end_date < today) | (Subscription.remaining_visits <= 0),
            )
        )
        expired_subs = res.scalars().all()
        member_ids: set[str] = set()
        for sub in expired_subs:
            sub.is_active = False
            member_ids.add(sub.member_id)

        await db.flush()
        for member_id in member_ids:
            await refresh_member_access(db, member_id)

        if expired_subs:
            await db.commit()
            logger.info(f"[SCHEDULER] Auto-expired {len(expired_subs)} subscription(s).")


async def auto_checkout_stale_occupancy():
    """Check out members left inside gym for > 8 hours (stale turnstile exit)."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=8)
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Member).where(
                Member.is_inside == True,
                Member.is_deleted == False,
                # Also clean up inconsistent rows with no entry timestamp.
                (Member.last_entry_at < cutoff) | (Member.last_entry_at.is_(None)),
            )
        )
        stale_members = res.scalars().all()
        count = 0
        now_utc = datetime.now(timezone.utc)
        for m in stale_members:
            m.is_inside = False
            m.last_entry_at = None
            log = AccessLog(
                timestamp=now_utc,
                direction=Direction.OUT,
                event_type="AUTO_CHECKOUT",
                member_id=m.id,
                note="Avtomatik zaldan chiqarish (Zal yopilishi / 8 soatdan oshgan)",
            )
            db.add(log)
            count += 1
        if count:
            await db.commit()
            count_res = await db.execute(
                select(func.count(Member.id)).where(
                    Member.is_inside == True,
                    Member.is_deleted == False,
                )
            )
            current_count = count_res.scalar() or 0
            await ws_manager.broadcast({
                "type": "occupancy_update",
                "current_count": current_count,
                "action": "AUTO_CHECKOUT",
                "timestamp": now_utc.isoformat(),
            })
            logger.info(f"[SCHEDULER] Auto-checked out {count} stale member(s).")


def cleanup_old_snapshots(retention_days: int = 30):
    """Deletes snapshot folders older than retention_days."""
    snap_dir = settings.SNAPSHOT_DIR
    if not os.path.exists(snap_dir):
        return

    cutoff_date = (today_local() - timedelta(days=retention_days)).strftime("%Y-%m-%d")
    deleted_count = 0
    try:
        for entry in os.listdir(snap_dir):
            entry_path = os.path.join(snap_dir, entry)
            # Folder name format is YYYY-MM-DD
            if os.path.isdir(entry_path) and len(entry) == 10 and entry < cutoff_date:
                shutil.rmtree(entry_path, ignore_errors=True)
                deleted_count += 1
        if deleted_count > 0:
            logger.info(f"[SCHEDULER] Cleaned up {deleted_count} snapshot folder(s) older than {retention_days} days.")
    except Exception as e:
        logger.warning(f"[SCHEDULER] Snapshot cleanup error: {e}")


async def run_daily_maintenance():
    await auto_unfreeze_expired()
    await auto_activate_freezes()
    await auto_activate_subscriptions()
    await auto_expire_subscriptions()
    await hardware_sync_service.reconcile_sync_statuses()
    cleanup_old_snapshots(retention_days=30)


async def run_periodic_scheduler(initial_maintenance_done: bool = False):
    """Main background loop."""
    logger.info("[SCHEDULER] Background scheduler started.")
    last_daily_run = today_local().isoformat() if initial_maintenance_done else None
    last_stale_check: datetime | None = None
    last_failed_retry: datetime | None = None

    while True:
        try:
            now = datetime.now(timezone.utc)

            # 1. Flush pending hardware sync tasks every 20 seconds
            await hardware_sync_service.flush_pending_tasks()

            # 2. Stale occupancy check must not wait for midnight: a member who
            # entered more than 8 hours ago would otherwise stay "inside" all
            # day and their next scan would be misread as an exit.
            if last_stale_check is None or (now - last_stale_check).total_seconds() >= 300:
                await auto_checkout_stale_occupancy()
                last_stale_check = now

            # 3. Retry permanently failed device tasks hourly (one attempt per
            # hour after the fast retry budget is exhausted).
            if last_failed_retry is None or (now - last_failed_retry).total_seconds() >= 3600:
                retried = await hardware_sync_service.retry_failed_tasks(reset_retry_count=False)
                if retried:
                    logger.info(f"[SCHEDULER] Re-queued {retried} failed hardware task(s).")
                last_failed_retry = now

            # 4. Daily maintenance check (run once on startup and on day change)
            today_str = today_local().isoformat()
            if last_daily_run != today_str:
                await run_daily_maintenance()
                last_daily_run = today_str

            # 5. Keep simulated attendance alive in mock mode: insert any
            # planned visits whose session time has already passed.
            if settings.SIMULATE_VISITS:
                try:
                    await simulate_today_visits()
                except Exception as sim_exc:
                    logger.error(f"[SCHEDULER] Visit simulation error: {sim_exc}", exc_info=True)

        except asyncio.CancelledError:
            logger.info("[SCHEDULER] Task cancelled.")
            break
        except Exception as e:
            logger.error(f"[SCHEDULER] Error in scheduler loop: {e}", exc_info=True)

        await asyncio.sleep(20)
