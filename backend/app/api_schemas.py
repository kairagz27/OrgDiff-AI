from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas import SourceBlock


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectCreate(Request):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=4000)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    project_id: str
    kind: str
    side: str | None
    method: str
    status: str
    stage: str
    progress: int
    error: str | None
    created_at: str
    updated_at: str


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str
    created_at: str
    updated_at: str
    document_count: int
    finding_count: int
    latest_job: JobOut | None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    project_id: str
    side: str
    filename: str
    format: str
    size_bytes: int
    created_at: str
    blocks: list[SourceBlock]
    warnings: list[str]


class ExtractRequest(Request):
    side: Literal["before", "after"]


class AnalyzeRequest(Request):
    method: Literal["hybrid", "tfidf", "exact"] = "hybrid"


class FindingReview(Request):
    review_status: Literal["pending", "confirmed", "rejected", "needs_review"]
    review_note: str = Field(default="", max_length=4000)
