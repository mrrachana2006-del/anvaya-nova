"""
Value Addition and Agro-Processing Service.
Provides crop-wise value-addition product catalogues (qualitative, pending verification for
non-tomato crops) and an interactive processing calculator. No conversion ratio, yield, cost or
machinery price is invented: missing ratios are reported as PENDING_VERIFICATION and the
calculator requires the farmer to supply their own assumption.
"""
import json
from pathlib import Path
from typing import List, Optional

from backend.app.config import settings
from backend.app.schemas.value_addition import (
    ValueAdditionCropIndexResponse,
    ValueAdditionIndexResponse,
    ValueAdditionPathwayDetailResponse,
    ProcessingCalculationRequest,
    ProcessingCalculationResponse,
)

DISCLAIMER = (
    "All figures produced here are ESTIMATES based on the assumptions you entered. "
    "Conversion ratios, yields, processing costs, labour, energy and machinery prices are not "
    "verified by the platform. Product and processing information for crops other than tomato "
    "is qualitative and pending verification. This is not a guarantee of profit."
)

CROP_NAMES = {
    "crop_wheat": "Wheat", "crop_rice": "Rice", "crop_maize": "Maize",
    "crop_ragi": "Ragi (finger millet)", "crop_tomato": "Tomato", "crop_potato": "Potato",
    "crop_onion": "Onion", "crop_ginger": "Ginger", "crop_mango": "Mango",
    "crop_banana": "Banana", "crop_apple": "Apple",
}


