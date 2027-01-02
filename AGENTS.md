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

Style components with the `roast-*` style classes in
`com.inductiveautomation.perspective/style-classes/`. Do not put inline styles on
components. Use `stylesheet.css` only for what a style class cannot do, such as
`gap`.

When a view or script starts using a new tag, add that tag to the JSON in the
same commit.

The SQL in `roastery/services/db/init/` runs only on a database's first start. A
change to an existing table also needs a migration, so say so in the commit.

## Keep the app simple

Someone is holding a phone next to a hot roaster. Clear beats complete.

- The roast charts show bean temp, rate of rise and the RoR lead line. Any other
  line, panel or number starts off and gets a switch on the Settings Chart tab.
- A new setting goes in the tab it belongs to. Formulas, filters and axis options
  go under Advanced. Do not add a section to another tab for them.
- Describe a setting in one short sentence. Say what it does for the roast, not
  how it works or how Artisan does it.
- One screen has one job. Show planning before Charge, controls during the roast,
  and the summary after Drop.
- During a roast the phone is mostly a remote for the computer across the table.
  On a 390 by 664 phone, the bean temp, rate of rise, fan, heat and event buttons
  must fit together without scrolling. The chart goes below them. Look at the page
  at that size before you commit.

## Do not commit

- Python that builds, sets up or verifies the project, such as
  `build_*.py`, `setup_*.py` and `verify_*.py`. Keep it on your own machine.
- Anything under `roastery/project/`. That path is retired.
- Build logs, round notes or session write-ups. Put a short summary in the
  commit message.

`scripts/check-layout.sh` enforces this in pre-commit and on every push to
`main`. If it fails, remove the file. Do not change the check.

## Python for Ignition is Jython 2.7

Write code that is valid in both Python 2.7 and Python 3. The gateway runs
Jython 2.7, and ign-lint reads the same scripts as Python 3. So no f-strings,
type hints, `nonlocal` or keyword-only arguments, and always `print(...)` and
`except Error as e`.

| Hook | Checks |
| --- | --- |
| `ign-lint` | Views: naming, component references, polling and script errors |
| `jython` | Every library, view, tag and UDT script compiles in Jython 2.7 |
| `pylint-libraries` | Script libraries use no undefined names |
| `layout` | Files are where this page says |
| Others | JSON, YAML, Markdown, shell scripts, private keys and merge markers |

CI runs the same hooks. Only real breakage fails: bad syntax, undefined names and
references to missing components. Naming findings are advice and never block a
commit, so follow them where it makes sense. If a hook fails, fix the code.

## Before every commit

1. Pull `main` and edit the current files, not a saved copy.
2. Run `pre-commit run --all-files`.
