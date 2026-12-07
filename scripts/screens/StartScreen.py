# pylint: disable=line-too-long
"""

This file contains:
  The start screen,
  The switch clan screen,
  The settings screen,
  And the statistics screen.



"""  # pylint: enable=line-too-long

import logging
import os
import platform
import subprocess
import sys
import traceback
import random
from html import escape

import pygame
import pygame_gui
from pygame_gui.core import ObjectID
from requests.exceptions import RequestException, Timeout

from scripts.cat.cats import Cat
from scripts.config import get_config
from scripts.game_structure import image_cache, game
from scripts.game_structure.game.settings import game_settings_load, game_setting_get
from ..ui.elements.image_button import UIImageButton
from ..ui.elements.surface_image_button import UISurfaceImageButton
from scripts.ui.windows.update_available import UpdateAvailableWindow
from scripts.ui.windows.changelog import ChangelogWindow
from scripts.housekeeping.datadir import open_data_dir, open_url
from ..housekeeping.quit_game import quit_game
from ..ui.scale import ui_scale, ui_scale_dimensions
from .Screens import Screens
from .enums import GameScreen
from ..game_structure.screen_settings import MANAGER
from ..game_structure.game.switches import switch_get_value, Switch
from ..housekeeping.datadir import get_cache_dir
from ..housekeeping import lgg_update, exe_update
from ..ui.windows.lgg_exe_update import LGGExeUpdateWindow
from ..ui.windows.lgg_update import LGGUpdateWindow
from ..ui.windows.names_editor import NamesEditorWindow
from ..housekeeping.update import has_update, UpdateChannel, get_latest_version_number
from ..housekeeping.game_version import get_version_info
from ..ui.generate_button import get_button_dict, ButtonStyles
from scripts.ui.windows.dev_tool_windows.tortie_patch_tool import TortiePatchToolWindow
from scripts.ui.windows.dev_tool_windows.white_patch_tool import WhitePatchToolWindow

logger = logging.getLogger(__name__)
has_checked_for_update = False
update_available = False


