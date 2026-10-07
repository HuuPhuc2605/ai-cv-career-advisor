import json
from typing import Any

import httpx

from app.services.llm_client import LlmProviderResponse
from app.schemas.extracted_data import ExtractedCvData


class HttpLlmProvider:
    def __init__(
        self,
        endpoint: str,
        api_key: str | None,
        model: str | None,
        timeout_seconds: float,
    ) -> None:
        self.endpoint = endpoint
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def generate_content(self, prompt: str) -> LlmProviderResponse:
        if not self.api_key:
            raise RuntimeError("GOOGLE_AI_API_KEY is not configured")

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        payload: dict[str, Any] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.0,
                "topP": 0.8,
                "maxOutputTokens": 8192,
                "responseMimeType": "application/json",
                "responseJsonSchema": ExtractedCvData.model_json_schema(by_alias=True),
            },
        }
        url = (
            f"{self.endpoint.rstrip('/')}/models/"
            f"{self.model}:generateContent"
        )

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(
                url,
                json=payload,
                headers=headers,
            )
            response.raise_for_status()

        return LlmProviderResponse(self._extract_text(response.json()))

    @staticmethod
    def _extract_text(payload: Any) -> str:
        if isinstance(payload, str):
            return payload
        if isinstance(payload, dict):
            for key in ("text", "output_text", "content"):
                value = payload.get(key)
                if isinstance(value, str):
                    return value

            choices = payload.get("choices")
            if isinstance(choices, list) and choices:
                first = choices[0]
                if isinstance(first, dict):
                    message = first.get("message")
                    if isinstance(message, dict) and isinstance(message.get("content"), str):
                        return message["content"]
                    if isinstance(first.get("text"), str):
                        return first["text"]

            candidates = payload.get("candidates")
            if isinstance(candidates, list) and candidates:
                content = candidates[0].get("content")
                if isinstance(content, dict):
                    parts = content.get("parts")
                    if isinstance(parts, list):
                        text = "".join(
                            part.get("text", "")
                            for part in parts
                            if isinstance(part, dict)
                        )
                        if text:
                            return text

        return json.dumps(payload)
