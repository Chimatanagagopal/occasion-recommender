"""Normalized product model for catalog and recommendation data."""

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class Product(BaseModel):
    """Validated, normalized representation of a product payload."""

    product_id: str | int | None = None
    vendor_id: str | int | None = None
    vendor_category: str | int | None = None
    vendor_category_desc: str | None = None
    title: str = ""
    description: str = ""
    files: list[str] = Field(default_factory=list)
    brand: str | None = None
    price: float | None = None
    discount_percentage: float | None = Field(
        default=None,
        validation_alias=AliasChoices("discount_percentage", "discountPercentage"),
    )
    stock: int | None = None
    status: str | None = None
    is_approved: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("is_approved", "isApproved"),
    )
    searchable_text: str = Field(default="", exclude=True)
    low_quality: bool = Field(default=False, exclude=True)
    quality_flags: list[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="ignore")