class ValueAdditionService:
    """Service providing crop-wise value-addition catalogues and processing calculations."""

    @classmethod
    def _normalize_crop_id(cls, crop_id: str) -> str:
        cid = crop_id.lower().strip()
        if not cid.startswith("crop_"):
            cid = f"crop_{cid}"
        return cid

    @classmethod
    def _index_path(cls, crop_id: str) -> Path:
        return settings.DATA_DIR / "reference" / "value_addition" / f"{crop_id}.json"

    @classmethod
    def get_index_for_crop(cls, crop_id: str) -> Optional[ValueAdditionIndexResponse]:
        """Legacy tomato-only FSSAI index (kept for backward compatibility)."""
        norm_id = cls._normalize_crop_id(crop_id)
        va_dir = settings.DATA_DIR / "reference" / "value_addition"
        if norm_id == "crop_tomato":
            index_file = va_dir / "value_addition_index.json"
            if index_file.is_file():
                with open(index_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return ValueAdditionIndexResponse(**data)
        return None

    @classmethod
    def get_crop_index(cls, crop_id: str) -> Optional[ValueAdditionCropIndexResponse]:
        """New unified crop index for all 11 crops."""
        norm_id = cls._normalize_crop_id(crop_id)
        path = cls._index_path(norm_id)
        if not path.is_file():
            return None
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return ValueAdditionCropIndexResponse(**data)

    @classmethod
    def list_supported_crops(cls) -> List[str]:
        va_dir = settings.DATA_DIR / "reference" / "value_addition"
        return sorted(
            p.stem for p in va_dir.glob("crop_*.json")
        )

    @classmethod
    def get_pathway_detail(cls, crop_id: str, pathway_id: str) -> Optional[ValueAdditionPathwayDetailResponse]:
        norm_id = cls._normalize_crop_id(crop_id)
        va_dir = settings.DATA_DIR / "reference" / "value_addition"
        if norm_id != "crop_tomato":
            return None
        pathway_map = {
            "va_tomato_puree_01": va_dir / "tomato_puree.json",
            "va_tomato_paste_02": va_dir / "tomato_paste.json",
            "va_tomato_ketchup_03": va_dir / "tomato_ketchup.json",
            "va_tomato_dried_04": va_dir / "tomato_dried_products.json",
            "puree": va_dir / "tomato_puree.json",
            "paste": va_dir / "tomato_paste.json",
            "ketchup": va_dir / "tomato_ketchup.json",
            "dried": va_dir / "tomato_dried_products.json",
        }
        target_file = pathway_map.get(pathway_id.lower().strip())
        if not target_file or not target_file.is_file():
            return None
        with open(target_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return ValueAdditionPathwayDetailResponse(**data)

    @classmethod
    def get_all_pathway_details(cls, crop_id: str) -> List[ValueAdditionPathwayDetailResponse]:
        index = cls.get_index_for_crop(crop_id)
        if not index:
            return []
        out: List[ValueAdditionPathwayDetailResponse] = []
        for prod in index.supported_products:
            detail = cls.get_pathway_detail(crop_id, prod.pathway_id)
            if detail:
                out.append(detail)
        return out

    @classmethod
    def calculate(cls, payload: ProcessingCalculationRequest) -> ProcessingCalculationResponse:
        raw_qty = float(payload.raw_material_quantity_kg)
        wastage = float(payload.wastage_pct)
        if not 0 <= wastage < 100:
            raise ValueError("wastage_pct must be between 0 and less than 100.")

        ratio = payload.conversion_ratio
        if ratio is None:
            ratio_status = "PENDING_VERIFICATION"
            finished = None
        else:
            ratio_status = "USER_ENTERED"
            sellable_raw = raw_qty * (1 - wastage / 100)
            finished = round(sellable_raw * float(ratio), 4)
            if finished <= 0:
                raise ValueError("The conversion ratio and wastage leave no finished product.")

        raw_material_cost = round(float(payload.raw_material_cost_total), 2)
        processing_expenses = round(
            float(payload.processing_cost_total)
            + float(payload.labour_cost_total)
            + float(payload.electricity_cost_total)
            + float(payload.packaging_cost_total)
            + float(payload.transport_cost_total)
            + float(payload.other_cost_total),
            2,
        )
        total_investment = round(raw_material_cost + processing_expenses, 2)

        estimated_wastage_qty = round(raw_qty * wastage / 100, 4)

        gross_revenue = None
        net_return = None
        net_per_kg = None
        break_even = None
        if finished is not None and payload.selling_price_per_kg is not None:
            price = float(payload.selling_price_per_kg)
            gross_revenue = round(price * finished, 2)
            net_return = round(gross_revenue - total_investment, 2)
            net_per_kg = round(net_return / finished, 2)
            break_even = round(total_investment / finished, 2)

        assumptions = [
            f"Raw material quantity of {raw_qty:.2f} kg with {wastage:.2f}% wastage leaves "
            f"{raw_qty * (1 - wastage/100):.2f} kg of usable raw material.",
        ]
        if ratio is None:
            assumptions.append(
                "No conversion ratio was supplied, so the finished quantity cannot be computed. "
                "Enter your own ratio (output kg per kg of usable raw material) to complete the estimate."
            )
        else:
            assumptions.append(
                f"Conversion ratio of {ratio:.4f} kg finished per kg of usable raw material was "
                "entered by you and is not a verified yield."
            )
        assumptions.append(
            "Raw material cost, processing, labour, electricity, packaging, transport and other "
            "costs are treated as the full investment for this batch."
        )
        if estimated_wastage_qty > 0:
            assumptions.append(
                f"An estimated {estimated_wastage_qty:.2f} kg of raw material is treated as wastage."
            )
        if finished is not None and payload.selling_price_per_kg is None:
            assumptions.append(
                "No selling price was supplied, so gross revenue, net return and break-even price "
                "are not computed."
            )
        if net_return is not None and net_return < 0:
            assumptions.append(
                "At these inputs this batch returns a loss; the negative figure is shown rather "
                "than hidden."
            )

        return ProcessingCalculationResponse(
            raw_material_quantity_kg=round(raw_qty, 2),
            conversion_ratio_used=round(float(ratio), 4) if ratio is not None else None,
            conversion_ratio_status=ratio_status,
            finished_quantity_kg=round(finished, 4) if finished is not None else None,
            raw_material_cost=raw_material_cost,
            processing_expenses=processing_expenses,
            total_investment=total_investment,
            gross_revenue=gross_revenue,
            net_return=net_return,
            net_return_per_kg=net_per_kg,
            break_even_price_per_kg=break_even,
            estimated_wastage_quantity_kg=round(estimated_wastage_qty, 4),
            assumptions=assumptions,
            disclaimer=DISCLAIMER,
        )
