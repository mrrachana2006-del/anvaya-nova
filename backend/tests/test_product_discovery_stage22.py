"""Stage 2.2 — product discovery backend foundation tests.

All tests run against the isolated temporary SQLite database from conftest;
the development database is never opened or modified.
"""
from __future__ import annotations

import uuid

import pytest
from pydantic import ValidationError

from backend.app.schemas.product_discovery import ProductEligibilityEvidence
from backend.app.services import product_discovery_service as discovery_module

BASE_URL = "/api/v1/industries/product-discovery"
DISCOVERY_RULES_TEXT = "published product-specific procurement requirement"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"admin_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Product Discovery Admin",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    login = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": "AdminPass1"}
    )
    assert login.status_code == 200, login.text
    return {
        "headers": {"Authorization": f"Bearer {login.json()['access_token']}"},
        "user": user,
    }


def _buyer(
    client,
    db,
    *,
    industry_name: str,
    approved: bool = True,
    category: str = "pulp_and_puree",
    state: str = "Karnataka",
    district: str = "Kolar",
):
    email = f"buyer_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "Product Discovery Buyer",
            "phone": None,
            "organization_name": f"Org {uuid.uuid4().hex[:6]}",
            "industry_name": industry_name,
            "category": category,
            "state": state,
            "district": district,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    if approved:
        from backend.app.database.domain.enums import VerificationStatus
        from backend.app.database.domain.identity import BuyerProfile

        profile = (
            db.query(BuyerProfile).filter(BuyerProfile.user_id == body["user"]["id"]).first()
        )
        profile.is_approved = True
        profile.verification = VerificationStatus.VERIFIED
        db.commit()
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    industry = None
    if approved:
        mine = client.get("/api/v1/industries/mine/list", headers=headers)
        assert mine.status_code == 200, mine.text
        items = mine.json()["items"]
        assert items
        industry = items[0]
    return {"headers": headers, "user": body["user"], "industry": industry}


def _verified_industry(client, db, admin, buyer, **updates):
    industry = buyer["industry"]
    patch = {
        "contact_phone": "+91-9000000000",
        "contact_email": "unit@example.com",
        **updates,
    }
    response = client.patch(
        f"/api/v1/industries/{industry['id']}", json=patch, headers=buyer["headers"]
    )
    assert response.status_code == 200, response.text
    submit = client.post(
        f"/api/v1/industries/{industry['id']}/submit-review",
        headers=buyer["headers"],
    )
    assert submit.status_code == 200, submit.text
    verify = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=true",
        json={
            "reason": "Registry details checked against submitted documents.",
            "evidence_type": "registry_certificate",
            "evidence_reference": "TEST-PD-EVIDENCE-001",
            "notes": "Stage 2.2 product discovery test verification.",
        },
        headers=admin["headers"],
    )
    assert verify.status_code == 200, verify.text
    assert verify.json()["verification"] == "verified"
    return verify.json()


