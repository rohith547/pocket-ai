"""
Photo/image handler — analyse with vision model.
"""

from __future__ import annotations

import os
import tempfile

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import ContextTypes

from bot.ai.provider import AIProvider
from bot.features.modes import get_mode
from bot.memory.database import add_message, get_facts, get_settings
from bot.utils.rate_limit import is_rate_limited

_ai = AIProvider()

DEFAULT_PHOTO_PROMPT = (
    "Please describe this image in detail. "
    "Mention what you see, any text, objects, people, colours, and context. "
    "If this is a document or screenshot, extract the key information."
)


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user

    limited, _ = await is_rate_limited(user.id)
    if limited:
        await update.message.reply_text(
            "⚠️ Hourly message limit reached. Clone your own unlimited bot:\n"
            "https://github.com/rohith547/pocket-ai"
        )
        return

    await update.message.chat.send_action(ChatAction.TYPING)

    # ── Download highest-resolution photo ─────────────────────────────────────
    photo = update.message.photo[-1]
    photo_file = await photo.get_file()
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        image_path = tmp.name
    await photo_file.download_to_drive(image_path)

    # ── Determine prompt ───────────────────────────────────────────────────────
    caption = update.message.caption or ""
    prompt = caption.strip() if caption.strip() else DEFAULT_PHOTO_PROMPT

    settings = await get_settings(user.id)
    mode_key = settings.get("mode", "default")
    mode = get_mode(mode_key)

    facts = await get_facts(user.id)
    system = mode["system"]
    if facts:
        system += f"\n\nPersonal context: {'; '.join(facts)}"

    # ── Vision analysis ────────────────────────────────────────────────────────
    try:
        reply = await _ai.vision(image_path, prompt, system=system)
    except Exception as e:
        reply = f"⚠️ Could not analyse the image: {e}"
    finally:
        if os.path.exists(image_path):
            os.unlink(image_path)

    await add_message(user.id, "user", f"[Image] {prompt}", mode_key)
    await add_message(user.id, "assistant", reply, mode_key)
    await update.message.reply_text(reply)
