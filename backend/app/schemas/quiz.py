"""
Pydantic schemas for quiz generation, attempts, and results.
"""

from pydantic import BaseModel, Field


# --- LLM output schemas ---

class LlmQuestion(BaseModel):
    """Single question as returned by the LLM."""
    question_text: str
    options: list[str]
    correct_index: int
    explanation: str
    evidence_quote: str
    chunk_id: str


class LlmQuizOutput(BaseModel):
    """Full LLM response for quiz generation."""
    questions: list[LlmQuestion] = []


# --- API request schemas ---

class QuizStartRequest(BaseModel):
    """Request body for POST /subjects/{id}/quizzes."""
    mode: str = Field(..., pattern="^(diagnostic|retest|pulse)$")
    unit_name: str | None = None
    topic_ids: list[str] | None = None


class QuizSubmitRequest(BaseModel):
    """Request body for POST /quizzes/{id}/submit."""
    answers: list["AnswerInput"]


class AnswerInput(BaseModel):
    """One answer in a quiz submission."""
    question_id: str
    selected_index: int = Field(..., ge=0, le=3)
    confident: bool = False


class PlanSettingsRequest(BaseModel):
    """Request body for PATCH /subjects/{id}/plan-settings."""
    plan_days: int = Field(..., ge=1, le=60)
    plan_hours_per_day: float = Field(..., ge=0.5, le=12)


class AskRequest(BaseModel):
    """Request body for POST /subjects/{id}/ask."""
    question: str = Field(..., min_length=1, max_length=500)
    topic_id: str | None = None


class CreateClassRequest(BaseModel):
    """Request body for POST /classes."""
    name: str = Field(..., min_length=1, max_length=200)


class JoinClassRequest(BaseModel):
    """Request body for POST /classes/join."""
    join_code: str = Field(..., min_length=6, max_length=6)
    subject_id: str
