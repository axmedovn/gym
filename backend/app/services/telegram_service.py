import logging
from datetime import datetime
from typing import Optional
from app.core.config import settings

logger = logging.getLogger(__name__)


class TelegramService:
    def __init__(self):
        self.token = settings.TELEGRAM_BOT_TOKEN
        self.chat_id = settings.TELEGRAM_ALERT_CHAT_ID
        self._bot = None

    def _get_bot(self):
        if not self.token:
            return None
        if self._bot is None:
            try:
                from aiogram import Bot
                self._bot = Bot(token=self.token)
            except Exception as e:
                logger.warning(f"Telegram bot init failed: {e}")
                return None
        return self._bot

    async def send_manual_open_alert(
        self,
        snapshot_path: Optional[str],
        admin_name: str,
        timestamp: datetime,
        device_id: str = "device-1",
    ) -> bool:
        bot = self._get_bot()
        if not bot or not self.chat_id:
            logger.info(f"[TELEGRAM SKIP] No bot configured. Manual open by {admin_name} at {timestamp}")
            return False

        text = (
            f"🚨 *MANUAL TURNSTILE TRIGGER DETECTED*\n"
            f"👮 Admin: {admin_name}\n"
            f"🕐 Time: {timestamp.strftime('%Y-%m-%d %H:%M:%S')} UTC\n"
            f"📍 Device: {device_id}\n"
            f"⚠️ Reason required in audit log."
        )
        try:
            if snapshot_path:
                import aiofiles
                async with aiofiles.open(snapshot_path, "rb") as f:
                    img_bytes = await f.read()
                from aiogram.types import BufferedInputFile
                await bot.send_photo(
                    chat_id=self.chat_id,
                    photo=BufferedInputFile(img_bytes, filename="snapshot.jpg"),
                    caption=text,
                    parse_mode="Markdown",
                )
            else:
                await bot.send_message(chat_id=self.chat_id, text=text, parse_mode="Markdown")
            return True
        except Exception as e:
            logger.error(f"Telegram send error: {e}")
            return False


telegram_service = TelegramService()
