from dataclasses import dataclass, field
from random import choice, sample
from re import sub
from typing import Optional
from uuid import uuid4

import pygame
import pygame_gui

from scripts.cat import save_load
from scripts.cat.cats import Cat
from scripts.cat_relations.cat_handle_funcs import create_relationships_new_cat
from scripts.clan import Clan
from scripts.clan_package.settings import load_clan_settings
from scripts.clan_package.clan_names import get_possible_clan_names
from scripts.config import load_clan_config, get_config
from scripts.events_module.patrol.patrol import Patrol
from scripts.game_structure import game
from scripts.cat.enums import CatSocial
from scripts.game_structure import constants
from scripts.config import get_config
from scripts.cat.factories.create_example_cat import create_example_cats
from scripts.game_structure.game import switch_get_value, Switch, game_setting_get
from scripts.game_structure.game.switches import switch_set_value
from scripts.game_structure.screen_settings import MANAGER
from scripts.screens.Screens import Screens
from scripts.screens.EventsScreen import EventsScreen
from scripts.screens.enums import GameScreen
from scripts.screens.screens_core import screens_core
from scripts.screens.screens_core.screens_core import rebuild_top_menu_buttons
from scripts.ui.elements.surface_image_button import UISurfaceImageButton
from scripts.ui.generate_button import get_button_dict, ButtonStyles
from scripts.ui.scale import ui_scale
from scripts.ui.theme import get_text_box_theme


def _clan_name_exists(new_clan_name: str):
    return new_clan_name.casefold() in (
        clan.casefold() for clan in switch_get_value(Switch.clan_list)
    )


def _generate_unique_clan_name(new_clan_name: str):
    return f"{new_clan_name}_{uuid4()}"


@dataclass
class ClanInfo:
    """
    Dataclass for holding all the info we collect during clan creation. Attributes match the attributes used when intializing a Clan object.
    """

    # we do this as a dataclass to make it a bit more future-proofed for any eventual additions to this info
    # this way it's much easier to change names of attributes or add new ones OR know if you've fucked smth up
    display_name: str = ""
    leader: Optional[Cat] = None
    deputy: Optional[Cat] = None
    medicine_cat: Optional[Cat] = None
    your_cat: Cat = None
    social: CatSocial = (None,)
    starting_members: list = field(default_factory=list)
    biome: str = "Forest"
    camp_bg: str = "camp1"
    symbol: str = ""
    starting_season: str = "Newleaf"
    game_mode: str = "classic"
    clan_count_mode: str = "singleclan"
    boosted_genes: Optional[list] = None
    
    cruel_cards: list[str] = field(default_factory=list)

    # LG
    starting_size: str = "small"
    clan_age: str = "new"
    def __getitem__(self, name):
        return getattr(self, name)

    def clear(self):
        """
        Return all the attributes back to their default values
        """
        self.display_name = ""
        self.leader = None
        self.deputy = None
        self.medicine_cat = None
        self.your_cat = None
        self.starting_members = []
        self.biome = "Forest"
        self.camp_bg = "camp1"
        self.symbol = ""
        self.starting_season = "Newleaf"
        self.game_mode = "classic"
        self.clan_count_mode = "singleclan"
        self.cruel_cards = []
        self.boosted_genes = []

        self.starting_size = "small"
        self.clan_age = "new"

    def clear_cats(self):
        self.leader = None
        self.deputy = None
        self.medicine_cat = None
        self.starting_members = []
        # LG
        self.your_cat = None

    def update(self, saved_info: dict):
        self.display_name = saved_info["display_name"]
        self.leader = saved_info["leader"]
        self.deputy = saved_info["deputy"]
        # LG
        self.your_cat = saved_info["your_cat"]

        self.medicine_cat = saved_info["medicine_cat"]
        self.starting_members = saved_info["starting_members"]
        self.biome = saved_info["biome"]
        self.camp_bg = saved_info["camp_bg"]
        self.symbol = saved_info["symbol"]
        self.starting_season = saved_info["starting_season"]
        self.game_mode = saved_info["game_mode"]
        self.clan_count_mode = saved_info["clan_count_mode"]
        self.cruel_cards = saved_info["cruel_cards"]
        self.boosted_genes = saved_info["boosted_genes"]

        self.starting_size = saved_info["starting_size"]
        self.clan_age = saved_info["clan_age"]

    def get_dict(self) -> dict:
        """
        Returns all the attributes as a dict. We gotta use this instead of the dataclasses.as_dict() because Cat objects aren't pickable
        """
        return {
            "display_name": self.display_name,
            "leader": self.leader,
            "deputy": self.deputy,
            "your_cat": self.your_cat,
            "medicine_cat": self.medicine_cat,
            "starting_members": self.starting_members,
            "biome": self.biome,
            "camp_bg": self.camp_bg,
            "symbol": self.symbol,
            "starting_season": self.starting_season,
            "game_mode": self.game_mode,
            "clan_count_mode": self.clan_count_mode,
            "cruel_cards": self.cruel_cards,
            "starting_size": self.starting_size,
            "clan_age": self.clan_age,
            "boosted_genes": self.boosted_genes,
        }

    def no_cats_chosen(self) -> bool:
        return not self.your_cat

    def has_minimum_cats(self) -> bool:
        return len(self.get_all_cats()) >= get_config(
            "clan_creation.minimum_membership",
            creating_clan=True,
            card_list_override=self.cruel_cards,
        )

    def has_maximum_cats(self) -> bool:
        return len(self.get_all_cats()) >= get_config(
            "clan_creation.maximum_membership",
            creating_clan=True,
            card_list_override=self.cruel_cards,
        )

    def has_high_ranks_filled(self) -> bool:
        return all([self.leader, self.deputy, self.medicine_cat])

    def get_high_ranks(self) -> list:
        cat_list = []
        if self.leader:
            cat_list.append(self.leader)
        if self.deputy:
            cat_list.append(self.deputy)
        if self.medicine_cat:
            cat_list.append(self.medicine_cat)
        return cat_list

    def get_all_cats(self) -> list:
        cat_list = self.starting_members.copy()
        cat_list.extend(self.get_high_ranks())
        return cat_list


