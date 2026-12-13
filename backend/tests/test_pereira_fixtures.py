import csv
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.identity import SyntheticIdentity
from app.support_models import SupportInput

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
CITIES = {"pereira": "66001", "cali": "76001", "manizales": "17001"}
SOURCES = ("municipal.csv", "privada.csv")
IDENTITY_FIELDS = ("country", "document_type", "document_number")
SOURCE_FIELDS = ("organization_id", "system", "external_id")
PLACEHOLDER_MERCHANT = "00000000-0000-4000-8000-000000000000"


def read(name: str, city: str = "pereira") -> list[dict[str, str]]:
    with (FIXTURES / city / name).open(encoding="utf-8", newline="") as handle:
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


def expected_rows(city: str = "pereira") -> dict[tuple[str, int], dict[str, str]]:
    return {(row["source_file"], int(row["row"])): row for row in read("resultados-esperados.csv", city)}


def source_rows(city: str = "pereira"):
    for name in SOURCES:
        for number, row in enumerate(read(name, city), start=1):
            yield name, number, row


@pytest.mark.parametrize("city", CITIES)
def test_every_source_row_has_an_expected_result(city):
    expected = expected_rows(city)
    keys = [(name, number) for name, number, _ in source_rows(city)]
    assert sorted(keys) == sorted(expected)
    for name, number, row in source_rows(city):
        assert expected[name, number]["external_id"] == row["external_id"]


@pytest.mark.parametrize(
    ("city", "name", "number", "row"),
    [(city, name, number, row) for city in CITIES for name, number, row in source_rows(city)],
)
def test_rows_validate_as_expected(city, name, number, row):
    expected = expected_rows(city)[name, number]
    if expected["first_import"] == "rejected":
        assert expected["error_code"] == "invalid_request"
        with pytest.raises(ValidationError):
            validate(row)
    else:
        identity = validate(row)
        assert identity.document_number == expected["identity"]


@pytest.mark.parametrize("city", CITIES)
def test_rows_reference_their_own_programs(city):
    programs = {row["program_id"]: row["organization_id"] for row in read("programas.csv", city)}
    for _, _, row in source_rows(city):
        assert programs[row["program_id"]] == row["organization_id"]
        assert row["municipality"] == CITIES[city]


@pytest.mark.parametrize("city", CITIES)
def test_sources_are_independent_with_unique_origin_keys(city):
    organizations = {name: {row["organization_id"] for row in read(name, city)} for name in SOURCES}
    assert all(len(found) == 1 for found in organizations.values())
    assert organizations["municipal.csv"].isdisjoint(organizations["privada.csv"])

    origins = [tuple(row[field] for field in SOURCE_FIELDS) for _, _, row in source_rows(city)]
    assert len(origins) == len(set(origins))


@pytest.mark.parametrize("city", CITIES)
def test_identities_are_synthetic(city):
    for _, _, row in source_rows(city):
        assert row["document_number"].strip().upper().startswith("DEMO-")


def test_expected_counts_match_the_cases():
    expected = expected_rows()
    accepted = [(name, row) for name, number, row in source_rows()
                if expected[name, number]["first_import"] == "created"]
    merchants = {validate(row).document_number for _, row in accepted}
    assert len(accepted) == 15
    assert len(merchants) == 10

    by_case: dict[str, list[str]] = {}
    for row in expected.values():
        by_case.setdefault(row["case"], []).append(row["identity"])
        if row["first_import"] == "created":
            assert row["repeat_import"] == "unchanged"
    assert by_case["duplicate_same_aid"] == ["DEMO-PEREIRA-01"] * 2
    assert by_case["duplicate_same_entity"] == ["DEMO-PEREIRA-07"] * 2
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


# D6: a cell is published with at least 5 deliveries from at least 5 distinct merchants.
MINIMUM = 5
DELIVERY_FIELDS = ("organization_id", "system", "external_id")


def deliveries(city: str = "pereira") -> dict[tuple[str, str, str], dict[str, str]]:
    rows = read("entregas.csv", city)
    keys = [tuple(row[field] for field in DELIVERY_FIELDS) for row in rows]
    assert len(keys) == len(set(keys))
    return dict(zip(keys, rows))


