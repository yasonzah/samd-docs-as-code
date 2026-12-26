"""Start the demonstration on this computer: python -m cuffnote"""
import threading
import time

import uvicorn

from cuffnote.access import AccessControl, Caller
from cuffnote.api import create_app, utc_now
from cuffnote.flagging import CYCLE_SECONDS

PATIENT = "11111111-1111-4111-8111-111111111111"
PORT = 8765


def run_flagging(service):
    while True:
        time.sleep(CYCLE_SECONDS)
        service.run_once(utc_now())


def main():
    app = create_app(AccessControl(tokens={"demo": Caller(PATIENT, "patient")}))
    threading.Thread(target=run_flagging, args=[app.state.flagging], daemon=True).start()
    print(f"Open http://127.0.0.1:{PORT}/entry#patient={PATIENT}&token=demo")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
