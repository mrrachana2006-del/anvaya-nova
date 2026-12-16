"""Schemas for value-added product-to-industry category mappings.

The mapping layer connects the qualitative product catalogues in
``data/reference/value_addition/crop_*.json`` to the existing controlled
``IndustryCategory`` enum. Processing categories, non-processing channel
categories, unsupported industry categories, and original B2B buyer categories
are kept distinct on purpose.
"""
from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from backend.app.database.domain.enums import IndustryCategory
from backend.app.schemas.common import ProvenanceType, VerificationStatus

INDUSTRY_CATEGORY_VALUES: tuple[str, ...] = tuple(c.value for c in IndustryCategory)
CHANNEL_INDUSTRY_CATEGORIES: tuple[str, ...] = ("wholesale_buyer", "retail_buyer")
PROCESSING_INDUSTRY_CATEGORIES: tuple[str, ...] = tuple(
    value for value in INDUSTRY_CATEGORY_VALUES if value not in CHANNEL_INDUSTRY_CATEGORIES
)

MappingStatus = Literal["MAPPED", "PARTIALLY_MAPPED", "UNMAPPED"]
BuyerRole = Literal[
    "processor_or_manufacturer",
    "procurement_buyer",
    "institutional_buyer",
    "wholesaler_distributor",
    "exporter",
    "foodservice_buyer",
    "industrial_buyer",
]


def _require_unique(values: List[str], field_name: str) -> List[str]:
    if len(values) != len(set(values)):
        raise ValueError(f"{field_name} must not contain duplicates.")
    return values


class UnsupportedCategoryRegistryEntry(BaseModel):
    """A category gap or investigated category recorded for future review."""

    label: str = Field(min_length=1)
    status: Literal["UNSUPPORTED_ENUM", "INVESTIGATED_NOT_EVIDENCED"]
    review_status: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    catalogue_evidence: List[str] = []

    @model_validator(mode="after")
    def _validate_evidence(self) -> "UnsupportedCategoryRegistryEntry":
        if self.status == "UNSUPPORTED_ENUM" and not self.catalogue_evidence:
            raise ValueError("UNSUPPORTED_ENUM registry entries require catalogue evidence.")
        if self.status == "INVESTIGATED_NOT_EVIDENCED" and self.catalogue_evidence:
            raise ValueError(
                "INVESTIGATED_NOT_EVIDENCED entries must not claim catalogue evidence."
            )
        return self


