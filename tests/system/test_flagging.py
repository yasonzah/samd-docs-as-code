"""Test cases for flags, limits, and a stopped flagging service."""
from datetime import datetime, timedelta

import pytest

from conftest import PATIENT


@pytest.mark.tc("TC-006")
@pytest.mark.parametrize("systolic, diastolic, flags", [
    (150, 70, 1), (149, 70, 0), (120, 95, 1), (120, 94, 0)])
def test_flag_at_the_limit(system, systolic, diastolic, flags):
    system.client("clinician").put(f"/patients/{PATIENT}/limit",
                                   json={"systolic": 150, "diastolic": 95})
    system.advance(1)  # Just after a run, so the reading waits for a full cycle.
    stored = system.now
    system.send(systolic, diastolic)
    system.advance(60)
    result = system.flags()
    assert len(result) == flags
    for flag in result:
        delay = datetime.fromisoformat(flag["createdAt"]) - stored
        assert delay <= timedelta(seconds=60)


@pytest.mark.tc("TC-007")
@pytest.mark.parametrize("systolic, diastolic, flags", [
    (135, 70, 1), (134, 70, 0), (120, 85, 1), (120, 84, 0)])
def test_default_limits(system, systolic, diastolic, flags):
    system.send(systolic, diastolic)
    system.advance(60)
    assert len(system.flags()) == flags
