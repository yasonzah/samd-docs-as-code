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


@pytest.mark.tc("TC-012")
def test_readings_stored_while_the_service_is_stopped(system):
    system.flagging_runs = False
    for systolic in (135, 134, 160):
        system.send(systolic)
        system.advance(600)
    assert system.flags() == []

    system.flagging_runs = True
    system.advance(300)
    assert sorted(f["reading"]["systolic"] for f in system.flags()) == [135, 160]


@pytest.mark.tc("TC-012")
def test_no_second_flag_if_a_comparison_is_repeated(system):
    system.send(160)
    waiting = list(system.app.state.readings.queue)
    system.advance(60)
    # The service stopped after it created the flag and before it cleared the queue.
    system.app.state.readings.queue.extend(waiting)
    system.advance(60)
    assert len(system.flags()) == 1
