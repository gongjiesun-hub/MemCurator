from typing import Any, Literal

from pydantic import BaseModel, Field


class Filters(BaseModel):
    tags: list[str] = Field(default_factory=list)
    levels: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5])
    time_range: dict[str, str | None] = Field(default_factory=dict)
    entities: list[str] = Field(default_factory=list)


class RecallOptions(BaseModel):
    mode: Literal["auto", "directory", "direct", "progressive"] = "auto"
    multi_hop: Literal["auto", "on", "off"] = "auto"
    budget_tokens: int | None = None
    rewrite: bool = True
    include_history: bool = False
    include_evidence: bool = True
    include_conflicts: bool = True
    abstain_policy: Literal["soft", "strict"] = "soft"
    expand_id: str | None = None
    exclude_ids: list[str] = Field(default_factory=list)
    explain: bool = True


class SearchRequest(BaseModel):
    query: str
    user_id: str
    top_k: int = Field(default=8, ge=1, le=100)
    options: list[str] | None = None
    session_id: str | None = None
    scenario: str = "chat"
    valid_at: str | None = None
    known_at: str | None = None
    filters: Filters = Field(default_factory=Filters)
    recall_options: RecallOptions = Field(default_factory=RecallOptions)


class SearchDataItem(BaseModel):
    id: str
    content: str
    score: float | None = None
    created_at: str | None = None


class SearchMeta(BaseModel):
    abstained: bool = False
    abstain_reason: str | None = None
    missing: list[str] = Field(default_factory=list)
    query: dict[str, Any] = Field(default_factory=dict)
    budget: dict[str, Any] = Field(default_factory=dict)
    trace: dict[str, Any] = Field(default_factory=dict)
    profile: dict[str, Any] | None = None
    context: str | None = None
    instructions: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    data: list[SearchDataItem]
    meta: SearchMeta = Field(default_factory=SearchMeta)