class BuyerCategoryRoleDefinition(BaseModel):
    """Role classification for an original catalogue B2B buyer category."""

    role: BuyerRole
    is_processing_role: bool
    enum_equivalent: Optional[str] = None
    unsupported_category: Optional[str] = None

    @field_validator("enum_equivalent")
    @classmethod
    def _validate_enum_equivalent(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value not in INDUSTRY_CATEGORY_VALUES:
            raise ValueError(
                f"Unknown IndustryCategory enum equivalent '{value}'. "
                f"Allowed: {', '.join(INDUSTRY_CATEGORY_VALUES)}."
            )
        return value

    @model_validator(mode="after")
    def _validate_role_consistency(self) -> "BuyerCategoryRoleDefinition":
        if self.is_processing_role:
            if self.enum_equivalent is not None and self.enum_equivalent not in PROCESSING_INDUSTRY_CATEGORIES:
                raise ValueError(
                    "A processing buyer role may only map to a processing IndustryCategory."
                )
        else:
            if self.enum_equivalent is not None and self.enum_equivalent not in CHANNEL_INDUSTRY_CATEGORIES:
                raise ValueError(
                    "A non-processing buyer role may only map to a channel IndustryCategory."
                )
        return self


class UnsupportedIndustryCategory(BaseModel):
    """An industry category missing from the controlled enum, kept for review."""

    category: str = Field(min_length=1)
    label: str = Field(min_length=1)
    evidence_buyer_categories: List[str] = Field(min_length=1)
    reason: str = Field(min_length=1)

    @field_validator("evidence_buyer_categories")
    @classmethod
    def _validate_evidence(cls, value: List[str]) -> List[str]:
        return _require_unique(value, "evidence_buyer_categories")


class ProductIndustryMapping(BaseModel):
    """Mapping for one authoritative value-added product."""

    crop_id: str
    crop_name: str
    product_id: str
    product_name: str
    product_category: str
    industry_categories: List[str] = []
    channel_industry_categories: List[str] = []
    original_b2b_buyer_categories: List[str] = Field(min_length=1)
    buyer_roles: List[BuyerRole] = []
    unsupported_industry_categories: List[UnsupportedIndustryCategory] = []
    mapping_reason: str = Field(min_length=1)
    mapping_status: MappingStatus
    verification_status: VerificationStatus
    provenance: ProvenanceType
    source_catalogue: str = Field(min_length=1)

    @field_validator("industry_categories")
    @classmethod
    def _validate_industry_categories(cls, value: List[str]) -> List[str]:
        _require_unique(value, "industry_categories")
        invalid = sorted(set(value) - set(PROCESSING_INDUSTRY_CATEGORIES))
        if invalid:
            raise ValueError(
                "industry_categories must use processing IndustryCategory values only; "
                f"invalid values: {', '.join(invalid)}."
            )
        return value

    @field_validator("channel_industry_categories")
    @classmethod
    def _validate_channel_categories(cls, value: List[str]) -> List[str]:
        _require_unique(value, "channel_industry_categories")
        invalid = sorted(set(value) - set(CHANNEL_INDUSTRY_CATEGORIES))
        if invalid:
            raise ValueError(
                "channel_industry_categories must use trade-channel IndustryCategory values only; "
                f"invalid values: {', '.join(invalid)}."
            )
        return value

    @field_validator("buyer_roles")
    @classmethod
    def _validate_buyer_roles(cls, value: List[BuyerRole]) -> List[BuyerRole]:
        if len(value) != len(set(value)):
            raise ValueError("buyer_roles must not contain duplicates.")
        return value

    @model_validator(mode="after")
    def _validate_mapping_status(self) -> "ProductIndustryMapping":
        unsupported_keys = [item.category for item in self.unsupported_industry_categories]
        if len(unsupported_keys) != len(set(unsupported_keys)):
            raise ValueError("unsupported_industry_categories must not contain duplicate categories.")

        if self.mapping_status == "MAPPED":
            if not self.industry_categories or self.unsupported_industry_categories:
                raise ValueError(
                    "MAPPED requires at least one processing industry category and no unsupported categories."
                )
        elif self.mapping_status == "PARTIALLY_MAPPED":
            if not self.industry_categories or not self.unsupported_industry_categories:
                raise ValueError(
                    "PARTIALLY_MAPPED requires both supported and unsupported industry categories."
                )
        elif self.mapping_status == "UNMAPPED":
            if self.industry_categories or not self.unsupported_industry_categories:
                raise ValueError(
                    "UNMAPPED requires no supported industry category and at least one unsupported category."
                )
        return self


class ProductIndustryMappingSet(BaseModel):
    """Top-level mapping reference dataset."""

    mapping_set_id: str
    version: str
    description: str
    verification_status: VerificationStatus
    provenance: ProvenanceType
    authoritative_catalogue_dir: str
    industry_category_enum_source: str
    created_at: str
    disclaimer: str
    buyer_category_roles: Dict[str, BuyerCategoryRoleDefinition]
    unsupported_category_registry: Dict[str, UnsupportedCategoryRegistryEntry]
    mappings: List[ProductIndustryMapping]

    @model_validator(mode="after")
    def _validate_mapping_set(self) -> "ProductIndustryMappingSet":
        if not self.mappings:
            raise ValueError("mappings must not be empty.")

        seen_pairs: set[tuple[str, str]] = set()
        seen_products: set[str] = set()

        for mapping in self.mappings:
            pair = (mapping.crop_id, mapping.product_id)
            if pair in seen_pairs:
                raise ValueError(f"Duplicate mapping for {pair}.")
            if mapping.product_id in seen_products:
                raise ValueError(f"Duplicate product mapping for product_id '{mapping.product_id}'.")
            seen_pairs.add(pair)
            seen_products.add(mapping.product_id)

            expected_roles: List[str] = []
            expected_channels: List[str] = []
            expected_unsupported: Dict[str, List[str]] = {}

            for buyer_category in mapping.original_b2b_buyer_categories:
                definition = self.buyer_category_roles.get(buyer_category)
                if definition is None:
                    raise ValueError(
                        f"Buyer category '{buyer_category}' for product '{mapping.product_id}' "
                        "is missing from buyer_category_roles."
                    )
                if definition.role not in expected_roles:
                    expected_roles.append(definition.role)
                if (
                    not definition.is_processing_role
                    and definition.enum_equivalent in CHANNEL_INDUSTRY_CATEGORIES
                    and definition.enum_equivalent not in expected_channels
                ):
                    expected_channels.append(definition.enum_equivalent)
                if definition.unsupported_category:
                    expected_unsupported.setdefault(definition.unsupported_category, []).append(
                        buyer_category
                    )

            if mapping.buyer_roles != expected_roles:
                raise ValueError(
                    f"buyer_roles for product '{mapping.product_id}' do not match buyer_category_roles."
                )
            if mapping.channel_industry_categories != expected_channels:
                raise ValueError(
                    f"channel_industry_categories for product '{mapping.product_id}' do not match buyer_category_roles."
                )

            actual_unsupported = {
                item.category: item.evidence_buyer_categories
                for item in mapping.unsupported_industry_categories
            }
            if set(actual_unsupported) != set(expected_unsupported):
                raise ValueError(
                    f"unsupported_industry_categories for product '{mapping.product_id}' do not match buyer_category_roles."
                )
            for item in mapping.unsupported_industry_categories:
                registry_entry = self.unsupported_category_registry.get(item.category)
                if registry_entry is None:
                    raise ValueError(
                        f"Unsupported category '{item.category}' is missing from unsupported_category_registry."
                    )
                if registry_entry.status != "UNSUPPORTED_ENUM":
                    raise ValueError(
                        f"Unsupported category '{item.category}' is not registered as UNSUPPORTED_ENUM."
                    )
                if item.label != registry_entry.label:
                    raise ValueError(
                        f"Unsupported category '{item.category}' label does not match the registry."
                    )
                if item.evidence_buyer_categories != expected_unsupported[item.category]:
                    raise ValueError(
                        f"Unsupported category '{item.category}' evidence does not match original buyer categories."
                    )

        for key, registry_entry in self.unsupported_category_registry.items():
            if registry_entry.status == "UNSUPPORTED_ENUM" and not registry_entry.catalogue_evidence:
                raise ValueError(f"Registry entry '{key}' is missing catalogue evidence.")
        return self


class ProductIndustryMappingSummary(BaseModel):
    crop_count: int
    product_count: int
    mapped_count: int
    partially_mapped_count: int
    unmapped_count: int
    unsupported_categories_used: List[str] = []
    unsupported_categories_registered: List[str] = []
    investigated_categories_not_evidenced: List[str] = []


class ProductIndustryMappingIndexResponse(BaseModel):
    mapping_set_id: str
    version: str
    description: str
    verification_status: VerificationStatus
    provenance: ProvenanceType
    authoritative_catalogue_dir: str
    industry_category_enum_source: str
    created_at: str
    disclaimer: str
    summary: ProductIndustryMappingSummary
    unsupported_category_registry: Dict[str, UnsupportedCategoryRegistryEntry]
    mappings: List[ProductIndustryMapping]


class CropProductIndustryMappingResponse(BaseModel):
    crop_id: str
    crop_name: str
    product_count: int
    mapping_status_counts: Dict[str, int]
    verification_status: VerificationStatus
    provenance: ProvenanceType
    disclaimer: str
    mappings: List[ProductIndustryMapping]
