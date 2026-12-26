"""Test cases for the behavior of the patient app and the clinician portal."""
import pytest

from conftest import PATIENT
from cuffnote.patient_app import EntryBlocked, EntryScreen
from cuffnote.portal import ClinicianPortal

STATEMENT = "Not for emergencies. Call your local emergency number."


@pytest.fixture
def screen(system):
    return EntryScreen(system.client("patient"), PATIENT)


@pytest.mark.tc("TC-002")
def test_error_message_names_field_and_range(system, screen):
    assert not screen.submit(49, 70, system.now)
    assert "systolic" in screen.error and "50 to 300 mmHg" in screen.error


@pytest.mark.tc("TC-003")
def test_error_message_names_the_unit(system, screen):
    assert not screen.submit(120, 70, system.now, unit="kPa")
    assert "unit" in screen.error and "mmHg" in screen.error


@pytest.mark.tc("TC-008")
def test_warning_if_the_flagging_service_is_stopped(system):
    portal = ClinicianPortal(system.client("clinician"), system.clock)
    system.advance(600)
    assert portal.warning() is None

    system.flagging_runs = False
    system.advance(299)
    assert portal.warning() is None
    system.advance(1)
    assert "flagging service is not running" in portal.warning()


@pytest.mark.tc("TC-011")
@pytest.mark.parametrize("systolic, diastolic", [(180, 70), (130, 120)])
def test_emergency_statement_blocks_entries(system, screen, systolic, diastolic):
    assert screen.submit(systolic, diastolic, system.now)
    assert screen.emergency_statement == STATEMENT
    with pytest.raises(EntryBlocked):
        screen.submit(120, 70, system.now)
    assert len(system.readings()) == 1

    screen.confirm()
    assert screen.submit(120, 70, system.now)
    assert len(system.readings()) == 2


@pytest.mark.tc("TC-011")
def test_no_emergency_statement_below_the_values(system, screen):
    assert screen.submit(179, 119, system.now)
    assert screen.emergency_statement is None
