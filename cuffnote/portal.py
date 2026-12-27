"""ITEM-005 Clinician portal: warning about a stopped flagging service."""
from datetime import datetime, timedelta

HEARTBEAT_LIMIT = timedelta(minutes=2)
WARNING = "The flagging service is not running. New high readings have no flag."


class ClinicianPortal:
    def __init__(self, client, clock):
        self.client = client
        self.clock = clock

    def warning(self):
        """Return the warning text, or None if the flagging service runs (SRS-008)."""
        response = self.client.get("/flagging-status")
        if response.status_code != 200:
            return WARNING  # An unknown state counts as stopped.
        last = datetime.fromisoformat(response.json()["lastHeartbeatAt"])
        return WARNING if self.clock() - last >= HEARTBEAT_LIMIT else None
