"""Test cases for entering, storing, and reading blood pressure values."""
from datetime import timedelta

import pytest

from conftest import OTHER_PATIENT, PATIENT, START


@pytest.mark.tc("TC-001")
@pytest.mark.parametrize("field", ["systolic", "diastolic", "unit", "measuredAt"])
def test_missing_mandatory_field(system, field):
    response = system.send(**{field: None})
    assert response.status_code == 400
    assert response.json()["field"] == field
    assert system.readings() == []


@pytest.mark.tc("TC-002")
@pytest.mark.parametrize("values", [
    {"systolic": 50}, {"systolic": 300}, {"diastolic": 30}, {"diastolic": 200}])
def test_boundary_value_is_accepted(system, values):
    assert system.send(**values).status_code == 201
    assert len(system.readings()) == 1


@pytest.mark.tc("TC-002")
@pytest.mark.parametrize("field, value, permitted", [
    ("systolic", 49, "50 to 300 mmHg"), ("systolic", 301, "50 to 300 mmHg"),
    ("diastolic", 29, "30 to 200 mmHg"), ("diastolic", 201, "30 to 200 mmHg")])
def test_value_outside_the_range_is_rejected(system, field, value, permitted):
    response = system.send(**{field: value})
    assert response.status_code == 422
    assert response.json()["field"] == field
    assert response.json()["permittedRange"] == permitted
    assert system.readings() == []


@pytest.mark.tc("TC-003")
def test_reading_in_kpa_is_rejected(system):
    response = system.send(unit="kPa")
    assert response.status_code == 422
    assert response.json()["field"] == "unit"
    assert "mmHg" in response.json()["message"]
    assert system.readings() == []


@pytest.mark.tc("TC-004")
@pytest.mark.parametrize("token, patient", [
    ("patient", OTHER_PATIENT),
    ("clinician", PATIENT)])  # An assigned clinician reads data, but enters none.
def test_reading_for_another_patient_is_rejected(system, token, patient):
    assert system.send(token=token, patient=patient).status_code == 403
    assert system.readings(PATIENT, "patient") == []
    assert system.readings(OTHER_PATIENT, "other-patient") == []


@pytest.mark.tc("TC-005")
def test_newest_reading_comes_first(system):
    times = [START + timedelta(hours=hours) for hours in (2, 5, 1, 4)]
    for value, time in enumerate(times, start=101):
        system.send(systolic=value, measuredAt=time.isoformat())
    # An offset changes the text of a time value, but not the order: 08:30 UTC.
    system.send(systolic=105, measuredAt="2027-01-04T13:30:00+05:00")
    assert [r["systolic"] for r in system.readings()] == [102, 104, 101, 103, 105]


@pytest.mark.tc("TC-009")
@pytest.mark.parametrize("token", ["unassigned", "other-patient", "unknown"])
@pytest.mark.parametrize("resource", ["readings", "flags"])
def test_caller_without_permission_gets_no_data(system, token, resource):
    system.send(systolic=200)
    system.advance(60)
    response = system.client(token).get(f"/patients/{PATIENT}/{resource}")
    assert response.status_code == 403
    assert "200" not in response.text


@pytest.mark.tc("TC-009")
@pytest.mark.parametrize("token", ["unassigned", "patient"])
def test_only_the_assigned_clinician_sets_the_limit(system, token):
    limit = {"systolic": 299, "diastolic": 199}
    response = system.client(token).put(f"/patients/{PATIENT}/limit", json=limit)
    assert response.status_code == 403
    system.send(systolic=160)  # Above the default limit, below the refused one.
    system.advance(60)
    assert len(system.flags()) == 1
