"""
App configuration — loads from .env file or environment variables.
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent
ROOT_DIR = BASE_DIR.parent

ENV_FILES = (
    str(ROOT_DIR / ".env"),
    str(BASE_DIR / ".env"),
    ".env",
)


class Settings(BaseSettings):
    # Supabase
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    database_url: str = ""

    # AWS S3
    aws_region: str = "ap-south-1"
    aws_s3_bucket: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""

    # OCR
    sarvam_api_key: str = ""
    ocr_provider: str = "sarvam"  # "sarvam" or "pdf_text"

    # LLM
    llm_provider: str = "gemini"
    llm_api_key: str = ""
    llm_model: str = "gemini-3.5-flash"

    # App
    max_upload_mb: int = 25
    allowed_origins: str = "http://localhost:5173"
    exam_w_marks: float = 0.6
    exam_w_freq: float = 0.4

    # Phase 2: Quiz (low token usage)
    questions_per_topic_diagnostic: int = 1
    questions_per_topic_retest: int = 1
    questions_per_topic_pulse: int = 1
    quiz_chunks_per_topic: int = 2
    quiz_max_chars_per_topic: int = 4000
    quiz_topic_concurrency: int = 2
    retest_max_topics: int = 8
    pulse_topics: int = 3
    weak_below: float = 0.5
    mastered_from: float = 0.8
    points_correct_sure: float = 1.0
    points_correct_unsure: float = 0.5
    points_wrong: float = 0.0
    quiz_cache_ttl_minutes: int = 1440  # 24 hours — skip LLM if topic was generated recently

    # Phase 3: Plan
    plan_min_weak: int = 40       # minutes for WEAK / UNTESTED topics
    plan_min_shaky: int = 20      # minutes for SHAKY topics
    plan_priority_base: float = 0.3
    plan_priority_exam: float = 0.7
    readiness_weight_base: float = 0.5

    # Phase 3: Ask
    ask_top_chunks: int = 5
    ask_max_question_chars: int = 500
    llm_output_tokens_quiz: int = 2048

    # Phase 3: Teacher
    class_join_code_len: int = 6

    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Single instance used everywhere
settings = Settings()
