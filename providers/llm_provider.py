import os
import logging
from typing import Iterator, Optional, Type, TypeVar
from pydantic import BaseModel
from dotenv import load_dotenv
from providers.groq_client import GroqClientManager

load_dotenv()

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMProvider:
    """
    Central gateway for all LLM chat completion calls.
    Routes requests through the configured provider (currently Groq / Llama).
    Swap the underlying model or provider here without touching business logic.
    """

    DEFAULT_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")

    def __init__(self, model: Optional[str] = None):
        self.client = GroqClientManager.get_client()
        self.model = model or self.DEFAULT_MODEL

    def chat(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.7,
        response_model: Optional[Type[BaseModel]] = None,
    ) -> str:
        """
        Sends a system + user message to the LLM and returns the response text.

        Args:
            system_prompt:  Instructions / persona for the model.
            user_message:   The user turn content.
            temperature:    Sampling temperature (0.0 = deterministic, 1.0 = creative).
            response_model: Optional Pydantic model. If provided, instructs the model
                            to return a JSON object adhering to the schema.

        Returns:
            The model's response as a plain string.
        """
        if response_model:
            schema_json = response_model.model_json_schema()
            system_prompt += (
                "\n\nYou must return your answer as a valid JSON object. "
                "Your response must strictly adhere to the following JSON schema:\n"
                f"{schema_json}"
            )

        kwargs = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        }

        if response_model:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            completion = self.client.chat.completions.create(**kwargs)
            return completion.choices[0].message.content
        except Exception as e:
            logger.error(f"LLM request failed: {e}")
            raise RuntimeError(f"LLM request failed: {e}")

    def chat_structured(
        self,
        system_prompt: str,
        user_message: str,
        response_model: Type[T],
        temperature: float = 0.0,
    ) -> T:
        """
        Convenience wrapper around chat() that validates and returns a Pydantic model instance.
        """
        raw_json = self.chat(
            system_prompt=system_prompt,
            user_message=user_message,
            temperature=temperature,
            response_model=response_model,
        )
        return response_model.model_validate_json(raw_json)

    def chat_stream(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.7,
    ) -> Iterator[str]:
        """Stream text deltas from the LLM chat completion API."""
        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                temperature=temperature,
                stream=True,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
            )
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as e:
            logger.error(f"LLM stream failed: {e}")
            raise RuntimeError(f"LLM stream failed: {e}")
