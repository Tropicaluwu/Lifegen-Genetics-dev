import i18n

from scripts.events_module.text_adjust import event_text_adjust
from scripts.cat.cats import Cat
from scripts.events_module.event_information import EventInformation
from scripts.events_module.text_pool_event.event_retrieval import (
    load_text_pool_events,
    get_valid_event,
)
from scripts.events_module.text_pool_event.handle_consequences import execute_outcome
from scripts.game_structure import game


def generate_condition_event(path: str, involved_cats: dict, clan) -> EventInformation:
    """
    Generates and executes condition event
    :param involved_cats: Cats involved in the event. Key is string designation and value is cat object (or list of cat objects)
    :param path: The path to the required condition events
    """
    possible_events = load_text_pool_events(path)
    # LGG: the cats in the event come from the sick cat's own Clan. In multi clan mode a healer
    # from any Clan used to treat them
    group_ID = clan.group_ID if clan else None
    clan_cats = [c for c in Cat.all_cats_list if not group_ID or c.status.group_ID == group_ID]

    chosen_event, involved_cats = get_valid_event(
        primary_cat=involved_cats.get("m_c", None),
        involved_cats=involved_cats,
        interactable_cats=clan_cats,
        possible_events=possible_events,
        frequency_active=False,
        clan=clan
    )

    # LG: no text fits (like a Clan with no healer for text that names one), so use a plain line
    if not chosen_event:
        main_cat = involved_cats.get("m_c")
        text = event_text_adjust(Cat, i18n.t("defaults.condition_changed"), main_cat=main_cat, clan=clan)
        return EventInformation(text, ["health"], cat_dict={"m_c": main_cat}, clan=clan.group_ID if clan else None)

    # LG: track leader lives so losing a life is also flagged as a death event
    prev_lives = game.clan.leader_lives if game.clan else None

    # we won't use results and rel_results here
    processed_text, results, rel_results = execute_outcome(
        event=chosen_event, event_involved_cats=involved_cats, clan=clan
    )

    types = ["health"]
    main_cat: Cat | None = involved_cats.get("m_c", None)
    lost_life = prev_lives is not None and game.clan.leader_lives < prev_lives
    if main_cat and (main_cat.dead or lost_life):
        types.append("birth_death")

        # add life loss message
        if main_cat.status.is_leader:
            processed_text += results.get("death", "")

    involved_ids = []
    for c in involved_cats.values():
        if isinstance(c, list):
            involved_ids.extend([_c.ID for _c in c])
        else:
            involved_ids.append(c.ID)

    return EventInformation(
        processed_text,
        types,
        involved_ids,
        clan=clan.group_ID if clan else None
    )
