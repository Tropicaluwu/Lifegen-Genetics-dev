from typing import List

from scripts.cat.names import Name
from scripts.config import get_config
from scripts.game_structure.localization import get_lang_config


def get_possible_clan_names(only_mine=True) -> List[str]:
    """
    Returns a list of all possible names for a Clan, handling logic on what names may appear
    :param only_mine: follow the player's "only use my names" for Clan names (off: every name, for
        when the player's names have run out)
    :return: A list of possible Clan prefixes
    """
    # LGG: a copy, adding the cat prefixes to the list itself made it grow with every call
    clan_names = list(Name.names_dict["clan_prefixes"])

    # LGG: with "only use my names" on for Clan names, only those are used (a player report)
    mine = Name.custom.get("clan_prefixes", {})
    if only_mine and mine.get("only_mine") and mine.get("added"):
        return clan_names

    if get_config("cat_name_controls.always_use_english") or get_lang_config().get("names", {}).get("clans_can_have_cat_prefixes", True):
        clan_names += Name.names_dict["normal_prefixes"]
    return clan_names
