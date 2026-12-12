"""Generate shared/openapi.json and shared/events.schema.json from the app."""

from __future__ import annotations

import json
from pathlib import Path

from app.main import create_app

SHARED = Path(__file__).resolve().parent.parent.parent / "shared"


def main() -> None:
    SHARED.mkdir(exist_ok=True)
    openapi = create_app().openapi()
    (SHARED / "openapi.json").write_text(json.dumps(openapi, indent=2), encoding="utf-8")
    # Event envelope schema is maintained alongside the contract doc.
    events = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "RealtimeEvent",
        "type": "object",
        "required": ["type", "flight_id", "seq", "ts", "payload"],
        "properties": {
            "type": {"type": "string"},
            "flight_id": {"type": "string"},
            "seq": {"type": "integer"},
            "ts": {"type": "string", "format": "date-time"},
            "payload": {"type": "object"},
        },
    }
    (SHARED / "events.schema.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
    print(f"contracts written to {SHARED}")


if __name__ == "__main__":
    main()