class MakeClanScreenBase(Screens):
    rolls_left = get_config("clan_creation.rerolls")

    def __init__(self, name="make_clan_screen"):
        super().__init__(name)

        self.elements: dict = {}
        self.clan_info: ClanInfo = ClanInfo()
        # on lang change clan names may be different,
        # so we should reload each time we enter
        self.clan_names = get_possible_clan_names()

    def screen_switches(self):
        super().screen_switches()
        self.set_mute_button_position("topright")
        self.show_mute_buttons()
        self.set_bg("default", "mainmenu_bg")

        # grab clan_info from the switch
        if switch_get_value(Switch.clan_creation_info):
            self.clan_info.update(switch_get_value(Switch.clan_creation_info))

        # Buttons that appear on every screen.
        self.elements["main_menu"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((25, 25), (153, 30))),
            "buttons.main_menu",
            get_button_dict(ButtonStyles.SQUOVAL, (153, 30)),
            manager=MANAGER,
            object_id="@buttonstyles_squoval",
            starting_height=1,
        )

        self.elements["menu_warning"] = pygame_gui.elements.UITextBox(
            "screens.make_clan.menu_warning",
            ui_scale(pygame.Rect((25, 0), (200, -1))),
            object_id=get_text_box_theme("#text_box_22_horizleft_spacing_95"),
            anchors={"top_target": self.elements["main_menu"]},
            manager=MANAGER,
        )

        self.elements["previous_step"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((253, 620), (147, 30))),
            "buttons.previous_step",
            get_button_dict(ButtonStyles.MENU_LEFT, (147, 30)),
            object_id="@buttonstyles_menu_left",
            manager=MANAGER,
            starting_height=2,
        )
        self.elements["next_step"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((0, 620), (147, 30))),
            "buttons.next_step",
            get_button_dict(ButtonStyles.MENU_RIGHT, (147, 30)),
            object_id="@buttonstyles_menu_right",
            manager=MANAGER,
            starting_height=2,
            anchors={"left_target": self.elements["previous_step"]},
        )
        self.elements["next_step"].disable()

    def handle_event(self, event):
        if event.type == pygame_gui.UI_BUTTON_START_PRESS:
            if event.ui_element == self.elements["main_menu"]:
                # LG: leaving a new life early, the kits made to choose from have to go
                if switch_get_value(Switch.customise_new_life):
                    self.remove_new_life_kits()
                    switch_set_value(Switch.customise_new_life, False)
                self.set_mute_button_position("bottomright")
                if switch_get_value(Switch.clan_list):
                    load_clan_settings()
                    load_clan_config()
                MakeClanScreenBase.rolls_left = get_config("clan_creation.rerolls")
                switch_set_value(Switch.possible_cats, [])
                self.clan_info.clear()
                self.change_screen(GameScreen.START)

        return super().handle_event(event)

    @staticmethod
    def remove_new_life_kits(keep=None):
        """LG: the kits made to pick a new life from aren't part of the Clan. Takes them back out
        of the game (except keep, the one that was picked), so they don't end up in the save"""
        for kit in switch_get_value(Switch.possible_cats) or []:
            if kit is keep:
                continue
            Cat.all_cats.pop(kit.ID, None)
            if kit in Cat.all_cats_list:
                Cat.all_cats_list.remove(kit)
            if game.clan and kit.ID in game.clan.clan_cats:
                game.clan.clan_cats.remove(kit.ID)

    def exit_screen(self):
        # set switch value so it can be retrieved during the next step
        switch_set_value(Switch.clan_creation_info, self.clan_info.get_dict())

        # kill elements
        for ele in self.elements.values():
            ele.kill()
        self.elements.clear()
        return super().exit_screen()

    def save_clan(self):
        game.mediated.clear()
        game.queen_advice.clear()
        game.queen_advice_outcomes.clear()
        game.patrolled.clear()
        game.just_died.clear()
        game.dead_cats_to_grieve.clear()
        save_load.faded_ids.clear()
        Patrol.used_patrols["normal"].clear()
        Patrol.used_patrols["romance"].clear()

        # extra sanitization for filenames
        save_id = sub(r"[/\\?%*:|\"<>\x7F\x00-\x1F]", "-", self.clan_info.display_name)
        # if the name is in use, we create a unique save id
        if _clan_name_exists(save_id):
            save_id = _generate_unique_clan_name(save_id)

        game.clan = Clan(
            save_id=save_id,
            **self.clan_info.get_dict(),
        )
        game.clan.create_clan(
            your_cat=self.clan_info.your_cat,
            clan_age=self.clan_info.clan_age,
            unborn=True,
            clancount=self.clan_info.clan_count_mode,
        )
        EventsScreen.current_clan = None

        game.cur_events_list.clear()
        game.herb_events_list.clear()
        game.clan.herb_supply.start_storage(len(self.clan_info.starting_members))
        game.clan.save_herb_supply(game.clan)
        game.clan.grief_strings.clear()

        # LG: pick a couple unselected kits to add to the clan
        possible_kits = [
            c
            for c in switch_get_value(Switch.possible_cats)
            if c != self.clan_info.your_cat
        ]
        # only kittens count, quick start's possible cats are grown
        possible_kits = [c for c in possible_kits if c.status.rank.is_baby()]
        kit_num = min(choice([0, 0, 0, 0, 0, 1, 1, 1, 2]), len(possible_kits))
        # LGG: a card that sets the starting numbers (Lone Steps) gets no extra kits
        if set(self.clan_info.cruel_cards) & set(constants.CRUEL_CARDS_CONFLICTS.get("starting_numbers", [])):
            kit_num = 0
        for i in range(kit_num):
            kit = choice(possible_kits)
            possible_kits.remove(kit)
            Cat.all_cats[kit.ID] = kit
            Cat.all_cats_list.append(kit)
            # LG: on the Clan's list too, or the start screen deletes the kit at the next start
            game.clan.add_cat(kit)
            create_relationships_new_cat(kit)

        Cat.sort_cats()
        rebuild_top_menu_buttons()

        switch_set_value(Switch.possible_cats, [])

    def random_biome_selection(self):
        # Select a random biome and background
        possible_biomes = ["Forest", "Mountainous", "Plains", "Beach"]
        # ensuring that the new random camp will not be the same one
        if self.clan_info.biome:
            possible_biomes.remove(self.clan_info.biome)
        chosen_biome = choice(possible_biomes)
        return chosen_biome

    def random_clan_name(self):
        filtered_clan_names = self.clan_names
        if self.clan_info.display_name:
            filtered_clan_names = [
                x for x in filtered_clan_names if x != self.clan_info.display_name
            ]

        return choice(filtered_clan_names)

    # LG
    def random_mc_name(self):
        self.clan_info.your_cat.name.give_prefix(
            self.clan_info.your_cat, self.clan_info.biome
        )
        return self.clan_info.your_cat.name.prefix

    def random_card(self) -> str:
        """
        Returns a random cruel card ID
        """
        card = None

        # check conflicts
        i = 0
        while (not card or self.card_has_conflicts(card)) and i < 20:
            card = choice(
                [
                    c
                    for c in list(constants.CRUEL_CARDS_ALL.keys())
                    if c not in self.clan_info.cruel_cards
                ]
            )
            i += 1

        # `i` is just some extra protection so that we don't infinite while loop
        # though we really SHOULDN'T end up with cards conflicting that much

        return card

    def card_has_conflicts(self, card_name):
        for conflict_list in constants.CRUEL_CARDS_CONFLICTS.values():
            if card_name in conflict_list and set(
                self.clan_info.cruel_cards
            ).intersection(set(conflict_list)):
                return True

        return False

    def get_camp_art_path(self, campnum, your_group="clancat") -> Optional[str]:
        if not campnum:
            return None

        leaf = self.clan_info.starting_season.replace("-", "")
        if your_group == "clancat":
            camp_bg_base_dir = "resources/images/camp_bg/"
        else:
            camp_bg_base_dir = f"resources/images/camp_bg/{your_group}/"
        start_leave = leaf.casefold()
        light_dark = "dark" if game_setting_get("dark mode") else "light"

        biome = self.clan_info.biome.lower()

        return (
            f"{camp_bg_base_dir}/{biome}/{start_leave}_camp{campnum}_{light_dark}.png"
        )

    def get_camp_bg(self, src=None):
        # the number after "camp" (camp10 is the Bridge camp, so not just the last character)
        camp_num = self.clan_info.camp_bg.removeprefix("camp")
        if src is None:
            src = pygame.image.load(self.get_camp_art_path(camp_num)).convert_alpha()

        name = "_".join(
            [
                str(self.clan_info.biome),
                str(camp_num),
                self.clan_info.starting_season,
            ]
        )
        if name not in self.game_bgs:
            self.game_bgs[name] = screens_core.default_game_bgs[self.theme]["default"]
            self.fullscreen_bgs[name] = screens_core.process_blur_bg(src)

        self.set_bg(name)

    def fill_clan_members(self, need_leader=True, need_deputy=True, need_med=True):
        """LG: makes the rest of the Clan around your cat: whoever you picked your cat from
        (ChooseCats) or the cat maker (CustomCat)"""
        # EDITED FOR LG: used to be choose_random_cats
        # now creates the rest of the clan
        size_dict = {"small": 10, "medium": 15, "large": 20}
        future_cats, boosted_genes = create_example_cats(
            majority_rank=self.get_config_during_creation(
                "clan_creation.majority_rank"
            ),
            rank_weights=self.get_config_during_creation(
                "clan_creation.rank_weights"
            ),
            lifegen_kitten_creation=False,
            max_cats=size_dict[self.clan_info.starting_size],
            cards=self.clan_info.cruel_cards,
        )
        switch_set_value(Switch.future_clan_cats, future_cats)
        # LGG: the Clan's boosted genes (Genemod) are the ones its cats were made with
        self.clan_info.boosted_genes = boosted_genes
        possible_cats = switch_get_value(Switch.future_clan_cats)
        print("Upcoming Clan Cats:", possible_cats)
        if need_leader:
            self.clan_info.leader = choice(
                [
                    c
                    for c in possible_cats
                    if c.status.rank
                    == self.get_config_during_creation("clan_creation.majority_rank")
                ]
            )
        if need_deputy:
            self.clan_info.deputy = choice(
                [
                    c
                    for c in possible_cats
                    if c.status.rank
                    == self.get_config_during_creation("clan_creation.majority_rank")
                    and c != self.clan_info.leader
                ]
            )
        if need_med:
            self.clan_info.medicine_cat = choice(
                [
                    c
                    for c in possible_cats
                    if c.status.rank
                    == self.get_config_during_creation("clan_creation.majority_rank")
                    and c not in [self.clan_info.leader, self.clan_info.deputy]
                ]
            )
        self.clan_info.starting_members = []
        minimum_needed = self.get_config_during_creation(
            "clan_creation.minimum_membership"
        ) - len(self.clan_info.get_all_cats())
        maximum_needed = self.get_config_during_creation(
            "clan_creation.maximum_membership"
        ) - len(self.clan_info.get_all_cats())
        available_cats = [
            c
            for c in possible_cats
            if c
            not in [
                self.clan_info.leader,
                self.clan_info.deputy,
                self.clan_info.medicine_cat,
            ]
        ]
        # the pool is sized by the chosen starting size (10, 15 or 20 cats in all), so the whole
        # pool joins, unless a cruel season card caps the Clan lower
        amount = max(min(len(available_cats), maximum_needed), minimum_needed, 0)
        amount = min(amount, len(available_cats))
        self.clan_info.starting_members = sample(available_cats, amount)

    def get_config_during_creation(self, config_path):
        return get_config(
            config_path,
            card_list_override=self.clan_info.cruel_cards,
            creating_clan=True,
        )
