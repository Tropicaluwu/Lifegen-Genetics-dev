"""Checks for short cat lists, outsider talk, solo patrols and disasters."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts.cat.cats import Cat
from scripts.cat.enums import CatGroup, CatRank
from scripts.cat.factories.new_cat_factory import NewCatFactory
from scripts.clan import Clan
from scripts.events_module.dialogue.dialogue import Dialogue
from scripts.events_module.generate_events import GenerateEvents
from scripts.events_module.patrol.patrol import Patrol
from scripts.events_module.patrol.patrol_event import PatrolEvent
from scripts.events_module.text_adjust import disaster_text
from scripts.game_structure import game
from scripts.game_structure.game.switches import Switch, switch_get_value, switch_set_value


@pytest.fixture
def clan(monkeypatch):
    monkeypatch.setattr(Cat, "all_cats", {})
    monkeypatch.setattr(Cat, "all_cats_list", [])
    monkeypatch.setattr(game, "patrolled", [])
    previous = switch_get_value(Switch.talk_category)
    switch_set_value(Switch.talk_category, "talk")
    try:
        current = Clan(save_id="TestReports", display_name="Storm", biome="Forest",
                       camp_bg="camp1", game_mode="expanded", starting_season="Newleaf")
        monkeypatch.setattr(game, "clan", current)
        yield current
    finally:
        switch_set_value(Switch.talk_category, previous)


@pytest.mark.parametrize("screen_name", ["Gift", "Deputy", "NameKits", "Queen"])
def test_shrinking_pages(screen_name, monkeypatch):
    module = importlib.import_module(f"scripts.screens.{screen_name}Screen")
    cls = getattr(module, screen_name + "Screen")
    screen = object.__new__(cls)
    screen.cat_list_buttons = {}
    screen.fav = {}
    screen.next_page_button = Mock()
    screen.previous_page_button = Mock()
    monkeypatch.setattr(module, "UISpriteButton", Mock())
    size = 15 if screen_name == "Queen" else 30
    for count, page in [(size + 1, 3), (1, 2), (0, 2), (1, 0)]:
        cats = [SimpleNamespace(sprite=None, favourite=0)] * count
        screen.get_valid_cats = Mock(return_value=cats)
        screen.current_page = page
        screen.update_cat_list()
        assert screen.current_page == (2 if count > size else 1)
        assert len(screen.cat_list_buttons) == min(1, count)


@pytest.mark.parametrize("rank,group", [
    (CatRank.ROGUE, CatGroup.ROGUE_GROUP_ID),
    (CatRank.LONER, CatGroup.LONER_GROUP_ID),
    (CatRank.KITTYPET, CatGroup.HOUSEHOLD_ID),
])
def test_living_outsider_talk(clan, rank, group):
    clan.your_cat = NewCatFactory.create_cat(rank=rank, group_ID=group, moons=32)
    target = NewCatFactory.create_cat(rank=rank, group_ID=group, moons=40)
    for _ in range(10):
        talk = Dialogue(target, clan.your_cat)
        key, line = talk.choose_dialogue(talk.load_texts())
        assert key != "general" and line["intro"]


def test_beach_disasters(clan):
    leader = NewCatFactory.create_cat(rank=CatRank.LEADER, moons=40)
    clan.leader = leader
    storm, spill = [GenerateEvents.generate_ongoing_events("disasters", "beach", title)
                    for title in ("Hurricane", "Oil Spill")]
    lines = storm.progress_events["moon1"]
    original = lines.copy()
    message = disaster_text(Cat, [lines[1]])
    assert str(leader.name) in message and "{" not in message
    assert str(leader.name) in disaster_text(Cat, [spill.trigger_events[1]])
    clan.leader = None
    assert disaster_text(Cat, lines) == lines[0].replace("c_n", str(clan.name))
    assert "lead_name" not in disaster_text(Cat, storm.trigger_events)
    assert lines == original


@pytest.mark.parametrize("rank", [CatRank.WARRIOR, CatRank.LONER, CatRank.APPRENTICE])
def test_solo_rogue_tracks(clan, rank, monkeypatch):
    cat = NewCatFactory.create_cat(rank=rank, moons=10)
    clan.your_cat = cat
    patrol = Patrol()
    patrol.clan = clan
    patrol._add_patrol_cats([cat])
    data = Path("resources/lang/en/patrols/general/border.json").read_text(encoding="utf8")
    entry = next(e for e in json.loads(data) if e["event_id"] == "gen_bord_trackrogue_solo1")
    patrol.patrol_event = PatrolEvent(**entry)
    monkeypatch.setattr("scripts.events_module.patrol.patrol.get_valid_event_ignoring_constraints",
                        Mock(side_effect=AssertionError("No matching outcome")))
    patrol._find_allowed_outcomes()
