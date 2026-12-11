---
description: Autonomously execute ALL remaining steps of the current phase
---
Pre-approved. Execute every unfinished step of the CURRENT phase in `GUIA.md`, in order, without asking between steps:
analyze (brief) → branch check → tests in `/tests` → code → skill `run-tests` until ALL GREEN → tick `GUIA.md` + pointer + log → commit.
Stop only if: a test cannot be fixed after 3 different attempts, a decision outside `GUIA.md §3` is needed, or something requires asking per `setup-environment`.
At the phase end run the phase-gate manual verification description, report, and STOP before merging. $ARGUMENTS
