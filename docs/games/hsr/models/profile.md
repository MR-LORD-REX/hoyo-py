# HSR profile and partial data

`fetch_profile` fetches a public overview and concurrently fetches five endgame
record summaries. Detailed floors/lineups are excluded from ordinary mode
summaries. Use the direct methods when you need the full records.

Each `Section[T]` carries one state:

- `available`: typed data was returned.
- `not_played`: the upstream response explicitly indicates no play/record.
- `unavailable`: the endpoint denies access or the record is inaccessible.
- `failed`: another typed API failure occurred for this section.

Unavailable data is never represented as a fabricated zero-star clear. Core
overview failures, authentication failures and verification challenges always
raise. `strict=True` raises for any mode failure. Unexpected programming errors
are not swallowed. Role labels can be absent if the public endpoints do not
provide them.

```python
from hoyo.games.hsr.models.profile import Profile


def summarize(profile: Profile) -> str:
    if profile.moc.data is None:
        return profile.moc.status
    return f"{profile.moc.data.stars} stars this period"
```

::: hoyo.games.hsr.models.profile
    options:
      members: [Profile, Section, EndgameSummary]