def _published_requirement(client, buyer, industry_id, **overrides):
    body = {
        "crop_id": "crop_tomato",
        "variety": "Hybrid",
        "required_grades": "A,B",
        "min_freshness_pct": 70,
        "min_quantity_kg": 100,
        "max_quantity_kg": 5000,
        "offered_price_per_kg": 30,
        "preferred_state": "Karnataka",
        "preferred_district": "Kolar",
        "max_distance_km": 150,
        "processing_purpose": "Tomato puree",
        **overrides,
    }
    response = client.post(
        f"/api/v1/industries/{industry_id}/requirements",
        json=body,
        headers=buyer["headers"],
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "published"
    return response.json()


def _evidence(industry_id: int, category: str = "pulp_and_puree"):
    return ProductEligibilityEvidence(
        industry_id=industry_id,
        basis="documented_product_capability",
        matched_category=category,
        explanation="Test-injected validated product capability evidence for service contract testing.",
    )


def _patch_evidence(monkeypatch, evidence_items):
    evidence_by_id = {item.industry_id: item for item in evidence_items}

    def _fake_loader(db, mapping):
        return evidence_by_id

    monkeypatch.setattr(
        discovery_module, "_load_product_eligibility_evidence", _fake_loader
    )


def _get(client, product_id="tomato_puree", headers=None, params=None):
    return client.get(f"{BASE_URL}/{product_id}", headers=headers, params=params)


# --------------------------------------------------------------------------- #
# Authentication and authorization
# --------------------------------------------------------------------------- #
def test_product_discovery_requires_authentication(client):
    missing = client.get(f"{BASE_URL}/tomato_puree")
    assert missing.status_code == 401
    assert missing.json()["detail"]["code"] == "not_authenticated"

    malformed = client.get(
        f"{BASE_URL}/tomato_puree", headers={"Authorization": "Bearer not-a-jwt"}
    )
    assert malformed.status_code == 401


def test_authenticated_roles_can_access_and_disabled_account_is_blocked(
    client, db, farmer_account
):
    admin = _admin(client, db)
    buyer = _buyer(client, db, industry_name="Stage22 Auth Buyer Unit", approved=False)

    farmer_response = _get(client, headers=farmer_account["headers"])
    assert farmer_response.status_code == 200, farmer_response.text
    assert farmer_response.json()["product_id"] == "tomato_puree"

    buyer_response = _get(client, headers=buyer["headers"])
    assert buyer_response.status_code == 200, buyer_response.text

    admin_response = _get(client, headers=admin["headers"])
    assert admin_response.status_code == 200, admin_response.text

    from backend.app.database.domain.identity import User

    user = db.get(User, buyer["user"]["id"])
    user.is_active = False
    db.commit()
    disabled = _get(client, headers=buyer["headers"])
    assert disabled.status_code == 403
    assert disabled.json()["detail"]["code"] == "account_disabled"


# --------------------------------------------------------------------------- #
# Product IDs, crop IDs and mapping statuses
# --------------------------------------------------------------------------- #
def test_valid_product_ids_and_all_mapping_statuses(client, farmer_account):
    headers = farmer_account["headers"]

    mapped = _get(client, "tomato_puree", headers=headers)
    assert mapped.status_code == 200, mapped.text
    mapped_body = mapped.json()
    assert mapped_body["product_id"] == "tomato_puree"
    assert mapped_body["product_name"] == "Tomato puree"
    assert mapped_body["crop_id"] == "crop_tomato"
    assert mapped_body["crop_name"] == "Tomato"
    assert mapped_body["mapping_status"] == "MAPPED"
    assert mapped_body["mapped_industry_categories"] == ["pulp_and_puree"]
    assert mapped_body["channel_industry_categories"] == []
    assert mapped_body["unsupported_industry_categories"] == []
    assert mapped_body["mapping_verification_status"] == "PENDING_VERIFICATION"
    assert mapped_body["mapping_provenance"] == "ESTIMATE"
    assert mapped_body["raw_crop_requirements_used_for_eligibility"] is False
    assert mapped_body["total"] == 0
    assert mapped_body["items"] == []
    assert mapped_body["page"] == 1
    assert mapped_body["page_size"] == 20
    assert any("MAPPED" in note for note in mapped_body["explanations"])
    assert mapped_body["eligibility_rules"]

    # Product IDs are normalised case-insensitively like Phase 1 lookups.
    upper = _get(client, "TOMATO_PUREE", headers=headers)
    assert upper.status_code == 200, upper.text
    assert upper.json()["product_id"] == "tomato_puree"

    partial = _get(client, "onion_powder", headers=headers)
    assert partial.status_code == 200, partial.text
    partial_body = partial.json()
    assert partial_body["mapping_status"] == "PARTIALLY_MAPPED"
    assert partial_body["mapped_industry_categories"] == ["dehydration"]
    unsupported = partial_body["unsupported_industry_categories"]
    assert [item["category"] for item in unsupported] == ["spice_processing"]
    assert partial_body["total"] == 0
    assert partial_body["items"] == []
    assert any("PARTIALLY_MAPPED" in note for note in partial_body["explanations"])

    unmapped = _get(client, "animal_feed", headers=headers)
    assert unmapped.status_code == 200, unmapped.text
    unmapped_body = unmapped.json()
    assert unmapped_body["mapping_status"] == "UNMAPPED"
    assert unmapped_body["mapped_industry_categories"] == []
    assert [item["category"] for item in unmapped_body["unsupported_industry_categories"]] == [
        "animal_feed"
    ]
    assert unmapped_body["total"] == 0
    assert unmapped_body["items"] == []
    assert any("UNMAPPED" in note for note in unmapped_body["explanations"])
    assert any(
        "no mapped processing industry categories" in note
        for note in unmapped_body["explanations"]
    )


def test_invalid_product_ids_rejected(client, farmer_account):
    headers = farmer_account["headers"]

    unknown = _get(client, "not_a_real_product", headers=headers)
    assert unknown.status_code == 404
    assert unknown.json()["detail"]["code"] == "product_not_found"

    malformed = _get(client, "bad!product", headers=headers)
    assert malformed.status_code == 400
    assert malformed.json()["detail"]["code"] == "invalid_product_id"

    too_long = _get(client, "a" * 65, headers=headers)
    assert too_long.status_code == 400
    assert too_long.json()["detail"]["code"] == "invalid_product_id"


def test_valid_and_invalid_crop_ids(client, farmer_account):
    headers = farmer_account["headers"]

    valid = _get(client, "tomato_puree", headers=headers, params={"crop_id": "crop_tomato"})
    assert valid.status_code == 200, valid.text
    assert valid.json()["filters"]["crop_id"] == "crop_tomato"

    shorthand = _get(client, "tomato_puree", headers=headers, params={"crop_id": "tomato"})
    assert shorthand.status_code == 200, shorthand.text
    assert shorthand.json()["filters"]["crop_id"] == "crop_tomato"

    unknown = _get(client, "tomato_puree", headers=headers, params={"crop_id": "crop_unknown"})
    assert unknown.status_code == 400
    assert unknown.json()["detail"]["code"] == "invalid_crop"

    malformed = _get(client, "tomato_puree", headers=headers, params={"crop_id": "bad!crop"})
    assert malformed.status_code == 400
    assert malformed.json()["detail"]["code"] == "invalid_crop"

    mismatch = _get(client, "tomato_puree", headers=headers, params={"crop_id": "crop_onion"})
    assert mismatch.status_code == 400
    assert mismatch.json()["detail"]["code"] == "crop_product_mismatch"

    unmapped = _get(client, "animal_feed", headers=headers, params={"crop_id": "crop_maize"})
    assert unmapped.status_code == 200, unmapped.text
    assert unmapped.json()["mapping_status"] == "UNMAPPED"


def test_honest_empty_result_when_no_eligible_verified_industry_exists(
    client, farmer_account
):
    response = _get(client, "tomato_puree", headers=farmer_account["headers"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 0
    assert body["items"] == []
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["filters"]["crop_id"] is None
    assert any(
        "No eligible verified industry currently exists" in note
        for note in body["explanations"]
    )
    assert any(
        "Raw-crop procurement requirements never qualify" in note
        for note in body["explanations"]
    )
    assert DISCOVERY_RULES_TEXT in " ".join(body["eligibility_rules"])
    assert body["disclaimer"]


# --------------------------------------------------------------------------- #
# Eligibility gates
# --------------------------------------------------------------------------- #
def test_verified_industries_returned_but_unverified_industries_excluded(
    client, db, farmer_account, monkeypatch
):
    admin = _admin(client, db)

    verified_buyer = _buyer(client, db, industry_name="Stage22 Verified Unit")
    verified = _verified_industry(client, db, admin, verified_buyer)

    pending_buyer = _buyer(client, db, industry_name="Stage22 Pending Unit")
    pending = pending_buyer["industry"]
    assert pending["verification"] == "pending"

    suspended_buyer = _buyer(client, db, industry_name="Stage22 Suspended Unit")
    suspended = _verified_industry(client, db, admin, suspended_buyer)
    suspended_resp = client.post(
        f"/api/v1/industries/{suspended['id']}/suspend",
        json={"reason": "Registry suspension under Stage 2.2 test."},
        headers=admin["headers"],
    )
    assert suspended_resp.status_code == 200, suspended_resp.text
    assert suspended_resp.json()["verification"] == "suspended"

    _patch_evidence(
        monkeypatch,
        [
            _evidence(verified["id"]),
            _evidence(pending["id"]),
            _evidence(suspended["id"]),
        ],
    )

    response = _get(client, "tomato_puree", headers=farmer_account["headers"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    assert [item["industry_id"] for item in body["items"]] == [verified["id"]]
    item = body["items"][0]
    assert item["verification"] == "verified"
    assert item["data_origin"] == "user_registered"
    assert item["industry_category"] == "pulp_and_puree"
    assert item["eligibility_basis"] == "documented_product_capability"
    assert item["matched_mapped_category"] == "pulp_and_puree"
    assert item["requirement_id"] is None
    assert item["contact_available"] is True


def test_demo_and_inactive_industries_excluded(client, db, farmer_account, monkeypatch):
    from backend.app.database.domain.enums import (
        DataOrigin,
        IndustryCategory,
        VerificationStatus,
    )
    from backend.app.database.domain.identity import BuyerProfile, Industry

    admin = _admin(client, db)

    active_buyer = _buyer(client, db, industry_name="Stage22 Active Eligible Unit")
    active = _verified_industry(client, db, admin, active_buyer)

    inactive_buyer = _buyer(client, db, industry_name="Stage22 Inactive Eligible Unit")
    inactive = _verified_industry(client, db, admin, inactive_buyer)
    deactivated = client.post(
        f"/api/v1/industries/{inactive['id']}/deactivate",
        headers=inactive_buyer["headers"],
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_active"] is False
    assert deactivated.json()["verification"] == "verified"

    demo_buyer = _buyer(client, db, industry_name="Stage22 Demo Owner Org")
    profile = (
        db.query(BuyerProfile)
        .filter(BuyerProfile.user_id == demo_buyer["user"]["id"])
        .first()
    )
    demo = Industry(
        buyer_id=profile.id,
        industry_name="Stage22 Demo Verified Facility",
        category=IndustryCategory.PULP_AND_PUREE,
        data_origin=DataOrigin.DEMONSTRATION,
        verification=VerificationStatus.VERIFIED,
        is_active=True,
        state="Karnataka",
        district="Kolar",
        contact_email="demo@example.com",
    )
    db.add(demo)
    db.commit()
    db.refresh(demo)

    _patch_evidence(
        monkeypatch,
        [_evidence(active["id"]), _evidence(inactive["id"]), _evidence(demo.id)],
    )

    response = _get(client, "tomato_puree", headers=farmer_account["headers"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    assert [item["industry_id"] for item in body["items"]] == [active["id"]]


def test_raw_crop_requirements_and_free_text_never_qualify_industry(
    client, db, farmer_account
):
    admin = _admin(client, db)
    buyer = _buyer(
        client, db, industry_name="Stage22 Raw Requirement Unit", category="pulp_and_puree"
    )
    industry = _verified_industry(
        client,
        db,
        admin,
        buyer,
        processing_purpose="Tomato puree and paste processing",
        supported_commodities=["crop_tomato"],
    )
    _published_requirement(
        client,
        buyer,
        industry["id"],
        crop_id="crop_tomato",
        processing_purpose="Tomato puree",
    )

    response = _get(client, "tomato_puree", headers=farmer_account["headers"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 0
    assert body["items"] == []
    assert body["raw_crop_requirements_used_for_eligibility"] is False
    assert all(item["industry_id"] != industry["id"] for item in body["items"])
    assert any(
        "Raw-crop procurement requirements never qualify" in note
        for note in body["explanations"]
    )


def test_eligibility_evidence_rejects_raw_crop_requirement_basis():
    with pytest.raises(ValidationError):
        ProductEligibilityEvidence(
            industry_id=1,
            basis="raw_crop_requirement",
            matched_category="pulp_and_puree",
            explanation="Should not be accepted.",
        )

    with pytest.raises(ValidationError):
        ProductEligibilityEvidence(
            industry_id=1,
            basis="published_product_specific_requirement",
            matched_category="pulp_and_puree",
            explanation="Missing requirement reference.",
        )

    requirement_evidence = ProductEligibilityEvidence(
        industry_id=1,
        basis="published_product_specific_requirement",
        matched_category="pulp_and_puree",
        explanation="Explicit product-scoped requirement evidence.",
        requirement_id=42,
    )
    assert requirement_evidence.requirement_id == 42


# --------------------------------------------------------------------------- #
# Filters and pagination
# --------------------------------------------------------------------------- #
def test_filters_pagination_and_sorting(client, db, farmer_account, monkeypatch):
    admin = _admin(client, db)

    zeta_buyer = _buyer(
        client,
        db,
        industry_name="Stage22 PD Zeta",
        category="pulp_and_puree",
        state="Karnataka",
        district="Kolar",
    )
    zeta = _verified_industry(client, db, admin, zeta_buyer)

    alpha_buyer = _buyer(
        client,
        db,
        industry_name="Stage22 PD Alpha",
        category="pulp_and_puree",
        state="Kerala",
        district="Idukki",
    )
    alpha = _verified_industry(client, db, admin, alpha_buyer)

    beta_buyer = _buyer(
        client,
        db,
        industry_name="Stage22 PD Beta",
        category="pulp_and_puree",
        state="Karnataka",
        district="Bengaluru",
    )
    beta = _verified_industry(client, db, admin, beta_buyer)

    wrong_buyer = _buyer(
        client,
        db,
        industry_name="Stage22 PD WrongCategory",
        category="food_processing",
        state="Karnataka",
        district="Kolar",
    )
    wrong = _verified_industry(client, db, admin, wrong_buyer)

    _patch_evidence(
        monkeypatch,
        [
            _evidence(zeta["id"]),
            _evidence(alpha["id"]),
            _evidence(beta["id"]),
            # Evidence cannot override a non-mapped industry category.
            _evidence(wrong["id"], "pulp_and_puree"),
        ],
    )

    headers = farmer_account["headers"]
    response = _get(client, "tomato_puree", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 3
    assert [item["industry_id"] for item in body["items"]] == [
        alpha["id"],
        beta["id"],
        zeta["id"],
    ]
    assert wrong["id"] not in [item["industry_id"] for item in body["items"]]

    # Pagination.
    page_1 = _get(
        client, "tomato_puree", headers=headers, params={"page": 1, "page_size": 2}
    ).json()
    assert page_1["total"] == 3
    assert page_1["page"] == 1
    assert page_1["page_size"] == 2
    assert [item["industry_id"] for item in page_1["items"]] == [alpha["id"], beta["id"]]

    page_2 = _get(
        client, "tomato_puree", headers=headers, params={"page": 2, "page_size": 2}
    ).json()
    assert page_2["total"] == 3
    assert [item["industry_id"] for item in page_2["items"]] == [zeta["id"]]

    page_3 = _get(
        client, "tomato_puree", headers=headers, params={"page": 3, "page_size": 2}
    ).json()
    assert page_3["total"] == 3
    assert page_3["items"] == []

    # Optional filters.
    by_state = _get(
        client, "tomato_puree", headers=headers, params={"state": "karnataka"}
    ).json()
    assert by_state["total"] == 2
    assert {item["industry_id"] for item in by_state["items"]} == {
        beta["id"],
        zeta["id"],
    }
    assert by_state["filters"]["state"] == "karnataka"

    by_district = _get(
        client, "tomato_puree", headers=headers, params={"district": "Kolar"}
    ).json()
    assert by_district["total"] == 1
    assert by_district["items"][0]["industry_id"] == zeta["id"]

    by_search = _get(
        client, "tomato_puree", headers=headers, params={"search": "beta"}
    ).json()
    assert by_search["total"] == 1
    assert by_search["items"][0]["industry_id"] == beta["id"]

    by_category = _get(
        client, "tomato_puree", headers=headers, params={"category": "pulp_and_puree"}
    ).json()
    assert by_category["total"] == 3

    empty_category = _get(
        client, "tomato_puree", headers=headers, params={"category": "food_processing"}
    ).json()
    assert empty_category["total"] == 0
    assert empty_category["items"] == []
    assert any(
        "none match the applied filters" in note
        for note in empty_category["explanations"]
    )

    # Sorting by state puts Karnataka before Kerala.
    by_state_sort = _get(
        client, "tomato_puree", headers=headers, params={"sort_by": "state"}
    ).json()
    assert [item["industry_id"] for item in by_state_sort["items"]] == [
        beta["id"],
        zeta["id"],
        alpha["id"],
    ]

    # Invalid filter / pagination inputs.
    invalid_category = _get(
        client, "tomato_puree", headers=headers, params={"category": "not_a_category"}
    )
    assert invalid_category.status_code == 400
    assert invalid_category.json()["detail"]["code"] == "invalid_category"

    assert (
        _get(client, "tomato_puree", headers=headers, params={"page": 0}).status_code
        == 422
    )
    assert (
        _get(client, "tomato_puree", headers=headers, params={"page_size": 101}).status_code
        == 422
    )
    assert (
        _get(
            client, "tomato_puree", headers=headers, params={"sort_by": "bogus"}
        ).status_code
        == 422
    )


# --------------------------------------------------------------------------- #
# Existing raw-produce workflow compatibility
# --------------------------------------------------------------------------- #
def test_raw_produce_matching_workflow_remains_compatible(
    client, db, farmer_account
):
    admin = _admin(client, db)
    buyer = _buyer(
        client, db, industry_name="Stage22 Raw Match Compat Unit", category="pulp_and_puree"
    )
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _published_requirement(
        client, buyer, industry["id"], crop_id="crop_tomato"
    )

    match_response = client.post(
        "/api/v1/industries/match",
        json={
            "crop_id": "crop_tomato",
            "variety": "Hybrid",
            "grade": "A",
            "freshness_score": 85,
            "defects_pct": 5,
            "quantity_kg": 500,
            "asking_price_per_kg": 25,
            "state": "Karnataka",
            "district": "Kolar",
            "latitude": 13.0,
            "longitude": 78.0,
        },
        headers=farmer_account["headers"],
    )
    assert match_response.status_code == 200, match_response.text
    matches = [
        item for item in match_response.json() if item["industry_id"] == industry["id"]
    ]
    assert len(matches) == 1
    assert matches[0]["requirement_id"] == requirement["id"]
    assert matches[0]["eligible"] is True

    # The same raw-crop requirement must still not qualify product discovery.
    discovery = _get(client, "tomato_puree", headers=farmer_account["headers"])
    assert discovery.status_code == 200, discovery.text
    body = discovery.json()
    assert body["total"] == 0
    assert all(item["industry_id"] != industry["id"] for item in body["items"])

    # Accepted Phase 1 mapping endpoint remains unchanged and read-only.
    mapping_response = client.get(
        "/api/v1/value-addition/industry-mappings/tomato_puree"
    )
    assert mapping_response.status_code == 200, mapping_response.text
    assert mapping_response.json()["mapping_status"] == "MAPPED"
    assert len(
        client.get("/api/v1/value-addition/industry-mappings").json()["mappings"]
    ) == 49
