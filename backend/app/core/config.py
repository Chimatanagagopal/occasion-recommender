"""Environment-backed application settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed configuration loaded from environment variables."""

    app_name: str = "Occasion-Based Product Recommendation System"
    app_env: str = "development"
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000
    app_version: str = "1.0.0"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    catalog_path: str = "data/products.json"
    category_labels_path: str = "data/category_labels.json"
    occasions_path: str = "data/occasions.json"
    occasion_fuzzy_cutoff: float = Field(default=0.82, ge=0.0, le=1.0)
    recommender_backend: Literal["placeholder", "bm25", "dense"] = "bm25"
    bm25_k1: float = Field(default=1.5, ge=0.0)
    bm25_b: float = Field(default=0.75, ge=0.0, le=1.0)
    title_weight: int = Field(default=3, ge=1)
    category_weight: int = Field(default=2, ge=1)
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
