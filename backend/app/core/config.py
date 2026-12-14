"""Environment-backed application settings."""

from functools import lru_cache
import os
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)


class Settings(BaseSettings):
    """Typed configuration loaded from environment variables."""

    app_name: str = "Occasion-Based Product Recommendation System"
    app_env: str = "development"
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000
    app_version: str = "1.0.0"
    frontend_dist_path: str | None = None
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    catalog_path: str = "data/products.json"
    category_labels_path: str = "data/category_labels.json"
    occasions_path: str = "data/occasions.json"
    occasion_fuzzy_cutoff: float = Field(default=0.82, ge=0.0, le=1.0)
    recommender_backend: Literal["placeholder", "bm25", "dense", "hybrid"] = "hybrid"
    bm25_k1: float = Field(default=1.5, ge=0.0)
    bm25_b: float = Field(default=0.75, ge=0.0, le=1.0)
    title_weight: int = Field(default=3, ge=1)
    category_weight: int = Field(default=2, ge=1)
    generic_terms: list[str] = [
        "gift",
        "gifts",
        "celebration",
        "celebrate",
        "luxury",
        "special",
        "premium",
        "perfect",
        "thoughtful",
        "elegant",
        "beautiful",
        "curated",
    ]
    candidate_pool: int = Field(default=30, ge=1)
    dense_floor: float = Field(default=0.20, ge=0.0, le=1.0)
    dense_ceil: float = Field(default=0.70, ge=0.0, le=1.0)
    auto_category_cap: float = Field(default=0.6, ge=0.0, le=1.0)
    w_dense: float = Field(default=0.35, ge=0.0)
    w_lex: float = Field(default=0.05, ge=0.0)
    w_category: float = Field(default=0.30, ge=0.0)
    w_title: float = Field(default=0.15, ge=0.0)
    conflict_penalty: float = Field(default=0.35, ge=0.0, le=1.0)
    named_other_penalty: float = Field(default=0.6, ge=0.0, le=1.0)
    low_quality_penalty: float = Field(default=0.9, ge=0.0, le=1.0)
    out_of_stock_penalty: float = Field(default=0.7, ge=0.0, le=1.0)
    unknown_min_similarity: float = Field(default=0.35, ge=-1.0, le=1.0)
    min_final_score: float = Field(default=0.25, ge=0.0, le=1.0)
    mmr_lambda: float = Field(default=0.10, ge=0.0, le=1.0)
    category_repeat_penalty: float = Field(default=0.08, ge=0.0, le=1.0)
    strength_strong: float = Field(default=0.55, ge=0.0, le=1.0)
    strength_good: float = Field(default=0.35, ge=0.0, le=1.0)
    recommend_rate_limit_per_minute: int = Field(default=30, ge=1)
    required_product_status: str = "ACTIVE"
    require_approved_products: bool = True
    min_title_length: int = 3
    min_description_length: int = 15
    placeholder_description_phrases: list[str] = [
        "description",
        "test",
        "created by",
        "good quailty",
    ]
    min_description_vowel_ratio: float = 0.2
    min_product_price: float = 1.0
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = Field(default=384, ge=1)
    embedding_batch_size: int = Field(default=32, ge=1)
    embedding_cache_size: int = Field(default=128, ge=1)
    embedding_cache_dir: str = ".cache/embeddings"
    vector_backend: Literal["faiss", "pinecone"] = "faiss"
    dense_min_similarity: float = Field(default=0.25, ge=0.0, le=1.0)
    occasion_semantic_threshold: float = Field(default=0.40, ge=0.0, le=1.0)
    pinecone_api_key: str = Field(default="", repr=False, exclude=True)
    pinecone_index: str = "occasion-products"
    pinecone_namespace: str = "products"
    pinecone_cloud: str = "aws"
    pinecone_region: str = "us-east-1"
    pinecone_ready_timeout_seconds: float = Field(default=120.0, gt=0.0)

    @model_validator(mode="after")
    def validate_dense_similarity_range(self) -> "Settings":
        """Require a non-empty interval for dense similarity scaling."""
        if self.dense_ceil <= self.dense_floor:
            raise ValueError("DENSE_CEIL must be greater than DENSE_FLOOR")
        return self

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Skip dotenv files in tests while preserving normal runtime sources."""
        if os.getenv("OCCASION_RECOMMENDER_TESTING") == "1":
            return init_settings, env_settings, file_secret_settings
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
        )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
