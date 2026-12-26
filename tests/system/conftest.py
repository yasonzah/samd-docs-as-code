"""CuffNote with a simulated clock, and the link from each test to its test case."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

import samd
from cuffnote.access import AccessControl, Caller
from cuffnote.api import create_app
from cuffnote.flagging import CYCLE_SECONDS

OPENAPI = samd.read_yaml(Path(samd.ROOT) / "openapi" / "openapi.yaml")
START = datetime(2027, 1, 4, 8, 0, tzinfo=timezone.utc)
PATIENT = "11111111-1111-4111-8111-111111111111"
OTHER_PATIENT = "22222222-2222-4222-8222-222222222222"


def pytest_collection_modifyitems(items):
    """Write the test case ID into the JUnit report, where scripts/trace_results.py reads it."""
    for item in items:
        for marker in item.iter_markers("tc"):
            item.user_properties.append(("test_case", marker.args[0]))


def resolve(node):
    while "$ref" in node:
        target = OPENAPI
        for key in node["$ref"].removeprefix("#/").split("/"):
            target = target[key]
        node = target
    return node


def check_against_openapi(method, template, response):
    """Fail if the API description does not contain the status or the body."""
    responses = OPENAPI["paths"][template][method.lower()]["responses"]
    assert str(response.status_code) in responses, (
        f"{method} {template} returned undocumented status {response.status_code}")
    schema = resolve(responses[str(response.status_code)])["content"]["application/json"]["schema"]
    Draft202012Validator({**schema, "components": OPENAPI["components"]},
                         format_checker=FormatChecker()).validate(response.json())


class CheckedClient(TestClient):
    def request(self, method, url, **kwargs):
        response = super().request(method, url, **kwargs)
        template = str(url).replace(PATIENT, "{patientId}").replace(OTHER_PATIENT, "{patientId}")
        check_against_openapi(method, template, response)
        return response


class System:
    """The whole software system. Time passes only in `advance`."""

    def __init__(self):
        self.now = START
        self.flagging_runs = True
        access = AccessControl(
            tokens={
                "patient": Caller(PATIENT, "patient"),
                "other-patient": Caller(OTHER_PATIENT, "patient"),
                "clinician": Caller("clinician-1", "clinician"),
                "unassigned": Caller("clinician-2", "clinician"),
            },
            assignments={("clinician-1", PATIENT)})
        self.app = create_app(access, self.clock)

    def clock(self):
        return self.now

    def client(self, token):
        return CheckedClient(self.app, headers={"Authorization": f"Bearer {token}"})

    def advance(self, seconds):
        for _ in range(seconds):
            self.now += timedelta(seconds=1)
            elapsed = int((self.now - START).total_seconds())
            if self.flagging_runs and elapsed % CYCLE_SECONDS == 0:
                self.app.state.flagging.run_once(self.now)

    def send(self, systolic=120, diastolic=70, token="patient", patient=PATIENT, **changes):
        body = {"systolic": systolic, "diastolic": diastolic, "unit": "mmHg",
                "measuredAt": self.now.isoformat(), **changes}
        body = {key: value for key, value in body.items() if value is not None}
        return self.client(token).post(f"/patients/{patient}/readings", json=body)

    def readings(self, patient=PATIENT, token="patient"):
        return self.client(token).get(f"/patients/{patient}/readings").json()

    def flags(self):
        return self.client("clinician").get(f"/patients/{PATIENT}/flags").json()


@pytest.fixture
def system():
    return System()
