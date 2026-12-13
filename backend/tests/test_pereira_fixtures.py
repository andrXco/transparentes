import csv
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.identity import SyntheticIdentity
from app.support_models import SupportInput

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pereira"
SOURCES = ("municipal.csv", "privada.csv")
IDENTITY_FIELDS = ("country", "document_type", "document_number")
SOURCE_FIELDS = ("organization_id", "system", "external_id")
PLACEHOLDER_MERCHANT = "00000000-0000-4000-8000-000000000000"


def read(name: str) -> list[dict[str, str]]:
    with (FIXTURES / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def validate(row: dict[str, str]) -> SyntheticIdentity:
    identity = SyntheticIdentity.model_validate({field: row[field] for field in IDENTITY_FIELDS})
    SupportInput.model_validate({
        "merchant_id": PLACEHOLDER_MERCHANT,
        "program_id": row["program_id"],
        "municipality": row["municipality"],
        "support_type": row["support_type"],
        "source": {field: row[field] for field in SOURCE_FIELDS},
        "occurred_at": row["occurred_at"],
    })
    return identity


def expected_rows() -> dict[tuple[str, int], dict[str, str]]:
    return {(row["source_file"], int(row["row"])): row for row in read("resultados-esperados.csv")}


def source_rows():
    for name in SOURCES:
        for number, row in enumerate(read(name), start=1):
            yield name, number, row


def test_every_source_row_has_an_expected_result():
    expected = expected_rows()
    keys = [(name, number) for name, number, _ in source_rows()]
    assert sorted(keys) == sorted(expected)
    for name, number, row in source_rows():
        assert expected[name, number]["external_id"] == row["external_id"]


@pytest.mark.parametrize(("name", "number", "row"), list(source_rows()))
def test_rows_validate_as_expected(name, number, row):
    expected = expected_rows()[name, number]
    if expected["first_import"] == "rejected":
        assert expected["error_code"] == "invalid_request"
        with pytest.raises(ValidationError):
            validate(row)
    else:
        identity = validate(row)
        assert identity.document_number == expected["identity"]


def test_rows_reference_their_own_programs():
    programs = {row["program_id"]: row["organization_id"] for row in read("programas.csv")}
    for _, _, row in source_rows():
        assert programs[row["program_id"]] == row["organization_id"]
        assert row["municipality"] == "66001"


def test_sources_are_independent_with_unique_origin_keys():
    organizations = {name: {row["organization_id"] for row in read(name)} for name in SOURCES}
    assert all(len(found) == 1 for found in organizations.values())
    assert organizations["municipal.csv"].isdisjoint(organizations["privada.csv"])

    origins = [tuple(row[field] for field in SOURCE_FIELDS) for _, _, row in source_rows()]
    assert len(origins) == len(set(origins))


def test_identities_are_synthetic():
    for _, _, row in source_rows():
        assert row["document_number"].strip().upper().startswith("DEMO-")


def test_expected_counts_match_the_cases():
    expected = expected_rows()
    accepted = [(name, row) for name, number, row in source_rows()
                if expected[name, number]["first_import"] == "created"]
    merchants = {validate(row).document_number for _, row in accepted}
    assert len(accepted) == 7
    assert len(merchants) == 5

    by_case: dict[str, list[str]] = {}
    for row in expected.values():
        by_case.setdefault(row["case"], []).append(row["identity"])
        if row["first_import"] == "created":
            assert row["repeat_import"] == "unchanged"
    assert by_case["duplicate_same_aid"] == ["DEMO-PEREIRA-01"] * 2
    assert by_case["compatible_supports"] == ["DEMO-PEREIRA-02"] * 2
    assert len(by_case["isolated_rejection"]) == 1


def test_duplicate_and_compatible_pairs_differ_by_support_type():
    rows = {name: read(name) for name in SOURCES}
    duplicate = (rows["municipal.csv"][0], rows["privada.csv"][0])
    compatible = (rows["municipal.csv"][1], rows["privada.csv"][1])

    assert validate(duplicate[0]) == validate(duplicate[1])
    assert duplicate[0]["support_type"] == duplicate[1]["support_type"]
    assert validate(compatible[0]) == validate(compatible[1])
    assert compatible[0]["support_type"] != compatible[1]["support_type"]
