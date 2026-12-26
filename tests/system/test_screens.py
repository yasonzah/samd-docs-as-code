"""Test cases for the entry screen, in a real browser, and for the clinician portal."""
import os
import threading
import time

import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright

from conftest import PATIENT
from cuffnote.portal import ClinicianPortal

STATEMENT = "Not for emergencies. Call your local emergency number."
SCREENS = {"small phone": (320, 568), "small phone, landscape": (568, 320),
           "phone": (390, 844), "computer": (1280, 720)}


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        # CUFFNOTE_BROWSER names an installed Chromium. Without it, Playwright uses its own.
        browser = playwright.chromium.launch(
            executable_path=os.environ.get("CUFFNOTE_BROWSER"))
        yield browser
        browser.close()


@pytest.fixture
def address(system):
    """Serve the software of this test on a free port."""
    server = uvicorn.Server(uvicorn.Config(system.app, port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert thread.is_alive() and time.monotonic() < deadline, "the server did not start"
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}/entry#patient={PATIENT}&token=patient"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture
def page(browser, address):
    context = browser.new_context(viewport={"width": 390, "height": 844})
    page = context.new_page()
    page.goto(address)
    yield page
    context.close()


def enter(page, systolic, diastolic):
    page.get_by_label("Systolic").fill(str(systolic))
    page.get_by_label("Diastolic").fill(str(diastolic))
    page.get_by_role("button", name="Save").click()


@pytest.mark.tc("TC-002")
def test_error_message_names_field_and_range(system, page):
    enter(page, 49, 70)
    expect(page.get_by_role("status")).to_contain_text("systolic")
    expect(page.get_by_role("status")).to_contain_text("50 to 300 mmHg")
    assert system.readings() == []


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


@pytest.mark.tc("TC-010")
@pytest.mark.parametrize("size", SCREENS)
def test_statement_is_visible_without_scrolling(page, size):
    width, height = SCREENS[size]
    page.set_viewport_size({"width": width, "height": height})
    statement = page.locator("#statement")
    expect(statement).to_have_text(STATEMENT)
    expect(statement).to_be_visible()
    expect(statement).to_be_in_viewport(ratio=1)
    assert page.evaluate("scrollY") == 0
    # Nothing covers the text: each corner and the center belong to the statement.
    assert statement.evaluate("""element => {
        const box = element.getBoundingClientRect();
        const points = [[box.left + 1, box.top + 1], [box.right - 1, box.top + 1],
                        [box.left + 1, box.bottom - 1], [box.right - 1, box.bottom - 1],
                        [(box.left + box.right) / 2, (box.top + box.bottom) / 2]];
        return points.every(([x, y]) => document.elementFromPoint(x, y) === element);
    }""")


@pytest.mark.tc("TC-011")
@pytest.mark.parametrize("systolic, diastolic", [(180, 70), (130, 120)])
def test_emergency_statement_blocks_entries(system, page, systolic, diastolic):
    enter(page, systolic, diastolic)
    dialog = page.get_by_role("alertdialog")
    expect(dialog).to_contain_text(STATEMENT)
    expect(page.get_by_role("status")).to_contain_text("Saved")
    assert len(system.readings()) == 1

    for _ in range(2):  # The second pass checks that a reload does not remove the block.
        expect(dialog).to_be_visible()
        expect(page.get_by_label("Systolic")).to_be_disabled()
        expect(page.get_by_role("button", name="Save")).to_be_disabled()
        page.reload()

    dialog.get_by_role("button").click()
    expect(dialog).to_be_hidden()
    enter(page, 120, 70)
    expect(page.get_by_role("status")).to_contain_text("Saved: 120/70")
    assert len(system.readings()) == 2


@pytest.mark.tc("TC-011")
def test_emergency_statement_appears_without_a_connection(page):
    page.context.set_offline(True)
    enter(page, 180, 70)
    expect(page.get_by_role("alertdialog")).to_contain_text(STATEMENT)
    expect(page.get_by_role("status")).to_contain_text("Not saved")


@pytest.mark.tc("TC-011")
def test_no_emergency_statement_below_the_values(page):
    enter(page, 179, 119)
    expect(page.get_by_role("status")).to_contain_text("Saved: 179/119")
    expect(page.get_by_role("alertdialog")).to_be_hidden()