def imported(city: str = "pereira") -> dict[tuple[str, str, str], tuple[str, dict[str, str]]]:
    expected = expected_rows(city)
    return {
        tuple(row[field] for field in SOURCE_FIELDS): ((name, number), row)
        for name, number, row in source_rows(city)
        if expected[name, number]["first_import"] == "created"
    }


def delivered_cells(city: str = "pereira") -> dict[tuple[str, str, str], dict]:
    sources = imported(city)
    cells: dict[tuple[str, str, str], dict] = {}
    for key, delivery in deliveries(city).items():
        _, row = sources[key]
        delivered_at = datetime.fromisoformat(delivery["delivered_at"]).astimezone(UTC)
        amount = int(delivery["corrected_amount_cop"] or delivery["amount_cop"])
        cell = cells.setdefault(
            (row["municipality"], delivered_at.strftime("%Y-%m"), row["support_type"]),
            {"count": 0, "merchants": set(), "amount_cop": 0},
        )
        cell["count"] += 1
        cell["merchants"].add(validate(row).document_number)
        cell["amount_cop"] += amount
    return cells


@pytest.mark.parametrize("city", CITIES)
def test_deliveries_reference_created_supports_and_match_expected_rows(city):
    sources, expected = imported(city), expected_rows(city)
    planned = deliveries(city)
    assert set(planned) <= set(sources)
    for key, (position, row) in sources.items():
        result = expected[position]
        delivery = planned.get(key)
        assert result["delivery"] == ("delivered" if delivery else "not_delivered")
        if delivery:
            delivered_at = datetime.fromisoformat(delivery["delivered_at"])
            assert delivered_at.tzinfo is not None
            assert delivered_at > datetime.fromisoformat(row["occurred_at"])
            effective = delivery["corrected_amount_cop"] or delivery["amount_cop"]
            assert result["effective_amount_cop"] == effective
            assert result["cell"] == f"{delivered_at.astimezone(UTC):%Y-%m}/{row['support_type']}"


def test_open_duplicates_are_not_delivered_and_delivered_ones_are_resolved():
    expected, planned = expected_rows(), deliveries()
    for key, (position, _) in imported().items():
        if expected[position]["duplicate_check"] != "review_required":
            assert not planned.get(key, {}).get("duplicate_resolution")
        elif key in planned:
            assert planned[key]["duplicate_resolution"].strip()
    for case in ("duplicate_same_aid", "duplicate_same_entity"):
        outcomes = sorted(row["delivery"] for row in expected.values() if row["case"] == case)
        assert outcomes == ["delivered", "not_delivered"]


def test_duplicate_cases_cover_same_and_different_entities():
    rows = {(name, number): row for name, number, row in source_rows()}
    same_aid = [row for (name, number), row in rows.items() if expected_rows()[name, number]["case"] == "duplicate_same_aid"]
    same_entity = [row for (name, number), row in rows.items() if expected_rows()[name, number]["case"] == "duplicate_same_entity"]
    for pair, same_organization in ((same_aid, False), (same_entity, True)):
        first, second = pair
        assert validate(first) == validate(second) and first["support_type"] == second["support_type"]
        assert (first["organization_id"] == second["organization_id"]) is same_organization
        gap = abs(datetime.fromisoformat(first["occurred_at"]) - datetime.fromisoformat(second["occurred_at"]))
        assert gap <= timedelta(days=30)


def test_repeated_merchants_in_one_cell_stay_outside_the_duplicate_window():
    by_merchant: dict[tuple[str, str], list[datetime]] = {}
    expected = expected_rows()
    for name, number, row in source_rows():
        if expected[name, number]["case"] == "suppressed_by_merchants":
            by_merchant.setdefault((validate(row).document_number, row["support_type"]), []).append(
                datetime.fromisoformat(row["occurred_at"]))
    assert any(len(dates) > 1 for dates in by_merchant.values())
    for dates in by_merchant.values():
        for first, second in zip(sorted(dates), sorted(dates)[1:]):
            assert second - first > timedelta(days=30)


