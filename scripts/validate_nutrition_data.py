"""Validate data/sample/tkpi_2026_clean.csv using Great Expectations (FileDataContext).

Usage:
    Run from the project root:

        python scripts/validate_food_dataset.py
"""

import sys
from pathlib import Path

import great_expectations as gx
from great_expectations.data_context import FileDataContext


# Project configuration
ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "sample" / "tkpi_2026_clean.csv"
GX_DIR = ROOT / "gx"

EXPECTED_COLUMNS = [
    "food_code",
    "food_name",
    "food_type",
    "latin_name",
    "food_category",
    "basis_amount_g",
    "energy_kcal",
    "total_protein_g",
    "animal_protein_g",
    "plant_protein_g",
    "fat_g",
    "carbohydrate_g",
    "fiber_g",
]


def get_or_create_context(project_root: Path) -> FileDataContext:
    """Load existing GX FileDataContext or initialize a new one at project root."""
    if (project_root / "gx").exists():
        return gx.get_context(project_root_dir=str(project_root))
    return FileDataContext.create(project_root_dir=str(project_root))


def validate_dataset(csv_path: Path) -> bool:
    """Run Great Expectations validation using FileDataContext and Validator."""
    if not csv_path.exists():
        sys.exit(f"Dataset not found: {csv_path}")

    # 1. Create or load FileDataContext at project root (`./gx`)
    context = get_or_create_context(ROOT)

    # 2. Register Pandas datasource (idempotent across reruns)
    datasource_name = "tkpi_2026"
    datasource = context.sources.add_or_update_pandas(datasource_name)

    # 3. Register CSV data asset
    asset_name = "clean_2026"
    asset = datasource.add_csv_asset(
        asset_name,
        filepath_or_buffer=csv_path,
    )

    # 4. Build batch request
    batch_request = asset.build_batch_request()

    # 5. Create or update expectation suite
    expectation_suite_name = "expectation-tkpi_2026"
    context.add_or_update_expectation_suite(expectation_suite_name)

    # 6. Create validator
    validator = context.get_validator(
        batch_request=batch_request,
        expectation_suite_name=expectation_suite_name,
    )

    # ------------------------------------------------------------------
    # 7. Define Expectations
    # ------------------------------------------------------------------

    # A. Table & column schema
    validator.expect_table_row_count_to_be_between(min_value=1)
    validator.expect_table_columns_to_match_ordered_list(
        column_list=EXPECTED_COLUMNS
    )

    # B. Primary key (`food_code`) integrity
    validator.expect_column_values_to_not_be_null(column="food_code")
    validator.expect_column_values_to_be_unique(column="food_code")

    # C. Core metadata
    validator.expect_column_values_to_not_be_null(column="food_name")
    validator.expect_column_values_to_not_be_null(column="food_category")
    validator.expect_column_values_to_be_in_set(
        column="food_type",
        value_set=["Mentah", "Olahan"],
    )

    # D. Basis amount standardization
    validator.expect_column_values_to_not_be_null(column="basis_amount_g")

    # E. Nutrient bounds
    validator.expect_column_values_to_be_between(
        column="energy_kcal",
        min_value=0,
        max_value=1000,
    )

    # F. Cross-column consistency: total_protein_g >= animal_protein_g & plant_protein_g
    validator.expect_column_pair_values_A_to_be_greater_than_B(
        column_A="total_protein_g",
        column_B="animal_protein_g",
        or_equal=True,
        ignore_row_if="either_value_is_missing",
    )
    validator.expect_column_pair_values_A_to_be_greater_than_B(
        column_A="total_protein_g",
        column_B="plant_protein_g",
        or_equal=True,
        ignore_row_if="either_value_is_missing",
    )

    # 8. Save expectation suite to `gx/expectations/` and execute validation
    validator.save_expectation_suite(discard_failed_expectations=False)
    results = validator.validate()

    # Optional: build HTML Data Docs inside `gx/uncommitted/data_docs/`
    context.build_data_docs()

    # ------------------------------------------------------------------
    # 9. Print readable validation summary
    # ------------------------------------------------------------------
    print("=" * 68)
    print("NUTRICARE AI - GREAT EXPECTATIONS VALIDATION")
    print("=" * 68)
    print(f"Dataset       : {csv_path.name}")
    print(f"GX Folder     : {GX_DIR}")
    print(f"Suite Name    : {expectation_suite_name}")
    print(f"Overall Pass  : {results.success}")
    print("-" * 68)

    failed_results = []
    for res in results.results:
        exp_type = res.expectation_config.expectation_type
        kwargs = res.expectation_config.kwargs
        target = kwargs.get("column") or kwargs.get("column_A") or "table"
        status = "PASS" if res.success else "FAIL"
        print(f"[{status}] {exp_type:<54} ({target})")

        if not res.success:
            failed_results.append((exp_type, target, res.result))

    print("=" * 68)

    if not results.success:
        print("\nFAILED EXPECTATION DETAILS:")
        for exp_type, target, detail in failed_results:
            print(f"- {exp_type} on '{target}':")
            print(f"  Unexpected count : {detail.get('unexpected_count')}")
            print(f"  Sample values    : {detail.get('partial_unexpected_list')}")
        return False

    return True


def main():
    is_valid = validate_dataset(CSV_PATH)
    if not is_valid:
        sys.exit("\nValidation FAILED. Fix dataset issues before importing to PostgreSQL.")
    print("\nValidation PASSED. Dataset is ready for PostgreSQL import.")


if __name__ == "__main__":
    main()
