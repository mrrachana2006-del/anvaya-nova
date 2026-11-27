"""
ANVAYA NOVA - Schema Validation Utility
Validates all local reference files and samples against their official JSON Schemas.
"""

import json
import os
import glob
import sys
from jsonschema import validate, ValidationError

def run_validation():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data")
    schemas_dir = os.path.join(data_dir, "schemas")

    schema_map = {
        "crop_reference.schema.json": [
            os.path.join(data_dir, "reference", "crops", "crop_*.json"),
            os.path.join(data_dir, "samples", "sample_crop_record.json")
        ],
        "grading_standard.schema.json": [
            os.path.join(data_dir, "reference", "grading", "official_agmark_standards.json"),
            os.path.join(data_dir, "reference", "grading", "research_reference_standards.json"),
            os.path.join(data_dir, "reference", "grading", "project_experimental_thresholds.json"),
            os.path.join(data_dir, "samples", "sample_grading_record.json")
        ],
        "post_harvest.schema.json": [
            os.path.join(data_dir, "reference", "post_harvest", "tomato_handling_and_storage.json"),
            os.path.join(data_dir, "samples", "sample_post_harvest_record.json")
        ],
        "market_record.schema.json": [
            os.path.join(data_dir, "samples", "sample_market_record.json"),
            os.path.join(data_dir, "samples", "sample_user_entered_record.json"),
            os.path.join(data_dir, "samples", "sample_unavailable_data_record.json")
        ],
        "value_addition.schema.json": [
            os.path.join(data_dir, "reference", "value_addition", "tomato_puree.json"),
            os.path.join(data_dir, "reference", "value_addition", "tomato_paste.json"),
            os.path.join(data_dir, "reference", "value_addition", "tomato_ketchup.json"),
            os.path.join(data_dir, "reference", "value_addition", "tomato_dried_products.json"),
            os.path.join(data_dir, "samples", "sample_value_addition_record.json")
        ],
        "lot_assessment.schema.json": [
            os.path.join(data_dir, "samples", "sample_lot_assessment_record.json")
        ]
    }

    total_checked = 0
    errors = []

    print("=" * 70)
    print("ANVAYA NOVA — Agricultural Data Foundation Schema Validation")
    print("=" * 70)

    for schema_file, target_patterns in schema_map.items():
        schema_path = os.path.join(schemas_dir, schema_file)
        if not os.path.exists(schema_path):
            errors.append(f"Missing Schema File: {schema_path}")
            continue

        with open(schema_path, "r", encoding="utf-8") as sf:
            schema = json.load(sf)

        for pat in target_patterns:
            matched_files = glob.glob(pat)
            for fpath in matched_files:
                rel_path = os.path.relpath(fpath, base_dir)
                try:
                    with open(fpath, "r", encoding="utf-8") as df:
                        data = json.load(df)
                    validate(instance=data, schema=schema)
                    total_checked += 1
                    print(f" [PASS] {rel_path} -> {schema_file}")
                except ValidationError as ve:
                    errors.append(f" [FAIL] {rel_path} -> {schema_file}: {ve.message}")
                except Exception as ex:
                    errors.append(f" [ERROR] {rel_path}: {str(ex)}")

    print("-" * 70)
    print(f"Validation Finished: {total_checked} files checked. Errors: {len(errors)}")
    print("=" * 70)

    if errors:
        for err in errors:
            print(err)
        sys.exit(1)
    else:
        print("ALL AGRICULTURAL DATA RECORDS ARE VALID AGAINST APPROVED SCHEMAS.")
        sys.exit(0)

if __name__ == "__main__":
    run_validation()

