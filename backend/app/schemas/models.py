"""
Pydantic models for API requests, responses, and LLM output validation.
"""

from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime
from uuid import UUID


# ---- API Request/Response models ----

class SubjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)


class SubjectResponse(BaseModel):
    id: str
    name: str
    pipeline_status: str
    pipeline_error: str | None = None
    created_at: datetime

    @field_validator("id", mode="before")
    @classmethod
    def coerce_id(cls, v):
        return str(v) if v is not None else v


class FilePresignRequest(BaseModel):
    file_name: str
    mime_type: str
    size_bytes: int
    source_type: str = Field(..., pattern=r"^(syllabus|textbook|notes|pyq)$")
    paper_year: int | None = None
    content_hash: str | None = None


class FilePresignResponse(BaseModel):
    upload_url: str
    s3_key: str
    file_id: str


class FileConfirmRequest(BaseModel):
    file_id: str


class FileResponse(BaseModel):
    id: str
    source_type: str
    file_name: str
    status: str
    error: str | None = None
    paper_year: int | None = None
    page_count: int | None = None
    created_at: datetime

    @field_validator("id", mode="before")
    @classmethod
    def coerce_id(cls, v):
        return str(v) if v is not None else v


class FileUpdate(BaseModel):
    paper_year: int | None = None
    source_type: str | None = Field(None, pattern=r"^(syllabus|textbook|notes|pyq)$")


class PipelineStatusResponse(BaseModel):
    pipeline_status: str
    step: str | None = None
    files: list[FileResponse] = []
    gate_a: dict | None = None
    counts: dict = {}


class TopicResponse(BaseModel):
    id: str
    unit_order: int
    unit_name: str
    topic_order: int
    topic_name: str
    search_keywords: list[str] = []
    pyq_total_marks: float = 0
    pyq_frequency: int = 0
    exam_value: float = 0
    chunk_count: int = 0
    has_notes: bool = False
    has_textbook: bool = False
    has_pyq: bool = False

    @field_validator("id", mode="before")
    @classmethod
    def coerce_id(cls, v):
        return str(v) if v is not None else v


class ChunkResponse(BaseModel):
    id: str
    source_type: str
    chunk_index: int
    section_title: str | None = None
    page_number: int
    content: str
    file_name: str
    source_file_id: str

    @field_validator("id", "source_file_id", mode="before")
    @classmethod
    def coerce_ids(cls, v):
        return str(v) if v is not None else v


class PYQQuestionResponse(BaseModel):
    id: str
    question_no: str | None = None
    question_text: str
    marks: float | None = None
    paper_year: int | None = None
    page_number: int | None = None
    topic_id: str | None = None
    topic_name: str | None = None

    @field_validator("id", "topic_id", mode="before")
    @classmethod
    def coerce_ids(cls, v):
        return str(v) if v is not None else v


# ---- LLM output schemas (strict JSON validation) ----

class TopicItem(BaseModel):
    """A single topic from the syllabus."""
    topic_name: str = Field(..., alias="topic_name")


class UnitTopics(BaseModel):
    """One unit with its topics, extracted from the syllabus."""
    unit_name: str
    topics: list[str]

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data):
        if isinstance(data, dict):
            # Accept 'unit' or 'name' as fallback for 'unit_name'
            if "unit_name" not in data and "unit" in data:
                data["unit_name"] = data["unit"]
            elif "unit_name" not in data and "name" in data:
                data["unit_name"] = data["name"]

            # If topics is list of dicts like [{"topic_name": "foo"}], flatten to strings
            if "topics" in data and isinstance(data["topics"], list):
                flattened = []
                for t in data["topics"]:
                    if isinstance(t, dict):
                        flattened.append(t.get("topic_name") or t.get("name") or t.get("topic") or str(t))
                    else:
                        flattened.append(str(t))
                data["topics"] = flattened
        return data


class TopicExtractionResult(BaseModel):
    """Full LLM response for topic extraction."""
    units: list[UnitTopics]


class AliasResult(BaseModel):
    """LLM response for keyword aliases per topic."""
    aliases: dict[str, list[str]]

    @model_validator(mode="before")
    @classmethod
    def normalize_aliases(cls, data):
        if isinstance(data, dict):
            # If already has 'aliases', check if it's a list of dicts like [{"topic": "...", "aliases": [...]}]
            if "aliases" in data:
                raw_aliases = data["aliases"]
                if isinstance(raw_aliases, list):
                    converted = {}
                    for item in raw_aliases:
                        if isinstance(item, dict):
                            t_name = item.get("topic") or item.get("topic_name") or item.get("name") or ""
                            t_aliases = item.get("aliases") or item.get("keywords") or []
                            if t_name:
                                converted[t_name] = [str(x) for x in t_aliases] if isinstance(t_aliases, list) else [str(t_aliases)]
                    data["aliases"] = converted
                return data
            # If LLM returned {"Topic A": ["alias1", "alias2"], ...} directly without top-level 'aliases' key
            return {"aliases": data}
        elif isinstance(data, list):
            # If LLM returned a list directly: [{"topic": "...", "aliases": [...]}]
            converted = {}
            for item in data:
                if isinstance(item, dict):
                    t_name = item.get("topic") or item.get("topic_name") or item.get("name") or ""
                    t_aliases = item.get("aliases") or item.get("keywords") or []
                    if t_name:
                        converted[t_name] = [str(x) for x in t_aliases] if isinstance(t_aliases, list) else [str(t_aliases)]
            return {"aliases": converted}
        return data


class PYQMarkItem(BaseModel):
    """One question's marks, extracted by LLM when regex fails."""
    question_no: str
    marks: float | None = None


class PYQMarksResult(BaseModel):
    """LLM response for PYQ marks extraction."""
    questions: list[PYQMarkItem]


# ---- Error response ----

class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
