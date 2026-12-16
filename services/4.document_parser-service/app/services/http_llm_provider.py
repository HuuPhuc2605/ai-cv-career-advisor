import json
from typing import Any

import httpx

from app.services.llm_client import LlmProviderResponse
from app.schemas.llm_extraction import extraction_schema


class HttpLlmProvider:
    def __init__(
        self,
        endpoint: str,
        api_key: str | None,
        model: str | None,
        timeout_seconds: float,
        thinking_budget: int | None = None,
        compact_citations: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
        fallback_model: str | None = None,
    ) -> None:
        self.endpoint = endpoint
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.fallback_model = fallback_model
        self.thinking_budget = thinking_budget
        self.compact_citations = compact_citations
        self.transport = transport

    async def generate_document(self, prompt: str, document_type: str) -> LlmProviderResponse:
        return await self.generate_content(prompt, document_type=document_type)

    async def generate_content(self, prompt: str, *, document_type: str | None = None) -> LlmProviderResponse:
        if not self.api_key:
            raise RuntimeError("GOOGLE_AI_API_KEY is not configured")

        models = []
        for model in (self.model, self.fallback_model):
            if model and model not in models:
                models.append(model)
        if not models:
            raise RuntimeError("GOOGLE_AI_MODEL is not configured")

        last_error: httpx.HTTPStatusError | None = None
        for index, model in enumerate(models):
            try:
                return await self._generate_content_with_model(prompt, model, document_type)
            except httpx.HTTPStatusError as exc:
                last_error = exc
                can_fail_over = exc.response.status_code == 404 or exc.response.status_code >= 500
                if index == len(models) - 1 or not can_fail_over:
                    raise
        assert last_error is not None
        raise last_error

    async def _generate_content_with_model(self, prompt: str, model: str,
                                           document_type: str | None) -> LlmProviderResponse:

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
                "responseJsonSchema": extraction_schema(self.compact_citations, document_type),
            },
        }
        if self.thinking_budget is not None:
            payload["generationConfig"]["thinkingConfig"] = {"thinkingBudget": self.thinking_budget}
        if model.startswith("gemini-3."):
            # Gemini 3 recommends its default sampling; 2.5 settings can hurt latency.
            payload["generationConfig"]["temperature"] = 1.0
            payload["generationConfig"].pop("topP", None)
            if "flash-lite" in model and self.thinking_budget in (None, 0):
                payload["generationConfig"]["thinkingConfig"] = {"thinkingLevel": "minimal"}
        url = (
            f"{self.endpoint.rstrip('/')}/models/"
            f"{model}:generateContent"
        )

        async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self.transport) as client:
            response = await client.post(
                url,
                json=payload,
                headers=headers,
            )
            response.raise_for_status()

        data = response.json()
        candidate = (data.get("candidates") or [{}])[0] if isinstance(data, dict) else {}
        return LlmProviderResponse(self._extract_text(data),
                                   data.get("usageMetadata", {}) if isinstance(data, dict) else {},
                                   candidate.get("finishReason"))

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
                            if isinstance(part, dict) and not part.get("thought")
                        )
                        if text:
                            return text

        return json.dumps(payload)
