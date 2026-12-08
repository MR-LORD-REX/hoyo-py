from pydantic import BaseModel, ConfigDict, Field, field_validator

__all__ = ("Player", "PlayerStats")


class PlayerStats(BaseModel):
    """Collection and challenge values included in an Enka player profile.

    Attributes:
        achievement_count: Number of achievements reported for the profile.
        light_cone_count: Number of light cones reported for the profile.
        character_count: Number of characters reported for the profile.
        max_simulated_universe_world: Highest Simulated Universe world the player has unlocked
            (the maximum unlocked challenge; this value is a world, not a score).
        book_count: Number of readable books, when the profile includes this field.
        relic_count: Number of relics, when the profile includes this field.
        music_count: Number of music tracks, when the profile includes this field.
    """

    model_config = ConfigDict(populate_by_name=True, hide_input_in_errors=True)

    achievement_count: int = Field(0, alias="achievementCount")
    light_cone_count: int = Field(0, alias="equipmentCount")
    character_count: int = Field(alias="avatarCount")
    max_simulated_universe_world: int | None = Field(None, alias="maxRogueChallengeScore")

    # New after game version 2.2
    book_count: int | None = Field(None, alias="bookCount")
    relic_count: int | None = Field(None, alias="relicCount")
    music_count: int | None = Field(None, alias="musicCount")


class Player(BaseModel):
    """Public Enka player profile and profile-card data.

    Attributes:
        nickname: In-game player nickname.
        signature: Player profile signature; defaults to an empty string when absent.
        uid: HSR game UID returned by Enka.
        level: Trailblaze level.
        equilibrium_level: Equilibrium level, defaulting to zero when omitted.
        friend_count: Friend count reported by Enka, defaulting to zero when omitted.
        stats: Public collection counts and challenge values.
        personal_card_id: Personal profile card identifier, if set.
        birthday: Month-and-day value encoded by the provider, or None if unset.
        icon: Resolved player icon URL; empty when icon metadata is unavailable in best-effort mode.
    """

    model_config = ConfigDict(populate_by_name=True, hide_input_in_errors=True)

    nickname: str
    signature: str = ""
    uid: int
    level: int
    equilibrium_level: int = Field(0, alias="worldLevel")
    friend_count: int = Field(0, alias="friendCount")
    stats: PlayerStats = Field(alias="recordInfo")
    personal_card_id: int | None = Field(None, alias="personalCardId")
    birthday: int | None = None

    # The following fields are added in post-processing
    icon: str = Field("", alias="headIcon")

    @field_validator("icon", mode="before")
    @classmethod
    def _stringify_icon(cls, value: int) -> str:
        return str(value)
