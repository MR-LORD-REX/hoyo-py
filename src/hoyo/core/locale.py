"""Explicit provider language mappings."""

from enum import StrEnum

from .errors import ConfigurationError


class Language(StrEnum):
    """Supported languages; values are Enka asset-map keys."""

    ENGLISH = "en"
    RUSSIAN = "ru"
    VIETNAMESE = "vi"
    THAI = "th"
    PORTUGUESE = "pt"
    KOREAN = "ko"
    JAPANESE = "ja"
    INDONESIAN = "id"
    FRENCH = "fr"
    SPANISH = "es"
    GERMAN = "de"
    TRADITIONAL_CHINESE = "zh-tw"
    SIMPLIFIED_CHINESE = "zh-cn"

    @property
    def hoyolab(self) -> str:
        """Return the HoYoLAB language header."""
        return HOYOLAB_LANGUAGES[self]

    @classmethod
    def parse(cls, value: "Language | str") -> "Language":
        """Accept an enum, Enka key, or documented HoYoLAB locale."""
        normalized = str(value).lower().replace("_", "-")
        reverse = {code: language for language, code in HOYOLAB_LANGUAGES.items()}
        try:
            return reverse[normalized] if normalized in reverse else cls(normalized)
        except ValueError:
            raise ConfigurationError(
                "Unsupported language; use a documented Language value."
            ) from None


HOYOLAB_LANGUAGES: dict[Language, str] = dict(
    zip(
        Language,
        (
            "en-us",
            "ru-ru",
            "vi-vn",
            "th-th",
            "pt-pt",
            "ko-kr",
            "ja-jp",
            "id-id",
            "fr-fr",
            "es-es",
            "de-de",
            "zh-tw",
            "zh-cn",
        ),
        strict=True,
    )
)
