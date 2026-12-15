import os
from typing import Optional
from dotenv import load_dotenv
from groq import Groq

load_dotenv()


class GroqClientManager:
    """
    Singleton-like access to the Groq Client.
    Responsible for initializing the client with the correct API keys and configuration.
    API keys and secrets are loaded directly from environment variables.
    """

    _client: Optional[Groq] = None

    @classmethod
    def get_client(cls) -> Groq:
        if cls._client is None:
            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                raise EnvironmentError(
                    "GROQ_API_KEY is not set. "
                    "Add it to your .env file or export it as an environment variable."
                )
            cls._client = Groq(api_key=api_key)
        return cls._client
