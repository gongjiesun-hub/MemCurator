from typing import Any, Literal

from pydantic import BaseModel, Field


class MessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    timestamp: int | None = None
    message_id: str | None = None


class FeedbackIn(BaseModel):
    recall_id: str | None = None
    memory_ids: list[str] = Field(default_factory=list)
    signal: Literal["cited", "helpful", "wrong", "outdated", "ignored", "correction"]
    score: float | None = None
    corrected_content: str | None = None
    comment: str | None = None


class AddOptions(BaseModel):
    flush: bool = False
    extract_levels: list[str] = Field(default_factory=lambda: ["L2", "L3"])
    sensitivity: Literal["normal", "private", "secret"] = "normal"
    eval_mode: bool | None = None
    store_raw: bool | None = None


class AddRequest(BaseModel):
    request_id: str
    messages: list[MessageIn]
    user_id: str
    session_id: str
    scenario: str = "chat"
    agent_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    feedback: list[FeedbackIn] = Field(default_factory=list)
    add_options: AddOptions = Field(default_factory=AddOptions)


class AddMeta(BaseModel):
    job_id: str | None = None
    window_id: str | None = None
    buffered: bool = False
    duplicates: int = 0
    indexed: str = "fts+vector"
    idempotent_replay: bool = False


class AddResponse(BaseModel):
    success: bool = True
    request_id: str
    user_id: str
    session_id: str
    meta: AddMeta = Field(default_factory=AddMeta)