class StartScreen(Screens):
    """
    TODO: DOCS
    """

    def __init__(self, name=None):
        super().__init__(name)
        self.warning_label = None
        self.social_buttons = {}
        self.elements = {}

        self.error_open = False

    def choose_random_menu(self, folder_path):
        """This will choose a random menu to display from the menus folder."""
        files = os.listdir(folder_path)
        png_files = [file for file in files if file.endswith(".png")]

        if png_files:
            chosen_file = random.choice(png_files)
            return "resources/menus/" + chosen_file
        else:
            return "resources/images/menu.png"

    def handle_event(self, event):
        if event.type == pygame_gui.UI_TEXT_BOX_LINK_CLICKED:
            if platform.system() == "Darwin":
                subprocess.Popen(["open", "-u", event.link_target])
            elif platform.system() == "Windows":
                os.system(f'start "" {event.link_target}')
            elif platform.system() == "Linux":
                subprocess.Popen(["xdg-open", event.link_target])
        if event.type == pygame_gui.UI_BUTTON_START_PRESS:
            element = event.ui_element

            screens = {
                self.elements["continue"]: GameScreen.CAMP,
                self.elements["switch_clan"]: GameScreen.SWITCH_CLAN,
                self.elements["new_clan"]: GameScreen.MAKE_CLAN_CHOOSE_CLANCOUNT,
                self.elements["settings"]: GameScreen.SETTINGS,
            }
            if element in screens and not self.error_open:
                if element == self.elements["continue"]:
                    for x in Cat.all_cats:
                        if Cat.all_cats[x].dead:
                            Cat.all_cats[x].pelt.rebuild_sprite = True
                self.change_screen(screens[element])
            elif element == self.open_data_directory_button:
                open_data_dir()
                return
            elif element == self.closebtn:
                self.error_box.kill()
                self.error_label.kill()
                self.error_gethelp.kill()
                self.closebtn.kill()
                self.open_data_directory_button.kill()
                self.error_open = False
            elif element == self.update_button:
                self.open_update_window()
            elif element == self.elements["names"] and not self.error_open:
                # add and take out names, for all saves or for one
                NamesEditorWindow()
            elif element == self.elements["quit"]:
                quit_game(savesettings=False, clearevents=False)
            elif element == self.elements.get("event_edit"):
                self.change_screen(GameScreen.EVENT_EDIT)
            # elif element == self.elements.get("tortie_patch"):
            #     TortiePatchToolWindow()
            # elif element == self.elements.get("white_patch"):
            #     WhitePatchToolWindow()
            elif element == self.elements.get("bug_report"):
                open_url("https://github.com/Chinch-Bug/clangen-genemod/issues/new/choose")
            elif element == self.social_buttons["discord_button"]:
                open_url("https://discord.gg/Kxdvk5eXC9")

        super().handle_event(event)

    @staticmethod
    def open_update_window(failed=False):
        if exe_update.can_update():
            LGGExeUpdateWindow(failed)
        else:
            LGGUpdateWindow()

    def on_use(self):
        super().on_use()
        # a newer LifeGen Genetics is out: show the button, and the first time for each new
        # version, the window saying how to update
        if lgg_update.newer_version and not self.update_button.visible:
            self.update_button.show()
            seen_file = f"{get_cache_dir()}/lgg_update_shown"
            seen = ""
            if os.path.exists(seen_file):
                with open(seen_file, "r", encoding="utf-8") as read_file:
                    seen = read_file.read().strip()
            changelog = getattr(self, "changelog_window", None)
            if changelog is not None and changelog.alive():
                # after the changelog is closed (the button shows already)
                self.update_button.hide()
                return
            if seen != lgg_update.newer_version and not self.error_open:
                self.open_update_window()
                with open(seen_file, "w", encoding="utf-8") as write_file:
                    write_file.write(lgg_update.newer_version)

    def exit_screen(self):
        # Button murder time.
        for ele in self.elements.values():
            ele.kill()
        self.error_label.kill()
        self.warning_label.kill()
        self.update_button.kill()
        self.closebtn.kill()
        self.warning_label_background.kill()
        for btn in self.social_buttons:
            self.social_buttons[btn].kill()

        super().exit_screen()

    def reload_errors(self):
        if switch_get_value(Switch.error_message):
            self.elements["continue"].disable()
            error_text = "screens.start.error_text"
            traceback_text = ""
            if switch_get_value(Switch.traceback):
                print("Traceback:")
                print(switch_get_value(Switch.traceback))
                traceback_text = "<br><br>" + escape(
                    "".join(
                        traceback.format_exception(
                            switch_get_value(Switch.traceback),
                            switch_get_value(Switch.traceback),
                            switch_get_value(Switch.traceback).__traceback__,
                        )
                    )
                )  # pylint: disable=line-too-long
            self.error_label.set_text(
                error_text,
                text_kwargs={
                    "error": str(switch_get_value(Switch.error_message)),
                    Switch.traceback: traceback_text,
                },
            )
            self.error_box.show()
            self.error_label.show()
            self.error_gethelp.show()
            self.open_data_directory_button.show()

            if get_version_info().is_sandboxed:
                self.open_data_directory_button.hide()

            self.closebtn.show()

            self.error_open = True
        else:
            if game.clan is not None:
                self.elements["continue"].enable()
            self.error_box.hide()
            self.error_label.hide()
            self.error_gethelp.hide()
            self.open_data_directory_button.hide()

            if get_version_info().is_sandboxed:
                self.open_data_directory_button.hide()

            self.closebtn.hide()

            self.error_open = False

    def screen_switches(self):
        super().screen_switches()

        if game.event_editing:
            game.event_editing = False

        # LG
        bg = pygame.image.load(self.choose_random_menu("resources/menus")).convert()

        if game_setting_get("dark mode"):
            bg.fill(
                get_config("theme.fullscreen_background.dark.mainmenu_tint"),
                bg.get_rect(),
                pygame.BLEND_MULT,
            )
        self.add_bgs(
            {"mainmenu_bg": bg},
        )
        self.set_bg("mainmenu_bg")

        self.show_mute_buttons()

        # Create buttons
        self.elements["continue"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((70, 310), (200, 30))),
            "buttons.continue",
            image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
            object_id="@buttonstyles_mainmenu",
            manager=MANAGER,
        )
        self.set_focus(self.elements["continue"])

        self.elements["switch_clan"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((70, 15), (200, 30))),
            "buttons.switch_clan",
            image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
            object_id="@buttonstyles_mainmenu",
            manager=MANAGER,
            anchors={"top_target": self.elements["continue"]},
        )
        self.elements["new_clan"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((70, 15), (200, 30))),
            "buttons.new_clan",
            image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
            object_id="@buttonstyles_mainmenu",
            manager=MANAGER,
            anchors={"top_target": self.elements["switch_clan"]},
        )
        self.elements["settings"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((70, 15), (200, 30))),
            "buttons.settings_info",
            image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
            object_id="@buttonstyles_mainmenu",
            manager=MANAGER,
            anchors={"top_target": self.elements["new_clan"]},
        )
        self.elements["names"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((70, 15), (200, 30))),
            "names",
            image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
            object_id="@buttonstyles_mainmenu",
            manager=MANAGER,
            anchors={"top_target": self.elements["settings"]},
        )
        self.elements["quit"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((70, 15), (200, 30))),
            "buttons.quit",
            image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
            object_id="@buttonstyles_mainmenu",
            manager=MANAGER,
            anchors={"top_target": self.elements["names"]},
        )

        if get_config("dev_tools"):
            self.elements["event_edit"] = UISurfaceImageButton(
                ui_scale(pygame.Rect((15, 310), (200, 30))),
                "buttons.event_edit",
                image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
                object_id="@buttonstyles_mainmenu",
                manager=MANAGER,
                anchors={"left_target": self.elements["continue"]},
            )
            # self.elements["tortie_patch"] = UISurfaceImageButton(
            #     ui_scale(pygame.Rect((15, 15), (200, 30))),
            #     "buttons.tortie_patch",
            #     image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
            #     object_id="@buttonstyles_mainmenu",
            #     manager=MANAGER,
            #     anchors={
            #         "top_target": self.elements["event_edit"],
            #         "left_target": self.elements["continue"],
            #     },
            # )
            # self.elements["white_patch"] = UISurfaceImageButton(
            #     ui_scale(pygame.Rect((15, 15), (200, 30))),
            #     "buttons.white_patch",
            #     image_dict=get_button_dict(ButtonStyles.MAINMENU, (200, 30)),
            #     object_id="@buttonstyles_mainmenu",
            #     manager=MANAGER,
            #     anchors={
            #         "top_target": self.elements["tortie_patch"],
            #         "left_target": self.elements["continue"],
            #     },
            # )

        interactive_elements = list(self.elements.values())

        self.social_buttons["discord_button"] = UIImageButton(
            ui_scale(pygame.Rect((18, 641), (40, 40))),
            "",
            object_id="#discord_button",
            manager=MANAGER,
            tool_tip_text="screens.start.tooltip_discord",
        )
        interactive_elements.extend(self.social_buttons.values())

        self.add_to_map(interactive_elements)

        errorimg = image_cache.load_image(
            "resources/images/errormsg.png"
        ).convert_alpha()

        self.error_box = pygame_gui.elements.UIImage(
            ui_scale(pygame.Rect((130, 150), (590, 400))),
            pygame.transform.scale(errorimg, ui_scale_dimensions((590, 400))),
            manager=MANAGER,
        )

        self.error_box.disable()

        self.error_label = pygame_gui.elements.UITextBox(
            "",
            ui_scale(pygame.Rect((137, 185), (385, 360))),
            object_id="#text_box_22_horizleft",
            starting_height=1,
            manager=MANAGER,
        )

        self.error_gethelp = pygame_gui.elements.UITextBox(
            # problems go to LifeGen Genetics' GitHub page, not the ClanGen or LifeGen Discord
            "Please report this on the Lifegen Genetics GitHub page, with the error message and the "
            "traceback below (if available). Please don't ask the Clangen, Lifegen or Genemod teams, they "
            "can't help with it.<br><a href='https://github.com/Tropicaluwu/Lifegen-Genetics-dev/issues'>Report a problem</a>",
            ui_scale(pygame.Rect((527, 215), (175, 300))),
            object_id="#text_box_22_horizleft",
            starting_height=3,
            manager=MANAGER,
        )

        self.open_data_directory_button = UISurfaceImageButton(
            ui_scale(pygame.Rect((527, 511), (178, 30))),
            "buttons.open_data_directory",
            get_button_dict(ButtonStyles.SQUOVAL, (178, 30)),
            object_id="@buttonstyles_squoval",
            manager=MANAGER,
            # Layer 2 and repositioned so hover affect works.
            starting_height=2,
            tool_tip_text="Opens the data directory. "
            "This is where save files "
            "and logs are stored.",
        )

        self.closebtn = UIImageButton(
            ui_scale(pygame.Rect((693, 215), (22, 22))),
            "",
            # Hover affect works, and now allows it to be clicked more easily.
            starting_height=2,
            object_id="#exit_window_button",
            manager=MANAGER,
        )

        self.error_box.hide()
        self.error_label.hide()
        self.error_gethelp.hide()
        self.open_data_directory_button.hide()
        self.closebtn.hide()

        self.update_button = UISurfaceImageButton(
            ui_scale(pygame.Rect((577, 25), (153, 30))),
            "buttons.update_available",
            get_button_dict(ButtonStyles.SQUOVAL, (153, 30)),
            object_id="@buttonstyles_squoval",
            manager=MANAGER,
        )
        self.update_button.hide()
        lgg_update.start_check()
        # the game got this far, so an update that just finished is fine
        exe_update.start_clean_up()
        if exe_update.failed_last_time():
            sys.argv.remove(exe_update.FAILED_ARG)
            self.open_update_window(failed=True)

        try:
            global has_checked_for_update
            global update_available
            if (
                not get_version_info().is_source_build
                and not get_version_info().is_itch
                and get_version_info().upstream.lower() == "sedgestripe/clangen".lower()
                and game_setting_get("check_for_updates")
                and not has_checked_for_update
            ):
                if has_update(UpdateChannel(get_version_info().release_channel)):
                    update_available = True
                    show_popup = True
                    if os.path.exists(f"{get_cache_dir()}/suppress_update_popup"):
                        with open(
                            f"{get_cache_dir()}/suppress_update_popup",
                            "r",
                            encoding="utf-8",
                        ) as read_file:
                            if (
                                read_file.readline().strip()
                                == get_latest_version_number().strip()
                            ):
                                show_popup = False

                    # LG
                    # commented out bc it no worky
                    # if show_popup:
                    #     UpdateAvailableWindow(show_checkbox=True)

        #         has_checked_for_update = True

            # if update_available:
            #     self.update_button.show()
            #     self.add_to_map([self.update_button])
        except (RequestException, Timeout):
            logger.exception("Failed to check for update")
            has_checked_for_update = True

        if game_setting_get("show_changelog"):
            show_changelog = True
            lastCommit = "0000000000000000000000000000000000000000"
            if os.path.exists(f"{get_cache_dir()}/changelog_popup_shown"):
                with open(
                    f"{get_cache_dir()}/changelog_popup_shown", encoding="utf-8"
                ) as read_file:
                    lastCommit = read_file.readline()
                    if lastCommit == get_version_info().version_number:
                        show_changelog = False

            if show_changelog:
                self.changelog_window = ChangelogWindow()
                with open(
                    f"{get_cache_dir()}/changelog_popup_shown", "w", encoding="utf-8"
                ) as write_file:
                    write_file.write(get_version_info().version_number)

        self.warning_label_background = UISurfaceImageButton(
            ui_scale(pygame.Rect((50, 601), (700, 32))),
            "",
            get_button_dict(ButtonStyles.ROUNDED_RECT, (700, 32)),
            object_id="@buttonstyles_rounded_rect",
            manager=MANAGER,
        )
        self.warning_label_background.disable()
        self.warning_label = pygame_gui.elements.UITextBox(
            "Warning: this game includes descriptions of gore, violence, murder, kit death, and animal abuse",
            ui_scale(pygame.Rect((0, 600), (800, 40))),
            object_id=ObjectID("#text_box_30_horizcenter", "#dark"),
            manager=MANAGER,
            anchors={
                "left": "left",
                "right": "right",
            },
        )
        self.warning_label.text_horiz_alignment = "center"
        self.warning_label.rebuild()

        if game.clan is not None and switch_get_value(Switch.error_message) == "":
            self.elements["continue"].enable()
        else:
            self.elements["continue"].disable()
            self.current_focus = self.elements["switch_clan"]

        if len(switch_get_value(Switch.clan_list)) > 1:
            self.elements["switch_clan"].enable()
        else:
            self.elements["switch_clan"].disable()
            self.current_focus = self.elements["new_clan"]

        self.reload_errors()

        if game.clan is not None and not switch_get_value(Switch.error_message):
            key_copy = tuple(Cat.all_cats.keys())
            for x in key_copy:
                if x not in game.clan.clan_cats:
                    game.clan.remove_cat(x)

        # LOAD settings
        game_settings_load()
