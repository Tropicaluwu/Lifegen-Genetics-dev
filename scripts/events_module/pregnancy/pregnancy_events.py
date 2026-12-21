from random import random, choice

from scripts.config import get_config
from scripts.cat.cats import Cat
from scripts.clan_package.settings import get_clan_setting
from scripts.events_module.event_information import EventInformation
from scripts.events_module.pregnancy.check_parents import (
    check_if_can_have_kits,
    get_second_parent,
    check_second_parent,
    handle_surrogate,
)
from scripts.events_module.pregnancy.create_kits import (
    handle_adoption,
    get_balanced_kit_chance,
)
from scripts.events_module.pregnancy.handle_already_pregnant import (
    handle_one_moon_pregnant,
    handle_two_moon_pregnant,
)
from scripts.events_module.pregnancy.handle_become_pregnant import (
    handle_zero_moon_pregnant,
    _create_pregnancy_announcement
)
from scripts.game_structure import game
from scripts.game_structure.game.switches import (
    switch_set_value,
    switch_get_value,
    Switch,
)


def increment_pregnancy_age():
    """Increase the moon for each pregnancy in the pregnancy dictionary"""
    for pregnancy_key in game.clan.pregnancy_data.keys():
        game.clan.pregnancy_data[pregnancy_key]["moons"] += 1


def pick_carrier(cat, partners):
    """With same sex birth on, any of the parents can carry the kits, whatever their gender.
    The kits are born in the Clan of whoever carries them."""
    partners = [p for p in partners if p and p != "Surrogate"]
    return choice([cat] + partners)


def _kit_season() -> bool:
    # card lists may say leafbare or Leaf-bare (older Genemod used leafbare), so compare plainly
    def plain(season):
        return str(season).casefold().replace("-", "").replace(" ", "")

    return plain(game.clan.current_season) in {plain(s) for s in get_config("pregnancy.kit_seasons")}


def handle_having_kits(cat: Cat, clan):
    """
    Handles existing pregnancies and creates new pregnancies. If cats cannot get pregnant, this might have them adopt or
     bring back 'secret' kittens.
    """
    if not game.clan:
        return

    # Handles if a cat is already pregnant
    if cat.ID in game.clan.pregnancy_data:
        moons = game.clan.pregnancy_data[cat.ID]["moons"]
        if moons == 1:
            handle_one_moon_pregnant(cat, clan)
            return
        if moons >= 2:
            handle_two_moon_pregnant(cat, clan)
            return

    # The cooldown counts moons, including seasons when litters are disabled.
    if cat.birth_cooldown > 0:
        cat.birth_cooldown -= 1

    if (
        cat.status.is_outsider
        or get_clan_setting("no_litters")
        or not _kit_season()
        or (game.clan.clancount == "singleclan" and cat.status.is_other_clancat)
        or not cat.can_work()
    ):
        return

    # Check if they can have kits.
    if not check_if_can_have_kits(cat):
        return

    # DETERMINE THE SECOND PARENT
    # check if there is a cat in the clan for the second parent
    second_parent, is_affair = get_second_parent(cat, clan)

    # check if the second_parent is not none and if they also can have kits
    can_have_kits, kits_are_adopted, second_parent = check_second_parent(cat, second_parent)
    if not can_have_kits:
        return
    elif not second_parent and not get_clan_setting("single parentage"):
        return

    chance = get_balanced_kit_chance(cat, second_parent, is_affair, clan)

    for parent in [cat]+(second_parent if second_parent else []):
        if parent != "Surrogate" and parent.ID in game.queen_advice:
            chance -= chance * float(game.queen_advice_outcomes[game.queen_advice.index(parent.ID)])
    
    all_infertile = True
    if 'sterile' not in cat.permanent_conditions:
        all_infertile = False
    elif second_parent:
        for x in second_parent:
            if x != "Surrogate" and 'sterile' not in x.permanent_conditions:
                all_infertile = False

    if not int(random() * chance):
        # If you've reached here - congrats, kits!
        if kits_are_adopted or ('sterile' in cat.permanent_conditions and (not second_parent or second_parent[0] != "Surrogate")) or (second_parent and all_infertile):
            handle_adoption(cat, second_parent, clan)
        else:
            surrogate = False
            if second_parent and second_parent[0] == "Surrogate":
                x = 1
                while 'sterile' in cat.permanent_conditions:
                    cat = second_parent[x]
                    x += 1
                if cat in second_parent:
                    second_parent.remove(cat)
                second_parent[0] = handle_surrogate(cat, second_parent, clan)
                if not second_parent[0]:
                    return
                else:
                    surrogate = True
            # LG: with same sex birth on, either parent can carry the kits
            if not surrogate and second_parent and get_clan_setting("same sex birth"):
                carrier = pick_carrier(cat, second_parent)
                if carrier is not cat:
                    # the other parent carries, and the kits are born in their clan
                    if carrier.ID in game.clan.pregnancy_data or not check_if_can_have_kits(
                        carrier
                    ):
                        return
                    second_parent = [cat] + [p for p in second_parent if p is not carrier]
                    cat = carrier
                    clan = carrier.status.fetch_clan_object(game.clan) or clan
            handle_zero_moon_pregnant(cat, second_parent, surrogate, clan)
        # LG
        if (
            switch_get_value(Switch.have_kits)
            and game.clan.your_cat
            and (
                game.clan.your_cat == cat
                or (second_parent and game.clan.your_cat in second_parent)
            )
        ):
            switch_set_value(Switch.have_kits, False)

    elif second_parent and second_parent[0] != "Surrogate" and not kits_are_adopted and get_config("pregnancy.false_pregnancy_chance") and not int(random() * (get_config("pregnancy.false_pregnancy_chance")-1)):
        if ('Y' in cat.phenotype.sexgene and not cat.phenotype.sex == "molly") and not get_clan_setting("same sex birth"):
            return

        if cat.status.group_ID != clan.group_ID:
            clan = cat.status.fetch_clan_object(game.clan)
        
        text, involved_cats = _create_pregnancy_announcement(cat, "announcement", clan, choice(second_parent), force_minor=True)
        
        game.cur_events_list.append(
            EventInformation(
                text, ["birth_death"], involved_cats, clan=clan.group_ID
            )
        )
