import os
import logging
from typing import List, Optional
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

logger = logging.getLogger(__name__)


class EmbeddingProvider:
    """
    Central gateway for generating dense text embeddings.
    Currently routes through Google GenAI embeddings; swap the backend here
    without touching ingestion or retrieval logic.
    """

    DEFAULT_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
    DEFAULT_DIM = int(os.getenv("EMBEDDING_DIM", "768"))

    def __init__(self, model: Optional[str] = None, output_dimensionality: Optional[int] = None):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "GEMINI_API_KEY is not set. "
                "Add it to your .env file or export it as an environment variable."
            )
        self.client = genai.Client(api_key=api_key)
        self.model = model or self.DEFAULT_MODEL
        self.output_dimensionality = output_dimensionality or self.DEFAULT_DIM

    def embed_text(self, text: str) -> List[float]:
        """Generate an embedding vector for a single text string."""
        try:
            response = self.client.models.embed_content(
                model=self.model,
                contents=text,
                config=types.EmbedContentConfig(
                    output_dimensionality=self.output_dimensionality
                ),
            )
            return response.embeddings[0].values
        except Exception as e:
            logger.error(f"Embedding request failed: {e}")
            raise RuntimeError(f"Embedding request failed: {e}")

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embedding vectors for a list of texts."""
        if not texts:
            return []
        try:
            response = self.client.models.embed_content(
                model=self.model,
                contents=texts,
                config=types.EmbedContentConfig(
                    output_dimensionality=self.output_dimensionality
                ),
            )
            return [item.values for item in response.embeddings]
        except Exception as e:
            logger.error(f"Batch embedding request failed: {e}")
            raise RuntimeError(f"Batch embedding request failed: {e}")
