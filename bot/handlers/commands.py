"""
Bot command handlers — /start /help /mode /memory /forget /remind /reminders /voiceon /voiceoff /export /clear
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from bot.features.export import export_chat_pdf
from bot.features.modes import MODES, mode_list_text
from bot.memory.database import (
    add_fact,
    add_reminder,
    clear_facts,
    clear_history,
    get_all_history,
    get_facts,
    get_settings,
    get_user_reminders,
    upsert_settings,
)

REPO_URL = "https://github.com/rohith547/pocket-ai"


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    await upsert_settings(
        user.id,
        username=user.username,
        first_name=user.first_name,
    )
    name = user.first_name or "there"
    text = (
        f"👋 Hey *{name}!* Welcome to *Pocket AI* — your free AI assistant.\n\n"
        "I can help you with *anything* — ask me questions, send voice messages, "
        "share images, paste links, set reminders, and switch between expert modes.\n\n"
        "*Quick start:*\n"
        "• Just type your question\n"
        "• 🎙️ Send a voice note — I'll transcribe and reply\n"
        "• 📸 Send a photo — I'll analyse it\n"
        "• 🔗 Paste a URL — I'll summarise it\n"
        "• `/mode doctor` — switch to Medical Guide mode\n\n"
        f"Type /help for all commands. ⭐ [Star on GitHub]({REPO_URL})"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN, disable_web_page_preview=True)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "*Pocket AI — Commands*\n\n"
        "*/start* — Welcome message\n"
        "*/help* — This menu\n"
        "*/mode \\[name\\]* — Switch AI mode (doctor, teacher, coder…)\n"
        "*/modes* — List all available modes\n"
        "*/memory \\[fact\\]* — Tell me something to remember about you\n"
        "*/memories* — Show what I know about you\n"
        "*/forget* — Clear your memories\n"
        "*/remind \\[time\\] \\[message\\]* — Set a reminder\n"
        "  Example: `/remind 30m Take your medicine`\n"
        "  Supports: `10m` `2h` `1d`\n"
        "*/reminders* — List your upcoming reminders\n"
        "*/voiceon* — Enable voice replies\n"
        "*/voiceoff* — Disable voice replies\n"
        "*/export* — Download your full chat history as PDF\n"
        "*/clear* — Clear your conversation history\n\n"
        f"💡 *Tip:* You can send text, voice notes, photos, and URLs.\n"
        f"⭐ [Open Source on GitHub]({REPO_URL})"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2, disable_web_page_preview=True)


async def cmd_modes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(mode_list_text(), parse_mode=ParseMode.MARKDOWN)


async def cmd_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text(
            "Please specify a mode. Example: `/mode doctor`\n\nUse /modes to see all options.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    key = context.args[0].lower()
    if key not in MODES:
        await update.message.reply_text(
            f"Unknown mode *{key}*. Use /modes to see available options.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    await upsert_settings(update.effective_user.id, mode=key)
    m = MODES[key]
    await update.message.reply_text(
        f"{m['emoji']} Switched to *{m['name']}* mode.\n_{m['description']}_",
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_memory(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text(
            "Tell me something to remember! Example:\n`/memory I am diabetic`\n`/memory I prefer short answers`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    fact = " ".join(context.args)
    await add_fact(update.effective_user.id, fact)
    await update.message.reply_text(f"✅ Got it! I'll remember: _{fact}_", parse_mode=ParseMode.MARKDOWN)


async def cmd_memories(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    facts = await get_facts(update.effective_user.id)
    if not facts:
        await update.message.reply_text(
            "I don't know anything about you yet.\nUse `/memory [fact]` to tell me something.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    lines = "\n".join(f"• {f}" for f in facts)
    await update.message.reply_text(
        f"*What I know about you:*\n\n{lines}",
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_forget(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await clear_facts(update.effective_user.id)
    await update.message.reply_text("🧹 All your memories cleared.")


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    count = await clear_history(update.effective_user.id)
    await update.message.reply_text(f"🧹 Cleared {count} messages from your conversation history.")


async def cmd_voiceon(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await upsert_settings(update.effective_user.id, voice_reply=True)
    await update.message.reply_text("🔊 Voice replies *enabled*. I'll speak my answers.", parse_mode=ParseMode.MARKDOWN)


async def cmd_voiceoff(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await upsert_settings(update.effective_user.id, voice_reply=False)
    await update.message.reply_text("🔇 Voice replies *disabled*.", parse_mode=ParseMode.MARKDOWN)


async def cmd_remind(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            "*Usage:* `/remind [time] [message]`\n\n"
            "*Examples:*\n"
            "`/remind 30m Take your medicine`\n"
            "`/remind 2h Call the doctor`\n"
            "`/remind 1d Review the report`\n\n"
            "Supports: `m` = minutes, `h` = hours, `d` = days",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    time_str = context.args[0].lower()
    reminder_text = " ".join(context.args[1:])
    delta = _parse_time_delta(time_str)

    if delta is None:
        await update.message.reply_text(
            "⚠️ Invalid time format. Use `30m`, `2h`, or `1d`.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    remind_at = datetime.utcnow() + delta
    await add_reminder(
        update.effective_user.id,
        update.effective_chat.id,
        reminder_text,
        remind_at,
    )
    human = _human_delta(delta)
    await update.message.reply_text(
        f"⏰ Reminder set! I'll message you in *{human}*:\n_{reminder_text}_",
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_reminders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    reminders = await get_user_reminders(update.effective_user.id)
    if not reminders:
        await update.message.reply_text("You have no upcoming reminders.")
        return

    lines = []
    for r in reminders:
        dt = r["remind_at"][:16].replace("T", " ")
        lines.append(f"• _{r['message']}_ — `{dt} UTC`")
    await update.message.reply_text(
        "*Your upcoming reminders:*\n\n" + "\n".join(lines),
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_export(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    await update.message.reply_text("📄 Generating your chat history PDF…")

    messages = await get_all_history(user.id)
    if not messages:
        await update.message.reply_text("No conversation history to export yet.")
        return

    name = user.first_name or user.username or str(user.id)
    pdf_path = export_chat_pdf(messages, name, user.id)

    with open(pdf_path, "rb") as f:
        await update.message.reply_document(
            document=f,
            filename=f"pocket_ai_chat_{user.id}.pdf",
            caption="📄 Your full Pocket AI conversation history.",
        )

    os.unlink(pdf_path)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_time_delta(s: str) -> timedelta | None:
    match = re.fullmatch(r"(\d+)([mhd])", s)
    if not match:
        return None
    value, unit = int(match.group(1)), match.group(2)
    if unit == "m":
        return timedelta(minutes=value)
    if unit == "h":
        return timedelta(hours=value)
    if unit == "d":
        return timedelta(days=value)
    return None


def _human_delta(delta: timedelta) -> str:
    total = int(delta.total_seconds())
    if total < 3600:
        return f"{total // 60} minutes"
    if total < 86400:
        return f"{total // 3600} hours"
    return f"{total // 86400} days"
