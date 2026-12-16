"""Phase 1 — crop-specific value-added product-to-industry mapping tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.database.domain.enums import IndustryCategory
from backend.app.schemas.product_industry_mapping import (
    CHANNEL_INDUSTRY_CATEGORIES,
    INDUSTRY_CATEGORY_VALUES,
    PROCESSING_INDUSTRY_CATEGORIES,
)
from backend.app.services.product_industry_mapping_service import ProductIndustryMappingService

CROPS = [
    "crop_wheat", "crop_rice", "crop_maize", "crop_ragi", "crop_tomato",
    "crop_potato", "crop_onion", "crop_ginger", "crop_mango", "crop_banana",
    "crop_apple",
]
TOTAL_PRODUCTS = 49
CATALOGUE_DIR = Path(__file__).resolve().parents[2] / "data" / "reference" / "value_addition"

EXPECTED_INDUSTRY_CATEGORIES = {
    "wheat_flour": ["flour_mill"],
    "semolina_suji": ["flour_mill"],
    "wheat_bran": ["flour_mill"],
    "pasta": ["food_processing"],
    "bakery_products": ["food_processing"],
    "rice_flour": ["rice_mill"],
    "flattened_rice_poha": ["food_processing"],
    "puffed_rice_murmura": ["food_processing"],
    "rice_bran_products": ["oil_processing"],
    "corn_flour": ["flour_mill"],
    "maize_starch": ["food_processing"],
    "corn_grits": ["flour_mill"],
    "animal_feed": [],
    "ragi_flour": ["flour_mill"],
    "ragi_malt": ["food_processing"],
    "ragi_biscuits": ["food_processing"],
    "ready-to-cook_mixes": ["food_processing"],
    "tomato_puree": ["pulp_and_puree"],
    "tomato_paste": ["vegetable_processing"],
    "tomato_ketchup": ["food_processing"],
    "dried_tomato": ["dehydration"],
    "potato_chips": ["food_processing"],
    "potato_flakes": ["dehydration"],
    "potato_starch": ["food_processing"],
    "frozen_potato_products": ["vegetable_processing"],
    "onion_powder": ["dehydration"],
    "onion_flakes": ["dehydration"],
    "onion_paste": ["vegetable_processing"],
    "dehydrated_onion": ["dehydration"],
    "ginger_powder": ["dehydration"],
    "ginger_paste": ["food_processing"],
    "ginger_pickle": ["food_processing"],
    "ginger_candy": ["food_processing"],
    "dried_ginger": ["dehydration"],
    "tea_mix": ["food_processing"],
    "mango_pulp": ["pulp_and_puree"],
    "mango_juice": ["fruit_processing"],
    "mango_pickle": ["food_processing"],
    "dried_mango": ["dehydration"],
    "mango_jam": ["fruit_processing"],
    "banana_chips": ["food_processing"],
    "banana_flour": ["food_processing"],
    "banana_puree": ["pulp_and_puree"],
    "dried_banana": ["dehydration"],
    "apple_juice": ["fruit_processing"],
    "dried_apple": ["dehydration"],
    "apple_jam": ["fruit_processing"],
    "apple_puree": ["pulp_and_puree"],
    "cider_where_legally_applicable": ["fruit_processing", "food_processing"],
}

EXPECTED_UNSUPPORTED = {
    "wheat_bran": ["animal_feed"],
    "rice_bran_products": ["animal_feed"],
    "maize_starch": ["pharmaceutical", "textile"],
    "animal_feed": ["animal_feed"],
    "potato_starch": ["paper_industry"],
    "onion_powder": ["spice_processing"],
    "ginger_powder": ["spice_processing"],
    "dried_ginger": ["spice_processing"],
}
EXPECTED_PARTIAL = {
    "wheat_bran", "rice_bran_products", "maize_starch", "potato_starch",
    "onion_powder", "ginger_powder", "dried_ginger",
}
EXPECTED_UNMAPPED = {"animal_feed"}
PROPOSED_MAPPING_EXAMPLES = {
    "tomato_puree": "pulp_and_puree",
    "tomato_paste": "vegetable_processing",
    "tomato_ketchup": "food_processing",
    "dried_tomato": "dehydration",
    "wheat_flour": "flour_mill",
    "pasta": "food_processing",
    "rice_flour": "rice_mill",
    "rice_bran_products": "oil_processing",
    "maize_starch": "food_processing",
    "ragi_biscuits": "food_processing",
    "potato_chips": "food_processing",
    "onion_powder": "dehydration",
    "ginger_powder": "dehydration",
    "mango_pulp": "pulp_and_puree",
    "banana_chips": "food_processing",
    "apple_juice": "fruit_processing",
}


def _load_catalogues() -> dict[str, dict]:
    out = {}
    for path in sorted(CATALOGUE_DIR.glob("crop_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        out[data["crop_id"]] = {
            "path": path,
            "relative_path": path.relative_to(CATALOGUE_DIR.parents[2]).as_posix(),
            "data": data,
            "products": {p["product_id"]: p for p in data["products"]},
        }
    return out


@pytest.fixture(scope="module")
def catalogues():
    return _load_catalogues()


@pytest.fixture(scope="module")
def mapping_set():
    return ProductIndustryMappingService.get_mapping_set()


@pytest.fixture(scope="module")
def mappings_by_product(mapping_set):
    return {mapping.product_id: mapping for mapping in mapping_set.mappings}


# 1. All 11 crop catalogues are covered.
def test_all_eleven_crop_catalogues_covered(mapping_set, catalogues):
    assert set(catalogues) == set(CROPS)
    assert len(catalogues) == 11
    assert set(ProductIndustryMappingService.list_crop_ids()) == set(CROPS)
    assert len(mapping_set.mappings) == TOTAL_PRODUCTS
    assert {mapping.crop_id for mapping in mapping_set.mappings} == set(CROPS)
    for crop_id, catalogue in catalogues.items():
        crop_mappings = ProductIndustryMappingService.get_mapping_for_crop(crop_id)
        assert crop_mappings is not None
        assert len(crop_mappings) == len(catalogue["products"]), crop_id
    index = ProductIndustryMappingService.get_index()
    assert index.summary.crop_count == 11
    assert index.summary.product_count == 49


# 2. All 49 products are mapped or explicitly reported as unmapped.
def test_all_49_products_mapped_or_explicitly_unmapped(mapping_set, mappings_by_product):
    assert len(mapping_set.mappings) == 49
    assert len(mappings_by_product) == 49
    assert set(mappings_by_product) == set(EXPECTED_INDUSTRY_CATEGORIES)

    statuses = {mapping.product_id: mapping.mapping_status for mapping in mapping_set.mappings}
    assert {pid for pid, status in statuses.items() if status == "UNMAPPED"} == EXPECTED_UNMAPPED
    assert {pid for pid, status in statuses.items() if status == "PARTIALLY_MAPPED"} == EXPECTED_PARTIAL
    assert sum(1 for status in statuses.values() if status == "MAPPED") == 41

    for mapping in mapping_set.mappings:
        if mapping.mapping_status == "MAPPED":
            assert mapping.industry_categories
            assert not mapping.unsupported_industry_categories
        elif mapping.mapping_status == "PARTIALLY_MAPPED":
            assert mapping.industry_categories
            assert mapping.unsupported_industry_categories
        else:
            assert mapping.mapping_status == "UNMAPPED"
            assert not mapping.industry_categories
            assert mapping.unsupported_industry_categories


# 3. No duplicate product mappings exist.
def test_no_duplicate_product_mappings(mapping_set):
    product_ids = [mapping.product_id for mapping in mapping_set.mappings]
    pairs = [(mapping.crop_id, mapping.product_id) for mapping in mapping_set.mappings]
    assert len(product_ids) == len(set(product_ids)) == 49
    assert len(pairs) == len(set(pairs)) == 49


# 4. Product IDs match authoritative catalogues.
def test_product_ids_match_authoritative_catalogues(mapping_set, catalogues):
    catalogue_pairs = {
        (crop_id, product_id)
        for crop_id, catalogue in catalogues.items()
        for product_id in catalogue["products"]
    }
    mapping_pairs = {(mapping.crop_id, mapping.product_id) for mapping in mapping_set.mappings}
    assert mapping_pairs == catalogue_pairs
    assert ProductIndustryMappingService.validate_against_catalogues(mapping_set) == []


# 5. Product names match authoritative catalogues.
def test_product_names_and_categories_match_catalogues(mapping_set, catalogues):
    for mapping in mapping_set.mappings:
        catalogue = catalogues[mapping.crop_id]
        product = catalogue["products"][mapping.product_id]
        assert mapping.crop_name == catalogue["data"]["crop_name"]
        assert mapping.product_name == product["product_name"]
        assert mapping.product_category == product["product_category"]
        assert mapping.source_catalogue == catalogue["relative_path"]


# 6. Industry mappings are relevant to the processing pathways.
def test_industry_mappings_are_relevant_to_processing_pathways(mappings_by_product):
    assert set(PROCESSING_INDUSTRY_CATEGORIES) | set(CHANNEL_INDUSTRY_CATEGORIES) == set(
        INDUSTRY_CATEGORY_VALUES
    )
    assert set(PROCESSING_INDUSTRY_CATEGORIES) == {
        "food_processing", "flour_mill", "rice_mill", "oil_processing",
        "fruit_processing", "vegetable_processing", "dehydration", "pulp_and_puree",
    }
    for product_id, expected_categories in EXPECTED_INDUSTRY_CATEGORIES.items():
        mapping = mappings_by_product[product_id]
        assert mapping.industry_categories == expected_categories, product_id
        assert set(mapping.industry_categories) <= set(PROCESSING_INDUSTRY_CATEGORIES)
        assert not (set(mapping.industry_categories) & set(CHANNEL_INDUSTRY_CATEGORIES))
        assert mapping.mapping_reason.strip()
        assert len(mapping.mapping_reason.strip()) >= 40

    for product_id, expected_category in PROPOSED_MAPPING_EXAMPLES.items():
        assert expected_category in mappings_by_product[product_id].industry_categories, product_id

    # Cider is the only product that legitimately spans two processing categories.
    multi = {
        product_id: mapping.industry_categories
        for product_id, mapping in mappings_by_product.items()
        if len(mapping.industry_categories) > 1
    }
    assert multi == {"cider_where_legally_applicable": ["fruit_processing", "food_processing"]}


# 7. Unsupported categories are identified.
def test_unsupported_categories_are_explicitly_identified(mapping_set, mappings_by_product):
    registry = mapping_set.unsupported_category_registry
    assert {
        key for key, entry in registry.items() if entry.status == "UNSUPPORTED_ENUM"
    } == {"spice_processing", "textile", "pharmaceutical", "animal_feed", "paper_industry"}
    assert registry["dairy_processing"].status == "INVESTIGATED_NOT_EVIDENCED"
    assert registry["dairy_processing"].catalogue_evidence == []
    assert "Dairy farms" in registry["dairy_processing"].reason

    for product_id, mapping in mappings_by_product.items():
        expected = EXPECTED_UNSUPPORTED.get(product_id, [])
        actual = [item.category for item in mapping.unsupported_industry_categories]
        assert actual == expected, product_id
        for item in mapping.unsupported_industry_categories:
            entry = registry[item.category]
            assert entry.status == "UNSUPPORTED_ENUM"
            assert item.label == entry.label
            assert item.reason.strip()
            assert set(item.evidence_buyer_categories) <= set(
                mapping.original_b2b_buyer_categories
            )
            assert all(label in entry.catalogue_evidence for label in item.evidence_buyer_categories)
            assert item.category not in mapping.industry_categories
            assert item.category not in mapping.channel_industry_categories
            assert item.category not in INDUSTRY_CATEGORY_VALUES

    # Dairy farms is a feed buyer, not evidence for a dairy-processing industry mapping.
    assert mappings_by_product["animal_feed"].buyer_roles == [
        "processor_or_manufacturer", "procurement_buyer"
    ]
    assert "dairy_processing" not in {
        item.category
        for mapping in mapping_set.mappings
        for item in mapping.unsupported_industry_categories
    }

    summary = ProductIndustryMappingService.get_index().summary
    assert summary.unsupported_categories_used == [
        "animal_feed", "paper_industry", "pharmaceutical", "spice_processing", "textile",
    ]
    assert summary.unsupported_categories_registered == summary.unsupported_categories_used
    assert summary.investigated_categories_not_evidenced == ["dairy_processing"]


# 8. Original buyer categories are preserved and roles are kept distinct.
def test_original_buyer_categories_preserved_and_roles_distinguished(mapping_set, mappings_by_product, catalogues):
    observed_buyer_categories = set()
    expected_channels = {
        "wheat_flour", "pasta", "bakery_products", "flattened_rice_poha",
        "puffed_rice_murmura", "potato_chips", "banana_chips",
    }
    for mapping in mapping_set.mappings:
        product = catalogues[mapping.crop_id]["products"][mapping.product_id]
        assert mapping.original_b2b_buyer_categories == product["b2b_buyer_categories"]
        observed_buyer_categories.update(mapping.original_b2b_buyer_categories)
        if mapping.product_id in expected_channels:
            assert mapping.channel_industry_categories == ["wholesale_buyer"]
            assert "wholesaler_distributor" in mapping.buyer_roles
        else:
            assert mapping.channel_industry_categories == []
        assert not (set(mapping.channel_industry_categories) & set(mapping.industry_categories))

    assert observed_buyer_categories == set(mapping_set.buyer_category_roles)
    assert len(mapping_set.buyer_category_roles) == 25

    roles = mapping_set.buyer_category_roles
    assert roles["Wholesale distributors"].role == "wholesaler_distributor"
    assert roles["Wholesale distributors"].is_processing_role is False
    assert roles["Wholesale distributors"].enum_equivalent == "wholesale_buyer"
    assert roles["Restaurants"].role == "foodservice_buyer"
    assert roles["Restaurants"].is_processing_role is False
    assert roles["Institutional buyers"].role == "institutional_buyer"
    assert roles["Institutional buyers"].is_processing_role is False
    assert roles["Exporters"].role == "exporter"
    assert roles["Exporters"].is_processing_role is False
    assert roles["Dairy farms"].role == "procurement_buyer"
    assert roles["Dairy farms"].is_processing_role is False
    assert roles["Dairy farms"].enum_equivalent is None
    assert roles["Pharma"].role == "industrial_buyer"
    assert roles["Pharma"].unsupported_category == "pharmaceutical"

    # Wholesalers, retailers, institutional buyers, restaurants and exporters are not
    # silently converted into processing industry categories.
    for mapping in mapping_set.mappings:
        non_processing_labels = [
            label for label in mapping.original_b2b_buyer_categories
            if not roles[label].is_processing_role
        ]
        for label in non_processing_labels:
            definition = roles[label]
            assert definition.enum_equivalent is None or definition.enum_equivalent in CHANNEL_INDUSTRY_CATEGORIES
            if definition.enum_equivalent is not None:
                assert definition.enum_equivalent in mapping.channel_industry_categories
        assert not (
            set(mapping.industry_categories)
            & {roles[label].enum_equivalent for label in non_processing_labels}
        )
        # Channel categories remain separate from the mapped processing categories.
        assert not (set(mapping.industry_categories) & set(mapping.channel_industry_categories))


# 9. Provenance is preserved.
def test_provenance_and_sources_preserved(mapping_set, catalogues):
    assert mapping_set.verification_status == "PENDING_VERIFICATION"
    assert mapping_set.provenance == "ESTIMATE"
    assert "does not prove" in mapping_set.disclaimer
    for mapping in mapping_set.mappings:
        catalogue = catalogues[mapping.crop_id]
        product = catalogue["products"][mapping.product_id]
        assert mapping.provenance == product["provenance_type"] == "ESTIMATE"
        assert mapping.verification_status == product["verification_status"]
        assert mapping.source_catalogue == catalogue["relative_path"]
        assert mapping.source_catalogue.startswith("data/reference/value_addition/crop_")
    assert mapping_set.mapping_set_id == "value_addition_product_industry_mapping_v1"
    assert mapping_set.version == "1.0.0"


# 10. Verification statuses are not incorrectly upgraded.
def test_verification_statuses_are_not_upgraded(mapping_set, mappings_by_product):
    assert mapping_set.verification_status == "PENDING_VERIFICATION"
    for mapping in mapping_set.mappings:
        assert mapping.verification_status == "PENDING_VERIFICATION"
        assert mapping.verification_status != "VERIFIED_OFFICIAL"
        assert mapping.verification_status != "VERIFIED_RESEARCH"
        assert mapping.provenance == "ESTIMATE"
    assert mappings_by_product["animal_feed"].industry_categories == []
    assert mappings_by_product["animal_feed"].mapping_status == "UNMAPPED"


# 11. Existing Value Addition functionality continues to work; new endpoints are read-only.
def test_existing_value_addition_and_mapping_endpoints(client, catalogues):
    crops_resp = client.get("/api/v1/value-addition/crops")
    assert crops_resp.status_code == 200
    assert set(crops_resp.json()) == set(CROPS)

    for crop_id in CROPS:
        index_resp = client.get(f"/api/v1/value-addition/{crop_id}/index")
        assert index_resp.status_code == 200, (crop_id, index_resp.text)
        body = index_resp.json()
        assert body["crop_id"] == crop_id
        assert len(body["products"]) == len(catalogues[crop_id]["products"])
        for product in body["products"]:
            assert product["conversion_ratio_status"] == "PENDING_VERIFICATION"
            assert product["provenance_type"] == "ESTIMATE"
            assert product["verification_status"] == "PENDING_VERIFICATION"

        crop_map_resp = client.get(f"/api/v1/value-addition/{crop_id}/industry-mappings")
        assert crop_map_resp.status_code == 200, (crop_id, crop_map_resp.text)
        crop_body = crop_map_resp.json()
        assert crop_body["crop_id"] == crop_id
        assert crop_body["crop_name"] == catalogues[crop_id]["data"]["crop_name"]
        assert crop_body["product_count"] == len(catalogues[crop_id]["products"])
        assert len(crop_body["mappings"]) == len(catalogues[crop_id]["products"])
        assert crop_body["verification_status"] == "PENDING_VERIFICATION"
        assert crop_body["provenance"] == "ESTIMATE"

    # Legacy tomato reference endpoints are unchanged and still reachable.
    legacy = client.get("/api/v1/value-addition/crop_tomato")
    assert legacy.status_code == 200, legacy.text
    assert len(legacy.json()["supported_products"]) == 4
    assert client.get("/api/v1/value-addition/crop_tomato/all").status_code == 200
    assert client.get("/api/v1/value-addition/crop_tomato/puree").status_code == 200

    all_resp = client.get("/api/v1/value-addition/industry-mappings")
    assert all_resp.status_code == 200, all_resp.text
    body = all_resp.json()
    assert len(body["mappings"]) == 49
    assert body["summary"] == {
        "crop_count": 11,
        "product_count": 49,
        "mapped_count": 41,
        "partially_mapped_count": 7,
        "unmapped_count": 1,
        "unsupported_categories_used": [
            "animal_feed", "paper_industry", "pharmaceutical", "spice_processing", "textile",
        ],
        "unsupported_categories_registered": [
            "animal_feed", "paper_industry", "pharmaceutical", "spice_processing", "textile",
        ],
        "investigated_categories_not_evidenced": ["dairy_processing"],
    }
    assert body["verification_status"] == "PENDING_VERIFICATION"
    assert body["provenance"] == "ESTIMATE"
    assert body["unsupported_category_registry"]["dairy_processing"]["status"] == "INVESTIGATED_NOT_EVIDENCED"

    one_resp = client.get("/api/v1/value-addition/industry-mappings/tomato_puree")
    assert one_resp.status_code == 200, one_resp.text
    one = one_resp.json()
    assert one["crop_id"] == "crop_tomato"
    assert one["product_id"] == "tomato_puree"
    assert one["industry_categories"] == ["pulp_and_puree"]
    assert one["original_b2b_buyer_categories"] == ["Food manufacturers", "Sauce makers"]
    assert one["mapping_status"] == "MAPPED"
    assert one["verification_status"] == "PENDING_VERIFICATION"
    assert one["provenance"] == "ESTIMATE"

    assert client.get("/api/v1/value-addition/industry-mappings/not_a_product").status_code == 404
    assert client.get("/api/v1/value-addition/crop_unknown/industry-mappings").status_code == 404
    assert client.get("/api/v1/value-addition/industry-mappings").json()["mapping_set_id"] == (
        "value_addition_product_industry_mapping_v1"
    )


def test_mapping_service_detects_catalogue_drift(mapping_set):
    tampered = mapping_set.model_copy(deep=True)
    tampered.mappings[0].product_name = "Tampered product name"
    errors = ProductIndustryMappingService.validate_against_catalogues(tampered)
    assert errors
    assert any("product_name" in error for error in errors)


def test_enum_is_not_extended_by_mapping_phase(mapping_set):
    # The controlled enum remains exactly its ten original values; gaps are tracked separately.
    assert set(IndustryCategory) == {
        IndustryCategory.FOOD_PROCESSING,
        IndustryCategory.FLOUR_MILL,
        IndustryCategory.RICE_MILL,
        IndustryCategory.OIL_PROCESSING,
        IndustryCategory.FRUIT_PROCESSING,
        IndustryCategory.VEGETABLE_PROCESSING,
        IndustryCategory.DEHYDRATION,
        IndustryCategory.PULP_AND_PUREE,
        IndustryCategory.WHOLESALE_BUYER,
        IndustryCategory.RETAIL_BUYER,
    }
    for entry in mapping_set.unsupported_category_registry.values():
        if entry.status == "UNSUPPORTED_ENUM":
            assert entry.label.lower().replace(" ", "_") not in {
                category.value for category in IndustryCategory
            }
