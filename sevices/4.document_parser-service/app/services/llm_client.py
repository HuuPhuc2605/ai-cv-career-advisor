import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any

from app.schemas.extracted_data import ExtractedCvData


class LlmTimeoutError(asyncio.TimeoutError):
    pass


class LlmResponseError(ValueError):
    pass


class LlmProviderResponse:
    def __init__(self, text: str) -> None:
        self.text = text


class LlmClient:
    def __init__(
        self,
        generate_content: Callable[[str], Awaitable[Any]],
        timeout_seconds: float = 30.0,
    ) -> None:
        self.generate_content = generate_content
        self.timeout_seconds = timeout_seconds

    async def extract_structured_data(self, text: str) -> ExtractedCvData:
        prompt = (
            "Extract the CV into JSON with exactly these top-level keys: "
            "education, experience, skills. Return JSON only.\n\nCV:\n" + text
        )
        try:
            response = await asyncio.wait_for(
                self.generate_content(prompt), timeout=self.timeout_seconds
            )
        except asyncio.TimeoutError as exc:
            raise LlmTimeoutError from exc

        response_text = getattr(response, "text", response)
        if not isinstance(response_text, str) or not response_text.strip():
            raise LlmResponseError("LLM returned an empty response")
        try:
            payload = json.loads(response_text)
            return ExtractedCvData.model_validate(payload)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise LlmResponseError("LLM response is not valid structured CV data") from exc
