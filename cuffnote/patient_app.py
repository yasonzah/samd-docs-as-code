"""ITEM-001 Patient app: state of the screen where the patient enters a reading."""
STATEMENT = "Not for emergencies. Call your local emergency number."
EMERGENCY_SYSTOLIC = 180
EMERGENCY_DIASTOLIC = 120


class EntryBlocked(Exception):
    """The patient has not confirmed the emergency statement."""


class EntryScreen:
    footer = STATEMENT  # Always visible on the screen (SRS-010).

    def __init__(self, client, patient_id):
        self.client = client
        self.patient_id = patient_id
        self.error = None
        self.emergency_statement = None  # Blocks the screen while it is set (SRS-012).

    def submit(self, systolic, diastolic, measured_at, unit="mmHg"):
        """Send a reading. Return True if the software stored it."""
        if self.emergency_statement:
            raise EntryBlocked(self.emergency_statement)
        # Before the request, so that a failed request cannot hide the statement.
        if systolic >= EMERGENCY_SYSTOLIC or diastolic >= EMERGENCY_DIASTOLIC:
            self.emergency_statement = STATEMENT
        response = self.client.post(f"/patients/{self.patient_id}/readings", json={
            "systolic": systolic, "diastolic": diastolic, "unit": unit,
            "measuredAt": measured_at.isoformat()})
        self.error = None if response.status_code == 201 else response.json()["message"]
        return self.error is None

    def confirm(self):
        self.emergency_statement = None
