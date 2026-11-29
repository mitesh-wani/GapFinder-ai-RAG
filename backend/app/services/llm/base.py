"""
LLM Client interface — all LLM providers follow this protocol.
"""

from typing import Protocol
from pydantic import BaseModel


class LlmValidationError(Exception):
    """Raised when the LLM response fails Pydantic validation after retries."""
    pass


class LlmClient(Protocol):
    """Interface for LLM providers."""

    async def generate_json(
        self,
        system: str,
        user: str,
        schema: type[BaseModel],
        temperature: float = 0.0,
        max_retries: int = 2,
    ) -> BaseModel:
        """
        Send a prompt to the LLM and parse the response as a Pydantic model.

        - Uses low temperature for deterministic output
        - Forces JSON mode if the provider supports it
        - Strips code fences from the response
        - Validates with Pydantic
        - On validation failure, retries with the error message appended
        - Raises LlmValidationError after all retries are exhausted
        """
        ...
