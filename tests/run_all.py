#!/usr/bin/env python3
"""Run ALL project tests from the single /tests folder. Cross-platform (Windows/Linux/macOS).

Usage:
  python tests/run_all.py                 # lint + api + web + build  (the full gate)
  python tests/run_all.py --only api      # one step: lint | api | web | build | load
  python tests/run_all.py --only api -k seat_lock   # pytest -k expression
  python tests/run_all.py --load          # also run the 1000-user load smoke test

Logs: tests/reports/<step>.log   Summary: tests/reports/last-run.json
Exit code 0 only if every selected step passes.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Windows consoles default to cp1252; never crash on Unicode output from tools.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "tests" / "reports"
_VENV = ROOT / "backend" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PY = f'"{_VENV if _VENV.exists() else sys.executable}"'


def steps(k: str | None) -> dict[str, list[tuple[str, str]]]:
    kexpr = f' -k "{k}"' if k else ""
    return {
        "lint": [
            ("backend", f"{PY} -m ruff check ."),
            ("backend", f"{PY} -m mypy app"),
            (".", "npm run lint -w frontend"),
            ("frontend", "npx tsc --noEmit"),
        ],
        "api": [("backend", f"{PY} -m pytest -q --cov=app --cov-fail-under=80{kexpr}")],
        "web": [(".", "npm run test -w frontend -- --run" + (f' -t "{k}"' if k else ""))],
        "build": [
            (".", "npm run build -w frontend"),
            ("backend", f'{PY} -c "import app.main"'),
        ],
        "load": [("backend", f"{PY} -m locust -f ../tests/backend/load/locustfile.py --headless -u 1000 -r 100 -t 60s")],
    }


def run_step(name: str, cmds: list[tuple[str, str]]) -> dict:
    REPORTS.mkdir(parents=True, exist_ok=True)
    log = (REPORTS / f"{name}.log").open("w", encoding="utf-8")
    start, ok = time.time(), True
    for cwd, cmd in cmds:
        header = f"\n$ ({cwd}) {cmd}\n"
        print(header, end="")
        log.write(header)
        proc = subprocess.Popen(
            cmd, shell=True, cwd=ROOT / cwd, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
        )
        for line in proc.stdout:  # type: ignore[union-attr]
            line = line.encode(sys.stdout.encoding or "utf-8", errors="replace").decode(
                sys.stdout.encoding or "utf-8", errors="replace"
            )
            print(line, end="")
            log.write(line)
        if proc.wait() != 0:
            ok = False
            break  # stop this step at first failing command: fix it before going on
    log.close()
    return {"step": name, "ok": ok, "seconds": round(time.time() - start, 1), "log": f"tests/reports/{name}.log"}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--only", choices=["lint", "api", "web", "build", "load"])
    p.add_argument("--load", action="store_true", help="include load smoke test")
    p.add_argument("-k", help="filter tests by name expression")
    a = p.parse_args()

    all_steps = steps(a.k)
    selected = [a.only] if a.only else ["lint", "api", "web", "build"] + (["load"] if a.load else [])
    results = [run_step(n, all_steps[n]) for n in selected]

    print("\n================ TEST SUMMARY ================")
    for r in results:
        print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['step']:<6} {r['seconds']:>6}s   {r['log']}")
    failed = [r for r in results if not r["ok"]]
    (REPORTS / "last-run.json").write_text(json.dumps({"all_green": not failed, "results": results}, indent=2))
    if failed:
        print("\nNOT GREEN. Do not advance. Read the log, fix the root cause, re-run (see .agents/skills/run-tests/SKILL.md).")
        for r in failed:
            print(f" -> {r['log']}")
        return 1
    print("\nALL GREEN. You may proceed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
