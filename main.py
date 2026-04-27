"""
Pocket AI — Main entry point.
Wires all handlers, starts the reminder scheduler, then begins polling.
"""

from __future__ import annotations

import asyncio
import logging
import os

from apscheduler.schedulers.asyncio import AsyncIOScheduler  # type: ignore[import-untyped]
from dotenv import load_dotenv
from telegram import Bot
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

from bot.handlers.commands import (
    cmd_clear,
    cmd_export,
    cmd_forget,
    cmd_help,
    cmd_memories,
    cmd_memory,
    cmd_mode,
    cmd_modes,
    cmd_remind,
    cmd_reminders,
    cmd_start,
    cmd_voiceoff,
    cmd_voiceon,
)
from bot.handlers.message import handle_message
from bot.handlers.photo import handle_photo
from bot.handlers.voice import handle_voice
from bot.memory.database import get_due_reminders, init_db, mark_reminder_sent

load_dotenv()

logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger(__name__)


# ── Reminder scheduler ────────────────────────────────────────────────────────

async def _fire_due_reminders(bot: Bot) -> None:
    """Check for due reminders and send them."""
    try:
        due = await get_due_reminders()
        for reminder in due:
            try:
                await bot.send_message(
                    chat_id=reminder["chat_id"],
                    text=f"⏰ *Reminder:* _{reminder['message']}_",
                    parse_mode="Markdown",
                )
                await mark_reminder_sent(reminder["id"])
            except Exception as exc:
                log.warning("Could not send reminder %s: %s", reminder["id"], exc)
    except Exception as exc:
        log.error("Reminder check failed: %s", exc)


# ── Application setup ─────────────────────────────────────────────────────────

def build_app() -> Application:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set. Check your .env file.")

    app = Application.builder().token(token).build()

    # Commands
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("mode", cmd_mode))
    app.add_handler(CommandHandler("modes", cmd_modes))
    app.add_handler(CommandHandler("memory", cmd_memory))
    app.add_handler(CommandHandler("memories", cmd_memories))
    app.add_handler(CommandHandler("forget", cmd_forget))
    app.add_handler(CommandHandler("clear", cmd_clear))
    app.add_handler(CommandHandler("remind", cmd_remind))
    app.add_handler(CommandHandler("reminders", cmd_reminders))
    app.add_handler(CommandHandler("voiceon", cmd_voiceon))
    app.add_handler(CommandHandler("voiceoff", cmd_voiceoff))
    app.add_handler(CommandHandler("export", cmd_export))

    # Media handlers
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, handle_voice))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    # Text (must come last to avoid catching commands)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    return app


async def main() -> None:
    log.info("Initialising database…")
    await init_db()

    app = build_app()

    # Start reminder scheduler (checks every 30 seconds)
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _fire_due_reminders,
        trigger="interval",
        seconds=30,
        args=[app.bot],
        id="reminders",
        replace_existing=True,
    )
    scheduler.start()
    log.info("Reminder scheduler started.")

    provider = os.getenv("AI_PROVIDER", "groq").upper()
    log.info("Pocket AI starting — provider: %s", provider)

    await app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
