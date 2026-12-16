"""Dedicated read-only product discovery service (Stage 2.2).

Product discovery reuses the accepted Phase 1 product-to-industry mapping
service and data. It returns only industries that satisfy every eligibility
rule:

* active;
* VERIFIED;
* non-demonstration;
* in one of the product's mapped processing industry categories; and
* supported by validated product-scoped evidence: either a documented product
  capability or a current published product-specific procurement requirement.

Raw-crop procurement requirements never qualify an industry for product
discovery. The current database schema has no documented product-capability
records and no product_id link on IndustryRequirement, so the production
evidence provider returns no evidence and discovery honestly returns an empty
result list rather than inferring capability from free text, supported
commodities, category mapping alone, or raw-crop requirements.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from backend.app.database.domain.enums import (
    DataOrigin,
    IndustryCategory,
    VerificationStatus,
)
from backend.app.database.domain.identity import Industry
from backend.app.schemas.product_discovery import (
    ProductDiscoveryFiltersApplied,
    ProductDiscoveryItem,
    ProductDiscoveryRequest,
    ProductDiscoveryResponse,
    ProductEligibilityEvidence,
)
from backend.app.schemas.product_industry_mapping import ProductIndustryMapping
from backend.app.services.product_industry_mapping_service import (
    ProductIndustryMappingService,
)

_PRODUCT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_CROP_ID_RE = re.compile(r"^(?:crop_)?[a-z0-9][a-z0-9_-]{0,63}$")
_INDUSTRY_CATEGORY_VALUES = {category.value for category in IndustryCategory}

DISCLAIMER = (
    "Product discovery uses the qualitative Phase 1 product-to-industry mapping "
    "as category guidance only. An industry is returned only when it is active, "
    "VERIFIED, non-demonstration, in a mapped processing category, and supported "
    "by validated product-scoped eligibility evidence. Mapping status and "
    "provenance are reported as stored. Discovery is not a guarantee of "
    "procurement, price, capacity, availability or purchase, and raw-crop "
    "procurement requirements are never used to qualify an industry."
)

ELIGIBILITY_RULES: List[str] = [
    "The industry must be active.",
    "The industry must have verification status VERIFIED.",
    "The industry must not be a demonstration record.",
    "The industry category must be one of the product's mapped processing industry categories.",
    "The industry must have a validated documented product capability or a current published product-specific procurement requirement for this product.",
    "Raw-crop procurement requirements never qualify an industry for product discovery.",
]

RAW_REQUIREMENT_EXPLANATION = (
    "Raw-crop procurement requirements never qualify an industry for product "
    "discovery and were excluded from eligibility."
)


class ProductDiscoveryInvalidError(ValueError):
    """Invalid product-discovered request input (product id, crop id or filter)."""

    def __init__(self, message: str, *, code: str = "invalid_product_discovery_request") -> None:
        super().__init__(message)
        self.code = code


class ProductDiscoveryNotFoundError(LookupError):
    """The requested product is not present in the Phase 1 mapping dataset."""


def _text(value) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


def _normalize_product_id(product_id: str) -> str:
    normalized = (product_id or "").strip().lower()
    if not normalized or len(normalized) > 64 or not _PRODUCT_ID_RE.fullmatch(normalized):
        raise ProductDiscoveryInvalidError(
            "Invalid product_id format. Use 1-64 lowercase letters, digits, hyphens or underscores.",
            code="invalid_product_id",
        )
    return normalized


def _normalize_crop_id(crop_id: str) -> str:
    raw = (crop_id or "").strip().lower()
    if not raw or len(raw) > 64 or not _CROP_ID_RE.fullmatch(raw):
        raise ProductDiscoveryInvalidError(
            "Invalid crop_id format. Use a known crop identifier such as crop_tomato.",
            code="invalid_crop",
        )
    normalized = raw if raw.startswith("crop_") else f"crop_{raw}"
    if len(normalized) > 64 or not _CROP_ID_RE.fullmatch(normalized):
        raise ProductDiscoveryInvalidError(
            "Invalid crop_id format. Use a known crop identifier such as crop_tomato.",
            code="invalid_crop",
        )
    return normalized


def _load_product_eligibility_evidence(
    db: Session, mapping: ProductIndustryMapping
) -> Dict[int, ProductEligibilityEvidence]:
    """Return validated product-scoped eligibility evidence for one mapping.

    Stage 2.2 intentionally returns no evidence. The current schema stores only
    raw-crop procurement requirements (``IndustryRequirement.crop_id``) and has
    no documented product-capability table or product_id link. Inferring
    product eligibility from category, free text, supported commodities or
    raw-crop requirements would invent unverified capabilities, so until a
    later authorized stage adds explicit product-scoped storage every
    discovery response honestly has zero eligible industries.
    """
    return {}


class ProductDiscoveryService:
    """Read-only product discovery with strict eligibility and honest empties."""

    @staticmethod
    def is_base_eligible(industry: Industry) -> bool:
        """Apply the non-negotiable industry gate before product evidence."""
        return bool(
            industry.is_active
            and _text(industry.verification) == VerificationStatus.VERIFIED.value
            and _text(industry.data_origin) != DataOrigin.DEMONSTRATION.value
        )

    @classmethod
    def resolve_mapping(
        cls, product_id: str, crop_id: Optional[str] = None
    ) -> Tuple[ProductIndustryMapping, Optional[str]]:
        """Validate product and optional crop ids against Phase 1 mappings."""
        normalized_product_id = _normalize_product_id(product_id)
        mapping = ProductIndustryMappingService.get_mapping_for_product(normalized_product_id)
        if mapping is None:
            raise ProductDiscoveryNotFoundError(
                f"No product-to-industry mapping available for product '{product_id}'."
            )

        normalized_crop_id: Optional[str] = None
        if crop_id is not None:
            normalized_crop_id = _normalize_crop_id(crop_id)
            if ProductIndustryMappingService.get_mapping_for_crop(normalized_crop_id) is None:
                raise ProductDiscoveryInvalidError(
                    f"Unknown crop '{crop_id}' for Phase 1 product mappings.",
                    code="invalid_crop",
                )
            if mapping.crop_id != normalized_crop_id:
                raise ProductDiscoveryInvalidError(
                    f"Product '{mapping.product_id}' belongs to '{mapping.crop_id}', "
                    f"not '{normalized_crop_id}'.",
                    code="crop_product_mismatch",
                )
        return mapping, normalized_crop_id

    @staticmethod
    def _validate_category_filter(category: Optional[str]) -> None:
        if category is None:
            return
        if category not in _INDUSTRY_CATEGORY_VALUES:
            allowed = ", ".join(sorted(_INDUSTRY_CATEGORY_VALUES))
            raise ProductDiscoveryInvalidError(
                f"Unknown category filter '{category}'. Allowed: {allowed}.",
                code="invalid_category",
            )

    @staticmethod
    def _mapping_status_explanation(mapping: ProductIndustryMapping) -> str:
        mapped = ", ".join(mapping.industry_categories) or "none"
        unsupported = (
            ", ".join(item.category for item in mapping.unsupported_industry_categories)
            or "none"
        )
        if mapping.mapping_status == "MAPPED":
            return (
                f"Mapping status is MAPPED. Mapped processing industry categories: {mapped}. "
                f"Mapping reason: {mapping.mapping_reason}"
            )
        if mapping.mapping_status == "PARTIALLY_MAPPED":
            return (
                f"Mapping status is PARTIALLY_MAPPED. Supported mapped processing industry "
                f"categories: {mapped}. Unsupported categories kept separate and not eligible "
                f"for discovery: {unsupported}. Mapping reason: {mapping.mapping_reason}"
            )
        return (
            "Mapping status is UNMAPPED. No processing industry category is mapped for this "
            f"product. Unsupported categories recorded for review (not eligible for discovery): "
            f"{unsupported}. Mapping reason: {mapping.mapping_reason}"
        )

    @staticmethod
    def _load_base_candidates(
        db: Session, mapping: ProductIndustryMapping
    ) -> List[Industry]:
        """Load active, VERIFIED, non-demo industries in mapped categories only.

        Raw-crop requirements are not joined or inspected here.
        """
        category_values = [IndustryCategory(value) for value in mapping.industry_categories]
        if not category_values:
            return []
        query = (
            db.query(Industry)
            .filter(Industry.is_active.is_(True))
            .filter(Industry.verification == VerificationStatus.VERIFIED)
            .filter(Industry.data_origin != DataOrigin.DEMONSTRATION)
            .filter(Industry.category.in_(category_values))
            .order_by(Industry.id.asc())
        )
        return query.all()

    @classmethod
    def _evaluate_candidates(
        cls,
        candidates: Sequence[Industry],
        mapping: ProductIndustryMapping,
        evidence_by_industry: Dict[int, ProductEligibilityEvidence],
    ) -> List[ProductDiscoveryItem]:
        mapped_categories = set(mapping.industry_categories)
        items: List[ProductDiscoveryItem] = []
        for industry in candidates:
            if not cls.is_base_eligible(industry):
                continue
            industry_category = _text(industry.category)
            if industry_category not in mapped_categories:
                continue

            evidence = evidence_by_industry.get(industry.id)
            if isinstance(evidence, dict):
                try:
                    evidence = ProductEligibilityEvidence.model_validate(evidence)
                except Exception:
                    continue
            if not isinstance(evidence, ProductEligibilityEvidence):
                continue
            if evidence.industry_id != industry.id:
                continue
            if evidence.matched_category not in mapped_categories:
                continue
            if evidence.matched_category != industry_category:
                continue

            items.append(
                ProductDiscoveryItem(
                    industry_id=industry.id,
                    industry_name=industry.industry_name,
                    industry_category=industry_category,
                    description=industry.description,
                    city=industry.city,
                    state=industry.state,
                    district=industry.district,
                    eligibility_basis=evidence.basis,
                    matched_mapped_category=evidence.matched_category,
                    requirement_id=evidence.requirement_id,
                    explanation=evidence.explanation,
                    verification=_text(industry.verification),
                    data_origin=_text(industry.data_origin),
                    contact_available=bool(
                        industry.contact_phone or industry.contact_email
                    ),
                )
            )
        return items

    @staticmethod
    def _apply_filters(
        items: Sequence[ProductDiscoveryItem], request: ProductDiscoveryRequest
    ) -> List[ProductDiscoveryItem]:
        filtered = list(items)
        if request.state:
            needle = request.state.lower()
            filtered = [
                item for item in filtered if needle in (item.state or "").lower()
            ]
        if request.district:
            needle = request.district.lower()
            filtered = [
                item for item in filtered if needle in (item.district or "").lower()
            ]
        if request.category:
            filtered = [
                item for item in filtered if item.industry_category == request.category
            ]
        if request.search:
            needle = request.search.lower()
            filtered = [
                item for item in filtered if needle in (item.industry_name or "").lower()
            ]
        return filtered

    @staticmethod
    def _sort_items(
        items: Sequence[ProductDiscoveryItem], sort_by: str
    ) -> List[ProductDiscoveryItem]:
        key_functions = {
            "industry_name": lambda item: (
                (item.industry_name or "").lower(),
                item.industry_id,
            ),
            "state": lambda item: (
                (item.state or "").lower(),
                (item.industry_name or "").lower(),
                item.industry_id,
            ),
            "district": lambda item: (
                (item.district or "").lower(),
                (item.industry_name or "").lower(),
                item.industry_id,
            ),
            "category": lambda item: (
                item.industry_category,
                (item.industry_name or "").lower(),
                item.industry_id,
            ),
        }
        key_function = key_functions.get(sort_by, key_functions["industry_name"])
        return sorted(items, key=key_function)

    @classmethod
    def discover(
        cls,
        db: Session,
        product_id: str,
        request: ProductDiscoveryRequest,
    ) -> ProductDiscoveryResponse:
        mapping, normalized_crop_filter = cls.resolve_mapping(
            product_id, request.crop_id
        )
        cls._validate_category_filter(request.category)
        mapping_set = ProductIndustryMappingService.get_mapping_set()

        explanations: List[str] = [cls._mapping_status_explanation(mapping)]
        explanations.append(
            "The Phase 1 mapping is qualitative "
            f"(verification_status={mapping.verification_status}, "
            f"provenance={mapping.provenance}) and does not by itself prove any "
            "industry's product capability or procurement requirement."
        )

        eligible_items: List[ProductDiscoveryItem] = []
        if mapping.industry_categories:
            candidates = cls._load_base_candidates(db, mapping)
            evidence_by_industry = _load_product_eligibility_evidence(db, mapping)
            eligible_items = cls._evaluate_candidates(
                candidates, mapping, evidence_by_industry
            )

        filtered_items = cls._apply_filters(eligible_items, request)
        sorted_items = cls._sort_items(filtered_items, request.sort_by)
        total = len(sorted_items)
        offset = (request.page - 1) * request.page_size
        page_items = sorted_items[offset : offset + request.page_size]

        eligible_total = len(eligible_items)
        if not mapping.industry_categories:
            explanations.append(
                "No eligible industries are returned because this product has no "
                "mapped processing industry categories."
            )
        elif eligible_total == 0:
            explanations.append(
                "No eligible verified industry currently exists for this product. "
                "An industry must be active, VERIFIED, non-demo, in a mapped processing "
                "industry category, and supported by a validated documented product "
                "capability or a current published product-specific procurement "
                "requirement for this product."
            )
        elif total == 0:
            explanations.append(
                f"{eligible_total} eligible verified industry(ies) exist for this "
                "product, but none match the applied filters."
            )
        else:
            explanations.append(
                f"Returning page {request.page} with {len(page_items)} of {total} "
                "eligible verified industry(ies) matching the applied filters "
                f"({eligible_total} eligible in total before filters)."
            )
        explanations.append(RAW_REQUIREMENT_EXPLANATION)

        return ProductDiscoveryResponse(
            product_id=mapping.product_id,
            product_name=mapping.product_name,
            product_category=mapping.product_category,
            crop_id=mapping.crop_id,
            crop_name=mapping.crop_name,
            mapping_status=mapping.mapping_status,
            mapping_reason=mapping.mapping_reason,
            mapping_set_id=mapping_set.mapping_set_id,
            mapping_source_catalogue=mapping.source_catalogue,
            mapping_verification_status=mapping.verification_status,
            mapping_provenance=mapping.provenance,
            mapped_industry_categories=list(mapping.industry_categories),
            channel_industry_categories=list(mapping.channel_industry_categories),
            unsupported_industry_categories=list(mapping.unsupported_industry_categories),
            original_b2b_buyer_categories=list(mapping.original_b2b_buyer_categories),
            explanations=explanations,
            eligibility_rules=list(ELIGIBILITY_RULES),
            raw_crop_requirements_used_for_eligibility=False,
            filters=ProductDiscoveryFiltersApplied(
                crop_id=normalized_crop_filter,
                state=request.state,
                district=request.district,
                category=request.category,
                search=request.search,
                sort_by=request.sort_by,
            ),
            total=total,
            page=request.page,
            page_size=request.page_size,
            items=page_items,
            disclaimer=DISCLAIMER,
        )
