from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    app_env: str = "dev"
    log_level: str = "INFO"

    memcurator_api_key: str = "change_me"
    memcurator_api_keys: str = ""
    default_tenant: str = "default"
    default_timezone: str = "Asia/Shanghai"

    database_url: str = "postgresql+asyncpg://memcurator:change_me@db:5432/memcurator"
    redis_url: str = "redis://redis:6379/0"

    llm_provider: str = "disabled"
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_extract_model: str = ""
    llm_judge_model: str = ""
    llm_timeout_seconds: int = 60
    llm_json_mode: bool = True

    embedding_provider: str = "local"
    embedding_base_url: str = ""
    embedding_api_key: str = ""
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024

    ingest_max_messages: int = 30
    ingest_max_tokens: int = 12000
    ingest_idle_seconds: int = 600
    ingest_store_raw: bool = True
    inline_extract: bool = False

    recall_default_budget: int = 1200
    recall_min_budget: int = 300
    recall_max_budget: int = 4000
    recall_budget_enforce: bool = True
    recall_token_safety_ratio: float = 0.9
    recall_dedup_similarity: float = 0.85
    recall_deadline_ms: int = 1500
    abstain_min_score: float = 0.35
    lexical_engine: str = "pg_fts"

    multi_hop_enabled: bool = True
    multi_hop_default: str = "auto"
    multi_hop_candidates: int = 100
    multi_hop_rerank_pool: int = 50
    multi_hop_seed_topk: int = 15
    multi_hop_hop2_search_limit: int = 10
    multi_hop_hop2_pool: int = 10
    multi_hop_result_topk: int = 5
    multi_hop_max_hops: int = 2
    multi_hop_deadline_ms: int = 1200
    multi_hop_bridge_terms_max: int = 10
    multi_hop_query_variants: int = 3
    multi_hop_graph_hops: int = 2
    bridge_validation: bool = True
    relation_intent: bool = True

    jev_provider: str = "llm"
    jev_base_url: str = ""
    jev_api_key: str = ""
    jev_model: str = ""
    jev_threshold: float = 0.55
    jev_timeout_ms: int = 800
    jev_batch_size: int = 16

    feature_extract_l2: bool = True
    feature_profile: bool = True
    feature_episode: bool = True
    feature_graph: bool = True
    feature_themes: bool = False
    feature_playbooks: bool = False
    feature_local_mirror: bool = False
    decay_s0_days: int = 7
    decay_archive_threshold: float = 0.15
    decay_archive_min_days: int = 90
    decay_min_importance: float = 0.4

    quota_user_daily_tokens: int = 50000
    quota_tenant_daily_tokens: int = 500000
    queue_max_depth: int = 1000

    @property
    def extract_model(self) -> str:
        return self.llm_extract_model or self.llm_model

    @property
    def judge_model(self) -> str:
        return self.llm_judge_model or self.llm_model

    @property
    def jev_effective_model(self) -> str:
        return self.jev_model or self.llm_judge_model or self.llm_model

    @property
    def llm_enabled(self) -> bool:
        return (
            self.llm_provider == "openai_compatible"
            and bool(self.llm_api_key)
            and bool(self.llm_model)
        )

    @property
    def embedding_enabled(self) -> bool:
        return self.embedding_provider == "openai_compatible" and (
            bool(self.embedding_api_key) or bool(self.embedding_base_url)
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
