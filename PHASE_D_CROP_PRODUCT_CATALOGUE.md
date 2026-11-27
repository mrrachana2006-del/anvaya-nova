# PHASE D — CROP PRODUCT CATALOGUE

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Coverage (all 11 registered crops)

| Crop | Products |
| --- | --- |
| Wheat | Wheat flour, Semolina (suji), Wheat bran, Pasta, Bakery products |
| Rice | Rice flour, Flattened rice (poha), Puffed rice (murmura), Rice bran products |
| Maize | Corn flour, Maize starch, Corn grits, Animal feed |
| Ragi | Ragi flour, Ragi malt, Ragi biscuits, Ready-to-cook mixes |
| Tomato | Tomato puree, Tomato paste, Tomato ketchup, Dried tomato |
| Potato | Potato chips, Potato flakes, Potato starch, Frozen potato products |
| Onion | Onion powder, Onion flakes, Onion paste, Dehydrated onion |
| Ginger | Ginger powder, Ginger paste, Ginger pickle, Ginger candy, Dried ginger, Tea mix |
| Mango | Mango pulp, Mango juice, Mango pickle, Dried mango, Mango jam |
| Banana | Banana chips, Banana flour, Banana puree, Dried banana |
| Apple | Apple juice, Dried apple, Apple jam, Apple puree, Cider (where legally applicable) |

## Data status
- Tomato only: verified FSSAI statutory standards (existing `value_addition_index.json` + pathway files).
- All 11 crops: qualitative product catalogue in `crop_<crop>.json`, `verification_status = PENDING_VERIFICATION`, `provenance_type = ESTIMATE`.
- No conversion ratios, yields, costs, labour, energy or machinery prices are provided; the calculator requires the farmer's own assumption.

## Per-product fields
product_id, product_name, product_category, processing_method, required_raw_material,
required_raw_material_grade, equipment (indicative, empty), processing_stages, by_products,
packaging_options, storage_requirements, b2b_buyer_categories, b2c_channels,
conversion_ratio_status, conversion_ratio_note, verification_status, provenance_type,
source_name, source_url, collected_at, disclaimer.
PY