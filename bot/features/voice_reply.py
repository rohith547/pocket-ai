"""
Voice reply — converts text to an OGG voice message using gTTS.
"""

from __future__ import annotations

import os
import tempfile

from gtts import gTTS  # type: ignore[import-untyped]


async def text_to_voice(text: str, lang: str = "en") -> str | None:
    """
    Convert text to an OGG audio file.
    Returns the file path, or None on failure.
    """
    try:
        # Keep replies short for voice — trim to 500 chars
        voice_text = text[:500] + ("…" if len(text) > 500 else "")
        tts = gTTS(text=voice_text, lang=_safe_lang(lang), slow=False)
        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        tts.save(tmp.name)
        return tmp.name
    except Exception:
        return None


def _safe_lang(lang: str) -> str:
    """Map detected language codes to gTTS-supported codes."""
    mapping = {
        "zh-cn": "zh-CN", "zh-tw": "zh-TW",
        "pt": "pt", "es": "es", "fr": "fr",
        "de": "de", "ja": "ja", "ko": "ko",
        "ar": "ar", "hi": "hi", "it": "it",
        "ru": "ru", "nl": "nl", "tr": "tr",
        "pl": "pl", "sv": "sv", "uk": "uk",
    }
    return mapping.get(lang.lower(), "en")
