"""
Google Gemini LLM client — implements the LlmClient protocol.
"""

import json
import re
import logging

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.services.llm.base import LlmValidationError

logger = logging.getLogger("gapfinder")


class GeminiClient:
    """LLM client using Google Gemini API."""

    def __init__(self):
        self.client = genai.Client(api_key=settings.llm_api_key)
        self.model = settings.llm_model

    async def generate_json(
        self,
        system: str,
        user: str,
        schema: type[BaseModel],
        temperature: float = 0.0,
        max_retries: int = 2,
    ) -> BaseModel:
        """
        Send prompt to Gemini and parse response as a Pydantic model.
        Retries with validation error feedback on failure.
        """
        last_error = None

        for attempt in range(max_retries + 1):
            # On retry, append the validation error to help the LLM fix it
            prompt = user
            if last_error and attempt > 0:
                prompt += f"\n\nYour previous response had this error: {last_error}\nPlease fix it and return valid JSON."

            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        temperature=temperature,
                        response_mime_type="application/json",
                    ),
                )

                raw_text = response.text
                if not raw_text:
                    last_error = "Empty response from LLM"
                    continue

                # Strip markdown code fences if present
                cleaned = self._strip_code_fences(raw_text)

                # Parse JSON
                data = json.loads(cleaned)

                # Validate with Pydantic
                result = schema.model_validate(data)
                return result

            except json.JSONDecodeError as e:
                last_error = f"Invalid JSON: {e}"
                logger.warning(f"Gemini attempt {attempt+1}: {last_error}")
            except ValidationError as e:
                last_error = str(e)
                logger.warning(f"Gemini attempt {attempt+1}: Pydantic validation failed: {last_error}")
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Gemini attempt {attempt+1}: {last_error}")

        raise LlmValidationError(f"LLM failed after {max_retries+1} attempts. Last error: {last_error}")

    def _strip_code_fences(self, text: str) -> str:
        """Remove markdown code fences (```json ... ```) from LLM output."""
        text = text.strip()
        # Remove ```json ... ``` or ``` ... ```
        pattern = r'^```(?:json)?\s*\n?(.*?)\n?```$'
        match = re.match(pattern, text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return text
