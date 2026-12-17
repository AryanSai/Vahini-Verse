"""DeepEval LLM adapters wrapping VahiniVerse's Groq LLMProvider and Google Gemini."""

import asyncio
import os
import threading
import time
from typing import Optional, Type, Union

from deepeval.models import DeepEvalBaseLLM
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

from providers.llm_provider import LLMProvider

load_dotenv()


class GroqDeepEvalLLM(DeepEvalBaseLLM):
    """Adapter exposing VahiniVerse's LLMProvider to DeepEval metrics."""

    def __init__(
        self,
        model: Optional[str] = None,
        provider: Optional[LLMProvider] = None,
        min_interval_s: float = 2.0,
    ):
        self._provider = provider or LLMProvider(model=model)
        self._min_interval_s = max(0.0, min_interval_s)
        self._lock = threading.Lock()
        self._last_call_ts = 0.0
        super().__init__(model=self._provider.model)

    def load_model(self) -> LLMProvider:
        return self._provider

    def get_model_name(self) -> str:
        return f"groq/{self._provider.model}"

    def supports_structured_outputs(self) -> bool:
        return True

    def supports_json_mode(self) -> bool:
        return True

    def _pace(self) -> None:
        if self._min_interval_s <= 0:
            return
        with self._lock:
            now = time.monotonic()
            wait = self._min_interval_s - (now - self._last_call_ts)
            if wait > 0:
                time.sleep(wait)
            self._last_call_ts = time.monotonic()

    def generate(
        self, prompt: str, schema: Optional[Type[BaseModel]] = None
    ) -> Union[str, BaseModel]:
        system_prompt = (
            "You are a precise, impartial evaluation judge. "
            "Follow the scoring rubric strictly and output only what is requested."
        )
        max_attempts = 4
        for attempt in range(1, max_attempts + 1):
            self._pace()
            try:
                if schema is not None:
                    return self._provider.chat_structured(
                        system_prompt=system_prompt,
                        user_message=prompt,
                        response_model=schema,
                        temperature=0.0,
                    )
                return self._provider.chat(
                    system_prompt=system_prompt,
                    user_message=prompt,
                    temperature=0.0,
                )
            except Exception as exc:
                msg = str(exc).lower()
                is_daily_limit = "requests per day" in msg or "(rpd)" in msg
                is_rate_limit = "429" in msg or "rate_limit" in msg or "rate limit" in msg
                if is_rate_limit and not is_daily_limit and attempt < max_attempts:
                    time.sleep(15.0 * attempt)
                    continue
                raise

    async def a_generate(
        self, prompt: str, schema: Optional[Type[BaseModel]] = None
    ) -> Union[str, BaseModel]:
        return await asyncio.to_thread(self.generate, prompt, schema)


class GeminiDeepEvalLLM(DeepEvalBaseLLM):
    """High-throughput DeepEval judge backed by Google Gemini (google-genai)."""

    def __init__(
        self,
        model: str = "gemini-3.5-flash-lite",
        api_key: Optional[str] = None,
        min_interval_s: float = 0.3,
    ):
        self._api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self._api_key:
            raise ValueError("GEMINI_API_KEY is required for GeminiDeepEvalLLM")
        self._client = genai.Client(api_key=self._api_key)
        self._model_id = model
        self._min_interval_s = max(0.0, min_interval_s)
        self._lock = threading.Lock()
        self._last_call_ts = 0.0
        super().__init__(model=model)

    def load_model(self) -> genai.Client:
        return self._client

    def get_model_name(self) -> str:
        return f"gemini/{self._model_id}"

    def supports_structured_outputs(self) -> bool:
        return True

    def supports_json_mode(self) -> bool:
        return True

    def _pace(self) -> None:
        if self._min_interval_s <= 0:
            return
        with self._lock:
            now = time.monotonic()
            wait = self._min_interval_s - (now - self._last_call_ts)
            if wait > 0:
                time.sleep(wait)
            self._last_call_ts = time.monotonic()

    def generate(
        self, prompt: str, schema: Optional[Type[BaseModel]] = None
    ) -> Union[str, BaseModel]:
        system_prompt = (
            "You are a precise, impartial evaluation judge. "
            "Follow the scoring rubric strictly and output only what is requested."
        )
        max_attempts = 4
        for attempt in range(1, max_attempts + 1):
            self._pace()
            try:
                if schema is not None:
                    cfg = types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0.0,
                        response_mime_type="application/json",
                        response_schema=schema,
                    )
                    resp = self._client.models.generate_content(
                        model=self._model_id, contents=prompt, config=cfg
                    )
                    return schema.model_validate_json(resp.text or "{}")
                cfg = types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.0,
                )
                resp = self._client.models.generate_content(
                    model=self._model_id, contents=prompt, config=cfg
                )
                return resp.text or ""
            except Exception as exc:
                msg = str(exc).lower()
                is_transient = any(
                    tok in msg
                    for tok in ("429", "resource_exhausted", "503", "unavailable", "high demand")
                )
                if is_transient and attempt < max_attempts:
                    time.sleep(5.0 * attempt)
                    continue
                raise

    async def a_generate(
        self, prompt: str, schema: Optional[Type[BaseModel]] = None
    ) -> Union[str, BaseModel]:
        return await asyncio.to_thread(self.generate, prompt, schema)
