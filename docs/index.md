# hoyo-py

An async, typed Python library for HoYoLAB data and Enka public showcases.
The shared core handles credentials, HTTP, caching, errors and languages;
each supported game has its own clients, enums and return models.
Requires Python 3.11+ and is licensed under GPL-3.0-only.

Start with [Quickstart](guides/quickstart.md), then choose a
[supported game](games/index.md) for its public methods and return models.
The [shared reference](reference/core.md) covers configuration used across clients.

## Supported games

[Honkai: Star Rail](games/hsr/index.md) is currently implemented: HoYoLAB records,
owner notes/progress/builds, calendar schedules and Enka featured builds.
Additional games can reuse the shared core without mixing their models or docs.

This is a data library: it does not render cards, automate logins or renew cookies.
Owner methods require explicit per-call owner credentials. Enka clients do not
read HoYoLAB credentials.

## Installation

```sh
pip install hoyo-py
```

The current release is `0.1.0b2`. To contribute or validate changes, see the
[development guide](development/fixtures.md).
