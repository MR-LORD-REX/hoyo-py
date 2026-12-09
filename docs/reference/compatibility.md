# Compatibility

This page records the runtime and dependency ranges for the current
`hoyo-py` release. The package currently supports Honkai: Star Rail only.

## Python

- Supported Python: `>=3.11`.
- Continuous integration validates Python 3.11, 3.12 and 3.13.

## Runtime dependencies

The package installs these runtime dependency ranges:

- `aiohttp>=3.10,<4`
- `pydantic>=2.9,<3`
- `python-dotenv>=1,<2`
- `platformdirs>=4,<5`

The ranges describe supported installation bounds. They are not a guarantee
that every possible combination has been exercised against every provider
response.

## Development dependencies

The `dev` extra provides the local validation toolchain:

- `pytest>=8`
- `pytest-asyncio>=0.24`
- `ruff>=0.11`
- `mypy>=1.15`
- `build>=1.2`

The `docs` extra provides:

- `mkdocs>=1.6,<2`
- `mkdocs-material>=9.6,<10`
- `mkdocstrings[python]>=0.29,<2`

## Region support

HSR region names and UID inference rules are documented in [HSR
regions](../games/hsr/regions.md). HoYoLAB uses international routing; HK/TW
UID inference is intentionally unsupported, and UIDs that cannot be inferred
require an explicit `Server` value. Enka showcase requests use the supplied
UID and do not require HoYoLAB cookies.

## Release status

The current package version is `0.1.0b1`. It is a beta release, so applications
should pin the package version and review the [changelog](https://github.com/MR-LORD-REX/hoyo-py/blob/main/CHANGELOG.md)
before upgrading.
