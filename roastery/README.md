# Roastery

An Ignition 2027 Perspective console for running, logging and reviewing roasts
on a FreshRoast SR800, modeled on [Artisan](https://artisan-scope.org/). It
follows the layout of
[project-template](https://github.com/etknorr/project-template).

## Stack

- **gateway** - Ignition Maker gateway with bind-mounted `projects/` and
  `config/resources/`
- **db** - PostgreSQL database for batches and tag history
- **mqtt** - Mosquitto broker for the Pico W temperature feed
- **bootstrap** - One-time setup script (runs on first start)

The gateway is exposed via [Traefik](https://traefik.io/) at
`${GATEWAY_NAME}.localtest.me`. Traefik must be running before starting this
stack - see the [setup
guide](https://knorrlabs.github.io/ignition-guides/docs/getting-started/traefik).

## Quick Start

```shell
cd roastery
cp .env.example .env
docker compose up -d
```

Open `http://roastery.localtest.me/data/perspective/client/Roastery`. The
gateway starts with the project, tags, database connection and a simulated
roaster already in place, so there are no setup scripts to run. The gateway runs
in trial mode until a Maker license is activated.

The committed gateway settings connect to Postgres with the password in
`.env.example`. If you change `DB_PASSWORD`, change the `db-password` secret on
the gateway too.

## Version Control

| Directory | Contents |
| --- | --- |
| `services/ignition/projects/Roastery/` | Perspective views, style classes, named queries and script library |
| `services/ignition/config/resources/core/` | Shared gateway config: tags, UDTs, database, historian, theme |
| `services/ignition/config/resources/dev/` | Dev only config: the `RoasterSim` simulator device |
| `services/ignition/config/resources/prod/` | Prod only config: permissions, sign-in, Stoker API key and secret sources |
| `services/ignition/projects-prod/` | Prod only project files. Stoker adds them to the project, and they make the app require sign-in |
| `services/db/init/` | SQL that runs on the database's first start |
| `services/mqtt/` | Broker config |

Edit the project in the Designer. Changes appear in these directories with no
export step.

## Production

The gateway at `https://roastery.k3s.knorr.casa` runs in `prod` mode. Stoker syncs
it from `main` within a minute or two of a push. Its deployment lives in
`etknorr/homelab-k3s` under `workloads/roastery`.

The `prod` collection holds only a hash of the API key. The
secrets themselves come from SOPS in `etknorr/homelab`.

People sign in through Keycloak. Any user in the realm can open the app. Members of
the Keycloak group `admins` also get the gateway and the Designer. There are no
local users in production, because Ignition cannot ask them for a second factor and its
local login page stays reachable even when no button leads to it.

If Keycloak is down and you need the gateway, revert the commit that emptied
`config/resources/prod/ignition/user-source/default/users.json`, then revert that again
afterwards.

Two files in `projects-prod/` are named `data.bin` because Ignition only reads that
name. If `session-permissions` cannot be read, Ignition opens the app to everyone, so
check in a private window that it still asks you to sign in after changing it.

## Styling

- Colors, type, padding, borders and breakpoints live in the `roast-*`
  Perspective style classes.
- `stylesheet.css` holds only what a style class cannot express, such as gap and
  minimum sizes.
- Surface colors come from the session theme, so light and dark both work.

## Temperature Feed

The SR800 has one bean temperature probe. `ActiveSource` on the `RoastBatch` UDT
selects where it is read from:

- **Simulated** - the `RoasterSim` device, the default
- **WebSocket** - the Pico W monitor's socket feed
- **Mqtt** - the Pico W monitor's messages on the `mqtt` broker

The last two are tag slots. A gateway module or bridge has to write the feed
into them.

Rate of rise is calculated from that probe by the project library.
