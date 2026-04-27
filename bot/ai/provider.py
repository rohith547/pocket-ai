"""
Multi-provider AI factory.
Supports: Groq (free), OpenAI, Anthropic, Ollama (local).
Set AI_PROVIDER in .env to switch.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any


class AIProvider:
    """Single interface for all AI backends."""

    def __init__(self) -> None:
        self.provider = os.getenv("AI_PROVIDER", "groq").lower()
        self._validate()

    def _validate(self) -> None:
        valid = {"groq", "openai", "anthropic", "ollama"}
        if self.provider not in valid:
            raise ValueError(f"AI_PROVIDER must be one of: {valid}")

    # ── Public API ────────────────────────────────────────────────────────────

    async def chat(self, messages: list[dict], system: str = "") -> str:
        """Send a conversation and return the assistant reply."""
        if self.provider == "groq":
            return await self._groq_chat(messages, system)
        if self.provider == "openai":
            return await self._openai_chat(messages, system)
        if self.provider == "anthropic":
            return await self._anthropic_chat(messages, system)
        if self.provider == "ollama":
            return await self._ollama_chat(messages, system)
        raise NotImplementedError

    async def transcribe(self, audio_path: str) -> str:
        """Transcribe an audio file to text."""
        if self.provider in {"groq", "openai"}:
            return await self._whisper_transcribe(audio_path)
        # Anthropic / Ollama — fall back to Groq if key available
        if os.getenv("GROQ_API_KEY"):
            return await self._whisper_transcribe(audio_path, force_groq=True)
        return "[Voice transcription not available for this provider. Set GROQ_API_KEY as fallback.]"

    async def vision(self, image_path: str, prompt: str, system: str = "") -> str:
        """Describe or analyse an image."""
        if self.provider == "groq":
            return await self._groq_vision(image_path, prompt, system)
        if self.provider == "openai":
            return await self._openai_vision(image_path, prompt, system)
        if self.provider == "anthropic":
            return await self._anthropic_vision(image_path, prompt, system)
        # Ollama vision requires a vision-capable model — best-effort
        if os.getenv("GROQ_API_KEY"):
            return await self._groq_vision(image_path, prompt, system)
        return "[Image analysis not available for your current AI provider.]"

    # ── Groq ──────────────────────────────────────────────────────────────────

    async def _groq_chat(self, messages: list[dict], system: str) -> str:
        from groq import AsyncGroq  # type: ignore[import-untyped]

        client = AsyncGroq(api_key=os.environ["GROQ_API_KEY"])
        full_messages = self._prepend_system(messages, system)
        response = await client.chat.completions.create(
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            messages=full_messages,
            temperature=0.7,
            max_tokens=1024,
        )
        return response.choices[0].message.content.strip()

    async def _groq_vision(self, image_path: str, prompt: str, system: str) -> str:
        from groq import AsyncGroq  # type: ignore[import-untyped]

        client = AsyncGroq(api_key=os.environ["GROQ_API_KEY"])
        b64 = _image_to_base64(image_path)
        mime = _mime_type(image_path)
        messages: list[dict[str, Any]] = [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        if system:
            messages.insert(0, {"role": "system", "content": system})
        response = await client.chat.completions.create(
            model=os.getenv("GROQ_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),
            messages=messages,
            max_tokens=1024,
        )
        return response.choices[0].message.content.strip()

    async def _whisper_transcribe(self, audio_path: str, force_groq: bool = False) -> str:
        from groq import AsyncGroq  # type: ignore[import-untyped]

        key = os.environ.get("GROQ_API_KEY") if (self.provider == "groq" or force_groq) else None
        if not key:
            key = os.environ.get("OPENAI_API_KEY")
            from openai import AsyncOpenAI  # type: ignore[import-untyped]
            client_oai = AsyncOpenAI(api_key=key)
            with open(audio_path, "rb") as f:
                result = await client_oai.audio.transcriptions.create(
                    model="whisper-1", file=f
                )
            return result.text.strip()

        client = AsyncGroq(api_key=key)
        with open(audio_path, "rb") as f:
            result = await client.audio.transcriptions.create(
                model="whisper-large-v3-turbo",
                file=(Path(audio_path).name, f, "audio/ogg"),
                response_format="text",
            )
        return str(result).strip()

    # ── OpenAI ────────────────────────────────────────────────────────────────

    async def _openai_chat(self, messages: list[dict], system: str) -> str:
        from openai import AsyncOpenAI  # type: ignore[import-untyped]

        client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
        full_messages = self._prepend_system(messages, system)
        response = await client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=full_messages,
            temperature=0.7,
            max_tokens=1024,
        )
        return response.choices[0].message.content.strip()

    async def _openai_vision(self, image_path: str, prompt: str, system: str) -> str:
        from openai import AsyncOpenAI  # type: ignore[import-untyped]

        client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
        b64 = _image_to_base64(image_path)
        mime = _mime_type(image_path)
        messages: list[dict[str, Any]] = [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        if system:
            messages.insert(0, {"role": "system", "content": system})
        response = await client.chat.completions.create(
            model=os.getenv("OPENAI_VISION_MODEL", "gpt-4o"),
            messages=messages,
            max_tokens=1024,
        )
        return response.choices[0].message.content.strip()

    # ── Anthropic ─────────────────────────────────────────────────────────────

    async def _anthropic_chat(self, messages: list[dict], system: str) -> str:
        import anthropic  # type: ignore[import-untyped]

        client = anthropic.AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        response = await client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-20241022"),
            max_tokens=1024,
            system=system or "You are a helpful AI assistant.",
            messages=messages,
        )
        return response.content[0].text.strip()

    async def _anthropic_vision(self, image_path: str, prompt: str, system: str) -> str:
        import anthropic  # type: ignore[import-untyped]

        client = anthropic.AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        b64 = _image_to_base64(image_path)
        mime = _mime_type(image_path)
        response = await client.messages.create(
            model=os.getenv("ANTHROPIC_VISION_MODEL", "claude-3-5-sonnet-20241022"),
            max_tokens=1024,
            system=system or "You are a helpful AI assistant.",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}},
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        )
        return response.content[0].text.strip()

    # ── Ollama ────────────────────────────────────────────────────────────────

    async def _ollama_chat(self, messages: list[dict], system: str) -> str:
        import httpx

        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        model = os.getenv("OLLAMA_MODEL", "llama3.2")
        full_messages = self._prepend_system(messages, system)
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{base_url}/api/chat",
                json={"model": model, "messages": full_messages, "stream": False},
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"].strip()

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _prepend_system(messages: list[dict], system: str) -> list[dict]:
        if not system:
            return messages
        return [{"role": "system", "content": system}] + messages


def _image_to_base64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _mime_type(path: str) -> str:
    ext = Path(path).suffix.lower()
    return {"jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
            ".gif": "image/gif", ".webp": "image/webp"}.get(ext, "image/jpeg")
