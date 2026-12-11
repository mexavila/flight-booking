#!/usr/bin/env python3
"""Idempotent bootstrap (Windows/Linux/macOS): .env, Python venv + deps, npm deps, Docker services, DB schema + seed.
Skips whatever does not exist yet, so it is safe to run at any point of the project.

  python scripts/setup.py                  # everything possible
  python scripts/setup.py --only backend   # env | backend | frontend | services | db
  python scripts/setup.py --no-docker      # skip Docker (tests still run: SQLite + fakeredis)
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
VENV = BACKEND / ".venv"
VPY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def sh(cmd: str, cwd: Path = ROOT) -> None:
    print(f"\n$ ({cwd.name}) {cmd}")
    if subprocess.run(cmd, shell=True, cwd=cwd).returncode != 0:
        sys.exit(f"\nFAILED: {cmd}\nFix the cause (see .agents/skills/setup-environment/SKILL.md) and re-run.")


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def env(_: argparse.Namespace) -> None:
    example, target = ROOT / ".env.example", ROOT / ".env"
    if example.exists() and not target.exists():
        shutil.copy(example, target)
        print("created .env from .env.example")
    else:
        print("env: nothing to do")


def backend(_: argparse.Namespace) -> None:
    if not (BACKEND / "requirements.txt").exists():
        return print("backend: no requirements.txt yet, skipped")
    if not VPY.exists():
        sh(f'"{sys.executable}" -m venv .venv', BACKEND)
    sh(f'"{VPY}" -m pip install -r requirements.txt', BACKEND)


def frontend(_: argparse.Namespace) -> None:
    if not (ROOT / "frontend" / "package.json").exists():
        return print("frontend: no package.json yet, skipped")
    if not shutil.which("npm"):
        sys.exit("npm not found: install Node.js 20+ and re-run.")
    sh("npm install")


def services(a: argparse.Namespace) -> None:
    if not (ROOT / "docker-compose.yml").exists():
        return print("services: no docker-compose.yml yet, skipped")
    if a.no_docker or not shutil.which("docker"):
        return print("services: Docker not used/available. Tests still run (SQLite + fakeredis). "
                     "For manual dev provide Postgres+Redis (DATABASE_URL/REDIS_URL in .env).")
    sh("docker compose up -d postgres redis")
    for _ in range(60):
        if port_open(5432) and port_open(6379):
            return print("postgres:5432 and redis:6379 are up")
        time.sleep(1)
    sys.exit("services did not become ready in 60s: run `docker compose logs`.")


def db(_: argparse.Namespace) -> None:
    if not (BACKEND / "alembic.ini").exists():
        return print("db: no alembic.ini yet, skipped")
    if not port_open(5432):
        return print("db: Postgres not reachable on :5432, skipped (run --only services first)")
    py = VPY if VPY.exists() else Path(sys.executable)
    sh(f'"{py}" -m alembic upgrade head', BACKEND)
    if (BACKEND / "app" / "infrastructure" / "seed.py").exists():
        sh(f'"{py}" -m app.infrastructure.seed', BACKEND)


STEPS = {"env": env, "backend": backend, "frontend": frontend, "services": services, "db": db}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--only", choices=list(STEPS))
    p.add_argument("--no-docker", action="store_true")
    args = p.parse_args()
    for name in [args.only] if args.only else STEPS:
        print(f"\n=== {name} ===")
        STEPS[name](args)
    print("\nSETUP DONE")
