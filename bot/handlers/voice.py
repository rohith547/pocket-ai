"""
Voice message handler — transcribe then respond.
"""

from __future__ import annotations

import os
import tempfile

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from bot.ai.provider import AIProvider
from bot.features.modes import get_mode
from bot.features.voice_reply import text_to_voice
from bot.memory.database import add_message, get_facts, get_history, get_settings
from bot.utils.rate_limit import is_rate_limited

_ai = AIProvider()


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user

    limited, _ = await is_rate_limited(user.id)
    if limited:
        await update.message.reply_text(
            "⚠️ Hourly message limit reached. Clone your own unlimited bot:\n"
            "https://github.com/rohith547/pocket-ai"
        )
        return

    await update.message.chat.send_action(ChatAction.TYPING)

    # ── Download voice note ────────────────────────────────────────────────────
    voice_file = await update.message.voice.get_file()
    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
        audio_path = tmp.name
    await voice_file.download_to_drive(audio_path)

    # ── Transcribe ─────────────────────────────────────────────────────────────
    try:
        transcript = await _ai.transcribe(audio_path)
    except Exception as e:
        await update.message.reply_text(f"⚠️ Could not transcribe audio: {e}")
        os.unlink(audio_path)
        return
    finally:
        if os.path.exists(audio_path):
            os.unlink(audio_path)

    if not transcript.strip():
        await update.message.reply_text("⚠️ Could not detect speech in the audio. Please try again.")
        return

    await update.message.reply_text(f"🎙️ *You said:* _{transcript}_", parse_mode=ParseMode.MARKDOWN)

    # ── Get AI response ────────────────────────────────────────────────────────
    settings = await get_settings(user.id)
    mode_key = settings.get("mode", "default")
    mode = get_mode(mode_key)
    voice_reply = settings.get("voice_reply", False) and os.getenv("VOICE_REPLY_ENABLED", "true") == "true"

    facts = await get_facts(user.id)
    system = mode["system"]
    if facts:
        system += f"\n\nPersonal context: {'; '.join(facts)}"

    history = await get_history(user.id)
    history.append({"role": "user", "content": transcript})
    await add_message(user.id, "user", transcript, mode_key)

    await update.message.chat.send_action(ChatAction.TYPING)
    try:
        reply = await _ai.chat(history, system=system)
    except Exception as e:
        reply = f"⚠️ Error getting response: {e}"

    await add_message(user.id, "assistant", reply, mode_key)
    await update.message.reply_text(reply)

    if voice_reply:
        audio_out = await text_to_voice(reply, lang=settings.get("language") or "en")
        if audio_out:
            with open(audio_out, "rb") as f:
                await update.message.reply_voice(voice=f)
            os.unlink(audio_out)
