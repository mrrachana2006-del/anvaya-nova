"""Read-only service for crop-specific value-added product-to-industry mappings."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import List, Optional

from backend.app.config import settings
from backend.app.schemas.product_industry_mapping import (
    CropProductIndustryMappingResponse,
    ProductIndustryMapping,
    ProductIndustryMappingIndexResponse,
    ProductIndustryMappingSet,
    ProductIndustryMappingSummary,
)

MAPPING_FILENAME = "product_industry_mapping.json"


class ProductIndustryMappingService:
    """Loads and validates the qualitative mapping reference dataset."""

    @classmethod
    def _catalogue_dir(cls) -> Path:
        return settings.DATA_DIR / "reference" / "value_addition"

    @classmethod
    def _mapping_path(cls) -> Path:
        return cls._catalogue_dir() / MAPPING_FILENAME

    @classmethod
    def _normalize_crop_id(cls, crop_id: str) -> str:
        cid = crop_id.lower().strip()
        if not cid.startswith("crop_"):
            cid = f"crop_{cid}"
        return cid

    @classmethod
    def get_mapping_set(cls) -> ProductIndustryMappingSet:
        path = cls._mapping_path()
        if not path.is_file():
            raise FileNotFoundError(f"Product-to-industry mapping file not found: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        return ProductIndustryMappingSet(**data)

    @classmethod
    def list_crop_ids(cls) -> List[str]:
        return sorted(p.stem for p in cls._catalogue_dir().glob("crop_*.json"))

    @classmethod
    def list_mappings(cls, crop_id: Optional[str] = None) -> List[ProductIndustryMapping]:
        mappings = cls.get_mapping_set().mappings
        if crop_id is None:
            return list(mappings)
        norm_id = cls._normalize_crop_id(crop_id)
        return [mapping for mapping in mappings if mapping.crop_id == norm_id]

    @classmethod
    def get_mapping_for_crop(cls, crop_id: str) -> Optional[List[ProductIndustryMapping]]:
        mappings = cls.list_mappings(crop_id)
        return mappings or None

    @classmethod
    def get_mapping_for_product(cls, product_id: str) -> Optional[ProductIndustryMapping]:
        key = product_id.strip().lower()
        for mapping in cls.get_mapping_set().mappings:
            if mapping.product_id == key:
                return mapping
        return None

    @staticmethod
    def _summary(mapping_set: ProductIndustryMappingSet) -> ProductIndustryMappingSummary:
        counts = Counter(mapping.mapping_status for mapping in mapping_set.mappings)
        used_unsupported = sorted(
            {
                item.category
                for mapping in mapping_set.mappings
                for item in mapping.unsupported_industry_categories
            }
        )
        registered = sorted(
            key
            for key, entry in mapping_set.unsupported_category_registry.items()
            if entry.status == "UNSUPPORTED_ENUM"
        )
        investigated = sorted(
            key
            for key, entry in mapping_set.unsupported_category_registry.items()
            if entry.status == "INVESTIGATED_NOT_EVIDENCED"
        )
        return ProductIndustryMappingSummary(
            crop_count=len({mapping.crop_id for mapping in mapping_set.mappings}),
            product_count=len(mapping_set.mappings),
            mapped_count=counts.get("MAPPED", 0),
            partially_mapped_count=counts.get("PARTIALLY_MAPPED", 0),
            unmapped_count=counts.get("UNMAPPED", 0),
            unsupported_categories_used=used_unsupported,
            unsupported_categories_registered=registered,
            investigated_categories_not_evidenced=investigated,
        )

    @classmethod
    def get_index(cls) -> ProductIndustryMappingIndexResponse:
        mapping_set = cls.get_mapping_set()
        return ProductIndustryMappingIndexResponse(
            mapping_set_id=mapping_set.mapping_set_id,
            version=mapping_set.version,
            description=mapping_set.description,
            verification_status=mapping_set.verification_status,
            provenance=mapping_set.provenance,
            authoritative_catalogue_dir=mapping_set.authoritative_catalogue_dir,
            industry_category_enum_source=mapping_set.industry_category_enum_source,
            created_at=mapping_set.created_at,
            disclaimer=mapping_set.disclaimer,
            summary=cls._summary(mapping_set),
            unsupported_category_registry=mapping_set.unsupported_category_registry,
            mappings=mapping_set.mappings,
        )

    @classmethod
    def get_crop_index(cls, crop_id: str) -> Optional[CropProductIndustryMappingResponse]:
        mapping_set = cls.get_mapping_set()
        norm_id = cls._normalize_crop_id(crop_id)
        mappings = [mapping for mapping in mapping_set.mappings if mapping.crop_id == norm_id]
        if not mappings:
            return None
        counts = Counter(mapping.mapping_status for mapping in mappings)
        return CropProductIndustryMappingResponse(
            crop_id=norm_id,
            crop_name=mappings[0].crop_name,
            product_count=len(mappings),
            mapping_status_counts={
                "MAPPED": counts.get("MAPPED", 0),
                "PARTIALLY_MAPPED": counts.get("PARTIALLY_MAPPED", 0),
                "UNMAPPED": counts.get("UNMAPPED", 0),
            },
            verification_status=mapping_set.verification_status,
            provenance=mapping_set.provenance,
            disclaimer=mapping_set.disclaimer,
            mappings=mappings,
        )

    @classmethod
    def validate_against_catalogues(
        cls, mapping_set: Optional[ProductIndustryMappingSet] = None
    ) -> List[str]:
        """Return consistency errors between the mapping file and the 11 catalogues.

        An empty list means every mapping matches an authoritative catalogue
        product, no catalogue product is missing, and names, categories,
        original B2B buyer categories, verification status and provenance are
        preserved exactly.
        """
        mapping_set = mapping_set or cls.get_mapping_set()
        errors: List[str] = []

        catalogue_by_pair: dict[tuple[str, str], tuple[dict, str]] = {}
        catalogue_dir = cls._catalogue_dir()
        for path in sorted(catalogue_dir.glob("crop_*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            crop_id = data.get("crop_id", "")
            relative_path = path.relative_to(settings.BASE_DIR).as_posix()
            crop_name = data.get("crop_name")
            for product in data.get("products", []):
                pair = (crop_id, product.get("product_id", ""))
                if pair in catalogue_by_pair:
                    errors.append(f"Duplicate catalogue product key {pair}.")
                catalogue_by_pair[pair] = ({"crop_name": crop_name, **product}, relative_path)

        mapping_by_pair: dict[tuple[str, str], ProductIndustryMapping] = {}
        for mapping in mapping_set.mappings:
            pair = (mapping.crop_id, mapping.product_id)
            if pair in mapping_by_pair:
                errors.append(f"Duplicate mapping key {pair}.")
            mapping_by_pair[pair] = mapping

        for pair in sorted(set(catalogue_by_pair) - set(mapping_by_pair)):
            errors.append(f"Missing mapping for catalogue product {pair}.")
        for pair in sorted(set(mapping_by_pair) - set(catalogue_by_pair)):
            errors.append(f"Mapping has no matching catalogue product {pair}.")

        for pair in sorted(set(catalogue_by_pair) & set(mapping_by_pair)):
            product, relative_path = catalogue_by_pair[pair]
            mapping = mapping_by_pair[pair]
            expected = {
                "crop_name": product.get("crop_name"),
                "product_name": product.get("product_name"),
                "product_category": product.get("product_category"),
                "original_b2b_buyer_categories": product.get("b2b_buyer_categories"),
                "verification_status": product.get("verification_status"),
                "provenance": product.get("provenance_type"),
                "source_catalogue": relative_path,
            }
            actual = {
                "crop_name": mapping.crop_name,
                "product_name": mapping.product_name,
                "product_category": mapping.product_category,
                "original_b2b_buyer_categories": mapping.original_b2b_buyer_categories,
                "verification_status": mapping.verification_status,
                "provenance": mapping.provenance,
                "source_catalogue": mapping.source_catalogue,
            }
            for field, expected_value in expected.items():
                if actual[field] != expected_value:
                    errors.append(
                        f"{pair} field '{field}' mismatch: expected {expected_value!r}, "
                        f"got {actual[field]!r}."
                    )
        return errors
