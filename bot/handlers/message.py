"""
Text message handler — core chat loop.
"""

from __future__ import annotations

import os

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from bot.ai.provider import AIProvider
from bot.features.modes import get_mode
from bot.features.url_summary import extract_url, fetch_and_extract
from bot.features.voice_reply import text_to_voice
from bot.memory.database import add_message, get_facts, get_history, get_settings
from bot.utils.rate_limit import is_rate_limited

_ai = AIProvider()


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    text = update.message.text or ""

    # ── Rate limiting ──────────────────────────────────────────────────────────
    limited, remaining = await is_rate_limited(user.id)
    if limited:
        await update.message.reply_text(
            "⚠️ You've reached the hourly message limit on our shared bot.\n"
            "Come back in an hour, or clone your own unlimited instance:\n"
            "https://github.com/rohith547/pocket-ai",
        )
        return

    # ── Settings & mode ────────────────────────────────────────────────────────
    settings = await get_settings(user.id)
    mode_key = settings.get("mode", "default")
    mode = get_mode(mode_key)
    voice_reply = settings.get("voice_reply", False) and os.getenv("VOICE_REPLY_ENABLED", "true") == "true"

    # ── Build system prompt ────────────────────────────────────────────────────
    facts = await get_facts(user.id)
    system = mode["system"]
    if facts:
        facts_str = "; ".join(facts)
        system += f"\n\nPersonal context about this user: {facts_str}"

    # ── URL detection & summarisation ──────────────────────────────────────────
    url = extract_url(text)
    if url:
        await update.message.chat.send_action(ChatAction.TYPING)
        page_text = await fetch_and_extract(url)
        if page_text:
            summarise_prompt = f"Please summarise the following webpage content concisely:\n\n{page_text}"
            history = await get_history(user.id)
            history.append({"role": "user", "content": summarise_prompt})
            await add_message(user.id, "user", text, mode_key)
            try:
                reply = await _ai.chat(history, system=system)
            except Exception as e:
                reply = f"Sorry, I had trouble summarising that page. ({e})"
            await add_message(user.id, "assistant", reply, mode_key)
            await _send_reply(update, reply, voice_reply, settings.get("language"))
            return
        # Fall through if page fetch failed — treat as regular message

    # ── Regular chat ───────────────────────────────────────────────────────────
    await update.message.chat.send_action(ChatAction.TYPING)
    history = await get_history(user.id)
    history.append({"role": "user", "content": text})

    await add_message(user.id, "user", text, mode_key)

    try:
        reply = await _ai.chat(history, system=system)
    except Exception as e:
        reply = f"⚠️ Something went wrong: {e}"

    await add_message(user.id, "assistant", reply, mode_key)
    await _send_reply(update, reply, voice_reply, settings.get("language"))

    # Notify about remaining quota (only when low)
    if 0 < remaining <= 3:
        await update.message.reply_text(
            f"ℹ️ You have *{remaining}* free message{'s' if remaining != 1 else ''} left this hour.",
            parse_mode=ParseMode.MARKDOWN,
        )


async def _send_reply(
    update: Update,
    text: str,
    voice_reply: bool,
    lang: str | None,
) -> None:
    await update.message.reply_text(text)
    if voice_reply:
        audio_path = await text_to_voice(text, lang=lang or "en")
        if audio_path:
            with open(audio_path, "rb") as f:
                await update.message.reply_voice(voice=f)
            import os as _os
            _os.unlink(audio_path)
