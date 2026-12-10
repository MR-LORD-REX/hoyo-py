__all__ = ("CharacterIcon", "LightConeIcon")


from pydantic import BaseModel, computed_field


class CharacterIcon(BaseModel):
    """URL builder for common artwork variants of an HSR character.

    Attributes:
        character_id: Exact character or character-form identifier used in the image URLs.
        round: Enka round portrait URL.
        gacha: Enka gacha splash-art URL.
        card: Project Yatta card portrait URL.
    """

    character_id: int

    @computed_field
    @property
    def round(self) -> str:
        """Character icon in round shape.

        e.g. https://enka.network/ui/hsr/SpriteOutput/AvatarRoundIcon/Avatar/1001.png
        """
        return f"https://enka.network/ui/hsr/SpriteOutput/AvatarRoundIcon/Avatar/{self.character_id}.png"

    @computed_field
    @property
    def gacha(self) -> str:
        """Character gacha splash art.

        e.g. https://enka.network/ui/hsr/SpriteOutput/AvatarDrawCard/1001.png
        """
        return f"https://enka.network/ui/hsr/SpriteOutput/AvatarDrawCard/{self.character_id}.png"

    @computed_field
    @property
    def card(self) -> str:
        """Character icon in card shape.

        Provided by Project Yatta.
        e.g. https://sr.yatta.moe/hsr/assets/UI//avatar/medium/1001.png
        """
        return f"https://sr.yatta.moe/hsr/assets/UI//avatar/medium/{self.character_id}.png"


class LightConeIcon(BaseModel):
    """URL builder for common artwork variants of an HSR light cone.

    Attributes:
        light_cone_id: Upstream light-cone identifier used in the image URLs.
        image: Enka light-cone artwork URL.
        item: Project Yatta light-cone item icon URL.
    """

    light_cone_id: int

    @computed_field
    @property
    def image(self) -> str:
        """Light cone icon image.

        e.g. https://enka.network/ui/hsr/SpriteOutput/LightConeFigures/20000.png
        """
        return f"https://enka.network/ui/hsr/SpriteOutput/LightConeFigures/{self.light_cone_id}.png"

    @computed_field
    @property
    def item(self) -> str:
        """Light cone icon item.

        Provided by Project Yatta.
        e.g. https://sr.yatta.moe/hsr/assets/UI//equipment/medium/20000.png
        """
        return f"https://sr.yatta.moe/hsr/assets/UI//equipment/medium/{self.light_cone_id}.png"
