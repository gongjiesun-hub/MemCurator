"""OpenAI-compatible chat client with a disabled/local fallback."""
from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self):
        self.base_url = (settings.llm_base_url or "").rstrip("/")
        self.api_key = settings.llm_api_key
        self.timeout = settings.llm_timeout_seconds

    @property
    def enabled(self) -> bool:
        return settings.llm_enabled

    async def chat_json(
        self,
        system: str,
        user: str,
        model: str | None = None,
        timeout: int | None = None,
    ) -> dict[str, Any] | None:
        if not self.enabled:
            return None
        payload = {
            "model": model or settings.extract_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.1,
        }
        if settings.llm_json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            async with httpx.AsyncClient(timeout=timeout or self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=payload,
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)
        except Exception as exc:
            logger.warning("llm chat failed: %s", exc)
            return None


llm = LLMClient()
