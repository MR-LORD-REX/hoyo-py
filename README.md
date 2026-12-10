# hoyo-py

An async, typed Python library for HoYoLAB data and Enka public showcases.
Currently supports **Honkai: Star Rail**, with a shared core for future games.
Requires Python 3.11+.

## Installation

```sh
pip install hoyo-py
```

The current release is `0.1.0b2`; the Python import is `hoyo`.

## Basic usage

```python
import asyncio
from hoyo import Hoyo


async def main() -> None:
    async with Hoyo.EnkaHSR() as client:
        showcase = await client.fetch_characters("800000002")
        print([character.name for character in showcase.characters])


asyncio.run(main())
```

Replace the example UID with your target. Enka showcases need no cookies;
`Hoyo.HSR` provides cookie-authenticated HoYoLAB data. Owner methods require
explicit per-call owner cookies.

## Documentation

[Read the documentation](https://mr-lord-rex.github.io/hoyo-py/) for setup,
supported games, public methods, return models, languages and error handling.
[Source and issues](https://github.com/MR-LORD-REX/hoyo-py).

## Credits

- [HoYoLAB / HoYoverse](https://www.hoyolab.com/) for game data and artwork.
- [Enka.Network](https://enka.network/) and [enka-py](https://github.com/seriaati/enka-py)
  for public showcases and the locally adapted character models/calculations.
- [EnkaDBGenerator](https://github.com/pizza-studio/EnkaDBGenerator) and
  [enka-py-assets](https://github.com/seriaati/enka-py-assets) for game metadata.

Licensed under [GPL-3.0-only](LICENSE).
