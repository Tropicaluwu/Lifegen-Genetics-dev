"""Regression checks for inherited genes, pregnancies and patrol deaths."""
import random
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from scripts.cat import gene_menus
from scripts.cat.genotype import Genotype
from scripts.config import get_config
from scripts.events_module.text_pool_event.handle_consequences import _handle_death


@pytest.fixture
def genes():
    state = random.getstate()
    random.seed(1218)
    odds = dict(get_config("genetics_config"))
    odds.update(get_config("april_fools_genes"))
    odds.update({"random_mutation": 0, "somatic_mutation": 0, "other_breed": 0})
    try:
        yield odds
    finally:
        random.setstate(state)


@pytest.mark.parametrize("mother,father", [(["o"], ["o", "Y"]), (["o", "o"], ["O", "o", "Y"])])
def test_extra_chromosome(genes, mother, father):
    first, second = Genotype(genes), Genotype(genes)
    first.Generator("fem")
    second.Generator("masc")
    first.sexgene, second.sexgene = mother, father
    genes.update({"XXX/XXY": 1, "X monosomy": 0})
    for _ in range(30):
        kit = Genotype(genes)
        kit.KitGenerator(first, second)
        assert len(kit.sexgene) == 3
        assert kit.sexgene.count("Y") <= 1


def test_no_y_only_cat(genes):
    genes["X monosomy"] = 1
    cat = Genotype(genes)
    cat.CommonGen("masc")
    assert "Y" in cat.sexgene and len(cat.sexgene) > 1
    cat.sexgene = ["Y"]
    with patch("scripts.cat.genotype.choice", return_value="sexgene"), patch(
        "scripts.cat.genotype.randint", side_effect=AssertionError("Cannot mutate a Y")
    ):
        cat.MainCoatmutation()
    assert cat.sexgene == ["Y"]


def test_swirl_not_guaranteed(genes):
    first, second = Genotype(genes), Genotype(genes)
    first.Generator("fem")
    second.Generator("masc")
    first.swirled, second.swirled = True, False
    genes["swirled"] = 0.25
    flags = set()
    for _ in range(30):
        kit = Genotype(genes)
        kit.KitGenerator(first, second)
        flags.add(kit.swirled)
    assert flags == {False, True}
    first.mack = ["mcs", "mc"]
    assert gene_menus.shown(first, "mack") == "mcs"


def test_patrol_death_entries():
    def victim(name):
        return SimpleNamespace(
            name=name, ID=name, status=SimpleNamespace(is_leader=False, is_outsider=False),
            history=Mock(), die=Mock()
        )

    leader, other = victim("Bramble"), victim("Ash")
    event = SimpleNamespace(tags=[], death=[
        {"cats": ["p_l"], "history": "First", "body": False},
        {"cats": ["patrol_cats"], "history": "Second", "no_results": True},
    ])
    result = _handle_death(event, {"p_l": leader, "patrol_cats": [leader, other]}, None, None)
    leader.die.assert_called_once_with(False)
    other.die.assert_called_once_with(True)
    leader.history.add_death.assert_called_once_with(death_text="First")
    other.history.add_death.assert_called_once_with(death_text="Second")
    assert "Bramble" in result and "Ash" not in result


def test_cooldown_outside_kit_season():
    from scripts.events_module.pregnancy import pregnancy_events as pregnancy

    clan = SimpleNamespace(pregnancy_data={})
    cat = SimpleNamespace(ID="1", status=SimpleNamespace(is_outsider=False), birth_cooldown=2)
    with patch.object(pregnancy.game, "clan", clan), patch.object(
        pregnancy, "_kit_season", return_value=False
    ), patch.object(pregnancy, "get_clan_setting", return_value=False):
        pregnancy.handle_having_kits(cat, clan)
    assert cat.birth_cooldown == 1


def test_mutations_disabled(genes):
    genes["kittypet_breed"] = 0
    cat = Genotype(genes)
    cat.AltGenerator()
    assert not cat.somatic