def test_correction_replaces_the_amount_instead_of_adding_it():
    corrected = [row for row in read("entregas.csv") if row["corrected_amount_cop"]]
    assert len(corrected) == 1
    row, = corrected
    assert row["correction_reason"].strip()
    assert datetime.fromisoformat(row["corrected_at"]) > datetime.fromisoformat(row["delivered_at"])
    bono = delivered_cells()["66001", "2026-11", "bono"]
    assert bono["amount_cop"] == sum(
        int(item["corrected_amount_cop"] or item["amount_cop"])
        for item in read("entregas.csv") if item["external_id"] in {
            "MUN-PEI-0001", "MUN-PEI-0002", "MUN-PEI-0003", "MUN-PEI-0004", "MUN-PEI-0005", "FCD-2026-103",
        }
    )


@pytest.mark.parametrize("city", CITIES)
def test_expected_cells_cover_publication_and_suppression(city):
    cells = delivered_cells(city)
    expected = read("celdas-esperadas.csv", city)
    assert {(row["municipality"], row["period"], row["support_type"]) for row in expected} == set(cells)
    reasons = set()
    for row in expected:
        cell = cells[row["municipality"], row["period"], row["support_type"]]
        assert (int(row["count"]), int(row["merchant_count"]), int(row["amount_cop"])) == (
            cell["count"], len(cell["merchants"]), cell["amount_cop"])
        published = cell["count"] >= MINIMUM and len(cell["merchants"]) >= MINIMUM
        assert row["published"] == str(published).lower()
        if cell["count"] < MINIMUM:
            reason = "count_below_threshold"
        elif len(cell["merchants"]) < MINIMUM:
            reason = "merchants_below_threshold"
        else:
            reason = ""
        assert row["reason"] == reason
        reasons.add(reason)
    required_reasons = {"", "count_below_threshold"}
    if city == "pereira":
        required_reasons.add("merchants_below_threshold")
    assert reasons == required_reasons
    assert len({(row["municipality"], row["period"]) for row in expected}) == 1


@pytest.mark.parametrize(("city", "municipal_count"), [("cali", 5), ("manizales", 6)])
def test_new_city_import_and_repeat_counts(city, municipal_count):
    expected = expected_rows(city)
    for name, count in (("municipal.csv", municipal_count), ("privada.csv", 2)):
        results = [row for (filename, _), row in expected.items() if filename == name]
        assert len(results) == count
        assert {(row["first_import"], row["repeat_import"], row["error_code"]) for row in results} == {
            ("created", "unchanged", ""),
        }


def test_intermunicipal_duplicate_and_compatible_support():
    duplicate_rows = {}
    compatible_rows = []
    cities = ("cali", "manizales")
    for city in cities:
        expected = expected_rows(city)
        for filename, number, row in source_rows(city):
            result = expected[filename, number]
            if result["case"] == "duplicate_intermunicipal":
                assert city not in duplicate_rows
                assert result["duplicate_check"] == "review_required"
                key = tuple(row[field] for field in SOURCE_FIELDS)
                duplicate_rows[city] = (row, deliveries(city).get(key))
            elif result["case"] == "compatible_supports":
                assert result["duplicate_check"] == "clear"
                assert result["delivery"] == "delivered"
                compatible_rows.append(row)

    assert set(duplicate_rows) == set(cities)
    (cali, cali_delivery), (manizales, manizales_delivery) = (
        duplicate_rows[city] for city in cities
    )
    assert cali["municipality"] != manizales["municipality"]
    assert cali["organization_id"] != manizales["organization_id"]
    assert validate(cali) == validate(manizales)
    assert cali["support_type"] == manizales["support_type"]
    assert abs(datetime.fromisoformat(cali["occurred_at"]) -
               datetime.fromisoformat(manizales["occurred_at"])) <= timedelta(days=30)
    assert cali_delivery and cali_delivery["duplicate_resolution"].strip()
    assert manizales_delivery is None

    compatible, = compatible_rows
    assert validate(compatible) == validate(cali)
    assert compatible["support_type"] != cali["support_type"]
