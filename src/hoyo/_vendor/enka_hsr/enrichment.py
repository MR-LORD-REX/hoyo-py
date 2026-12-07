from __future__ import annotations
import logging
from typing import Any
from .calc import LayerGenerator, PropState
from .enums import Element, Path, StatType, TraceType
from .character import Character, LightCone, Relic, Trace, Eidolon, Stat
from .icon import CharacterIcon, LightConeIcon
from .player import Player

logger = logging.getLogger("hoyo.enka.parser")
AssetKeyError = KeyError


class EnkaEnrichment:
    def __init__(self, assets: Any, text_map: Any) -> None:
        self._assets = assets
        self._text_map = text_map
        self._use_enka_icons = True
        self._missing_assets = False

    def _post_process_relic(self, relic: Relic) -> None:
        text_map = self._text_map

        try:
            relic_data = self._assets.relic_data[str(relic.id)]
            relic.icon = self._get_icon(relic_data["Icon"])
            relic.rarity = relic_data["Rarity"]
            relic.set_id = relic_data["SetID"]

            relic_set_data = self._assets.relic_set_data[str(relic.set_id)]
            relic.set_name = text_map[relic_set_data["name"]]

            for stat in relic.stats:
                stat.name = text_map[stat.type.value]
                stat.icon = self._get_icon(
                    self._assets.property_config_data[stat.type.value], enka=self._use_enka_icons
                )
        except AssetKeyError:
            logger.error(f"Relic data not found for {relic.id}, consider calling update_assets()")
            self._missing_assets = True

    def _post_process_light_cone(self, light_cone: LightCone) -> None:
        text_map = self._text_map
        light_cone.icon = LightConeIcon(light_cone_id=light_cone.id)

        try:
            data = self._assets.light_cones_data[str(light_cone.id)]

            light_cone.name = text_map[data["EquipmentName"]["Hash"]]
            light_cone.rarity = data["Rarity"]
            light_cone.path = Path(data["AvatarBaseType"])

            for stat in light_cone.stats:
                stat.name = text_map[stat.type.value]
                stat.icon = self._get_icon(
                    self._assets.property_config_data[stat.type.value], enka=self._use_enka_icons
                )
        except AssetKeyError:
            logger.error(
                f"Light cone data not found for {light_cone.id}, consider calling update_assets()"
            )
            self._missing_assets = True

    def _post_process_trace(self, trace: Trace, unlocked_eidolon_ids: list[int]) -> None:
        skill_data = self._assets.skill_data
        skill_tree_data = self._assets.skill_tree_data

        try:
            tree_data = skill_tree_data[str(trace.id)]
        except AssetKeyError:
            logger.error(f"Trace data not found for {trace.id}, consider calling update_assets()")
            self._missing_assets = True
            return

        try:
            data = skill_data[str(trace.id)]
        except AssetKeyError:
            # No logging error here because the data is partially incomplete, I can't find data
            # for traces of characters with Enhancement, like Sparkle's Almanac.
            pass
        else:
            trace.name = self._text_map[data["name"]]
            trace.description = self._text_map[data["desc"]]
            trace.effect = data["effect"]
            trace.short_description = self._text_map[data["simple_desc"]]
            trace.type_description = self._text_map[data["type_desc"]]

        trace.anchor = tree_data["anchor"]
        trace.icon = self._get_icon(
            tree_data["icon"], enka=self._use_enka_icons or "SkillIcons" in tree_data["icon"]
        )
        try:
            trace.type = TraceType(tree_data["pointType"])
        except ValueError:
            trace.type = TraceType.UNKNOWN

        trace.max_level = tree_data["maxLevel"]

        for eidolon_id in unlocked_eidolon_ids:
            try:
                eidolon_data = self._assets.eidolon_data[str(eidolon_id)]
            except AssetKeyError:
                logger.error(
                    f"Eidolon data not found for {eidolon_id}, consider calling update_assets()"
                )
                self._missing_assets = True
                continue

            unprefixed_id = str(trace.id).removeprefix("1")

            if unprefixed_id in eidolon_data["SkillAddLevelList"]:
                trace.level += eidolon_data["SkillAddLevelList"][unprefixed_id]
                trace.boosted = True
                break

    def _post_process_character(self, character: Character) -> None:
        character.icon = CharacterIcon(character_id=character.id)

        for relic in character.relics:
            self._post_process_relic(relic)
        if character.light_cone is not None:
            self._post_process_light_cone(character.light_cone)

        try:
            character_data = self._assets.character_data[str(character.id)]
        except AssetKeyError:
            logger.error(
                f"Character data not found for {character.id}, consider calling update_assets()"
            )
            self._missing_assets = True
            return

        text_map_hash = character_data["AvatarName"]["Hash"]
        character.name = self._text_map[text_map_hash]
        character.rarity = character_data["Rarity"]
        character.element = Element(character_data["Element"])
        character.path = Path(character_data["AvatarBaseType"])

        # Eidolons
        eidolon_ids: list[int] = character_data["RankIDList"]
        for i, eidolon_id in enumerate(eidolon_ids, start=1):
            try:
                eidolon_data = self._assets.eidolon_data[str(eidolon_id)]
            except AssetKeyError:
                logger.error(
                    f"Eidolon data not found for {eidolon_id}, consider calling update_assets()"
                )
                self._missing_assets = True
                continue

            character.eidolons.append(
                Eidolon(
                    id=eidolon_id,
                    icon=self._get_icon(eidolon_data["IconPath"].removeprefix("/ui/hsr/")),
                    unlocked=i <= character.eidolons_unlocked,
                )
            )

        for trace in character.traces:
            self._post_process_trace(
                trace, [e.id for e in character.eidolons[: character.eidolons_unlocked]]
            )

        # Credit to Enka Network for stat calculation logic
        generator = LayerGenerator(self._assets)
        prop_state = PropState()

        # meta_data is nested plain dicts, so a missing ID raises KeyError, not AssetKeyError
        try:
            prop_state.add(generator.character(character))
            if character.light_cone is not None:
                prop_state.add(generator.light_cone(character.light_cone))

                if character.light_cone.path == character.path:
                    prop_state.add(generator.light_cone_skill(character.light_cone))

            prop_state.add(generator.relics(character.relics))
            prop_state.add(generator.relic_set(character.relics))
            prop_state.add(generator.skill_tree(character))
        except KeyError as e:
            logger.error(
                f"Stat data {e} not found for {character.id}, consider calling update_assets()"
            )
            self._missing_assets = True
            return

        props = prop_state.sum()

        final_stats: dict[StatType, float] = {
            StatType.MAX_HP: props.hp,
            StatType.ATK: props.attack,
            StatType.DEF: props.defence,
            StatType.SPD: props.speed,
            StatType.CRIT_RATE: props.critical_chance,
            StatType.CRIT_DMG: props.critical_damage,
            StatType.BREAK_EFFECT: props.break_damage,
            StatType.HEALING_BOOST: props.heal_ratio,
            StatType.ENERGY_REGEN_RATE: props.sp_ratio,
            StatType.EFFECT_HIT_RATE: props.status_probability,
            StatType.EFFECT_RES: props.status_resistance,
            StatType.PHYSICAL_DMG_BOOST: props.physical_damage,
            StatType.FIRE_DMG_BOOST: props.fire_damage,
            StatType.ICE_DMG_BOOST: props.ice_damage,
            StatType.LIGHTNING_DMG_BOOST: props.thunder_damage,
            StatType.WIND_DMG_BOOST: props.wind_damage,
            StatType.QUANTUM_DMG_BOOST: props.quantum_damage,
            StatType.IMAGINARY_DMG_BOOST: props.imaginary_damage,
            StatType.ELATION_DMG_BOOST: props.elation_damage,
        }

        character.stats = {}
        for stat_type, value in final_stats.items():
            try:
                icon_data = self._assets.property_config_data[stat_type.value]
            except AssetKeyError:
                logger.error(
                    f"Property config data not found for {stat_type.value}, consider calling update_assets()"
                )
                self._missing_assets = True
                continue

            character.stats[stat_type] = Stat(
                type=stat_type,
                value=value,
                name=self._text_map[stat_type.value],
                icon=self._get_icon(icon_data, enka=self._use_enka_icons),
            )

    def _post_process_player(self, player: Player) -> None:
        try:
            player.icon = self._get_icon(self._assets.avatar_data[player.icon]["Icon"])
        except AssetKeyError:
            logger.error(
                f"Avatar data not found for {player.icon}, consider calling update_assets()"
            )
            player.icon = ""
            self._missing_assets = True

    def _get_icon(self, icon: str, *, enka: bool = True) -> str:
        icon = icon.replace(".png", "")
        if enka:
            return f"https://enka.network/ui/hsr/{icon}.png"
        return f"https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/property/{icon.split('/')[-1]}.png"
