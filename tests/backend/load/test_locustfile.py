"""Load smoke: verifies the locust profile is importable (no live server needed).

The 1000-user run itself is executed against the Docker stack via
`python tests/run_all.py --only load` and its results are recorded in docs/scaling.md.
"""

import importlib.util
from pathlib import Path

import pytest

LOCUST = Path(__file__).parent / "locustfile.py"


@pytest.mark.load
def test_locustfile_imports_and_exposes_user_class() -> None:
    spec = importlib.util.spec_from_file_location("locustfile", LOCUST)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    assert hasattr(module, "FlightBrowser")
    user = module.FlightBrowser
    # The profile must exercise search, seats, lock and occupancy.
    names = {name for name in dir(user) if not name.startswith("_")}
    assert {"search", "seat_map", "lock_and_release", "occupancy"} <= names
