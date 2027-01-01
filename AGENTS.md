# Agent instructions

Rules for every coding agent that works in this repository.

## Ignition changes are native files

The gateway reads `roastery/services/ignition/` directly and no setup script
runs. A change that only exists in a script never reaches the gateway.

| Change | Edit |
| --- | --- |
| View | `roastery/services/ignition/projects/Roastery/com.inductiveautomation.perspective/views/` |
| Script library | `roastery/services/ignition/projects/Roastery/ignition/script-python/` |
| Tag | `roastery/services/ignition/config/resources/core/ignition/tag-definition/` |
| UDT | `roastery/services/ignition/config/resources/core/ignition/tag-type-definition/` |
| Database table | `roastery/services/db/init/` |

When a view or script starts using a new tag, add that tag to the JSON in the
same commit.

The SQL in `roastery/services/db/init/` runs only on a database's first start. A
change to an existing table also needs a migration, so say so in the commit.

## Do not commit

- Python that builds, sets up or verifies the project, such as
  `build_*.py`, `setup_*.py` and `verify_*.py`. Keep it on your own machine.
- Anything under `roastery/project/`. That path is retired.
- Build logs, round notes or session write-ups. Put a short summary in the
  commit message.

`scripts/check-layout.sh` enforces this in pre-commit and on every push to
`main`. If it fails, remove the file. Do not change the check.

## Releases

A push to `main` that passes CI and changes `roastery/services/` becomes the
next version tag. Production runs tags only. CI waits five minutes before
tagging, so finish pushing a change within that time.

## Before every commit

1. Pull `main` and edit the current files, not a saved copy.
2. Run `pre-commit run --all-files`.
