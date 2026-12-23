"""Library rules, on made-up Steam, game and Windows folders."""
import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

HOME = Path(tempfile.mkdtemp())
os.environ["HOME"] = str(HOME)
loader = importlib.machinery.SourceFileLoader("gamepit", str(Path(__file__).parents[1] / "gamepit"))
gamepit = importlib.util.module_from_spec(importlib.util.spec_from_loader("gamepit", loader))
loader.exec_module(gamepit)


def put(path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class Library(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        steam = HOME / ".local/share/Steam"
        put(steam / "config/libraryfolders.vdf", f'"path"  "{steam}"')
        put(steam / "steamapps/appmanifest_1.acf", '"appid" "1"\n"name" "Real Game"')
        put(steam / "steamapps/appmanifest_2.acf", '"appid" "2"\n"name" "Proton 9.0"')
        put(HOME / "games/Sword Quest/bin/SwordQuest.exe")
        put(HOME / "games/Sword Quest/SwordData/Content/a.txt")
        put(HOME / "games/Sword Quest/Logs/a.txt")
        put(HOME / "win/Users/me/AppData/Local/Other/Logs/x.log")
        put(HOME / "games/Installer/setup-1.bin")
        user = HOME / "win/Users/me"
        put(user / "AppData/Roaming/SwordQuest/slot1.sav", "windows")
        put(user / "AppData/Local/SwordData/options.ini")
        put(user / "AppData/Local/Riot Games/League of Legends/settings.ini")
        put(user / "AppData/Roaming/Studio/Sword Quest/more.cfg")
        cls.data = {"games": {}, "store": "", "windows_home": str(user),
                    "folders": [str(HOME / "games")]}

    def test_1_nothing_is_added_by_itself(self):
        names = [c["name"] for c in gamepit.candidates(self.data)]
        self.assertEqual(names, ["Real Game", "Sword Quest"])
        self.assertEqual(self.data["games"], {})

    def test_2_adding_brings_only_that_games_settings(self):
        gamepit.add(self.data, "sword-quest")
        users = gamepit.PREFIXES / "sword-quest/drive_c/users/steamuser/AppData"
        copied = sorted(p.relative_to(users).as_posix() for p in users.rglob("*") if p.is_file())
        self.assertEqual(copied, ["Local/SwordData/options.ini",
                                  "Roaming/Studio/Sword Quest/more.cfg",
                                  "Roaming/SwordQuest/slot1.sav"])
        self.assertEqual([c["name"] for c in gamepit.candidates(self.data)], ["Real Game"])

    def test_3_importing_again_keeps_newer_linux_files(self):
        mine = gamepit.PREFIXES / "sword-quest/drive_c/users/steamuser/AppData/Roaming/SwordQuest/slot1.sav"
        mine.write_text("linux")
        os.utime(mine, (2e9, 2e9))
        gamepit.import_settings(self.data, "sword-quest")
        self.assertEqual(mine.read_text(), "linux")


    def test_4_a_picked_exe_is_named_after_its_game_folder(self):
        root = HOME / "picked"
        exe = put(root / "Deep Game [repack]/bin/x64/start.exe")
        data = {"games": {}, "windows_home": str(HOME / "win/Users/me"), "store": "",
                "folders": [str(root)]}
        gamepit.add(data, str(exe), configs=False)
        game = data["games"]["deep-game"]
        self.assertEqual(game["folder"], str(root / "Deep Game [repack]"))

    def test_5_the_window_gets_covers_and_play_time(self):
        exe = put(HOME / "shelf/Tiny/tiny.exe")
        put(HOME / "shelf/Tiny/cover.png")
        data = {"games": {"tiny": {"name": "Tiny", "exe": str(exe), "folder": str(exe.parent)}},
                "folders": []}
        gamepit.record_play("tiny", 100, 90)
        game = gamepit.library(data)["games"][0]
        self.assertEqual((game["cover"], game["seconds"], game["running"], game["missing"]),
                         (str(exe.parent / "cover.png"), 90, False, False))
        mine = put(HOME / "art.jpg")
        gamepit.set_cover(data, "tiny", str(mine))
        self.assertEqual(gamepit.library(data)["games"][0]["cover"], str(gamepit.COVERS / "tiny.jpg"))

    def test_6_options_are_checked_and_kept(self):
        exe = put(HOME / "shelf/Opt/opt.exe")
        data = {"games": {"opt": {"name": "Opt", "exe": str(exe), "folder": str(exe.parent)}},
                "folders": []}
        gamepit.set_option(data, "opt", "args", '-windowed "-name two words"')
        gamepit.set_option(data, "opt", "hud", "true")
        game = gamepit.library(data)["games"][0]
        self.assertEqual((game["args"], game["hud"]), ("-windowed '-name two words'", True))
        with self.assertRaises(SystemExit):
            gamepit.set_option(data, "opt", "sandbox", "maybe")

    def test_7_a_file_that_is_not_a_program_has_no_icon(self):
        self.assertIsNone(gamepit.exe_icon(put(HOME / "shelf/bad.exe", "not a program")))


class Menu(unittest.TestCase):
    def test_entries_keep_your_own(self):
        put(gamepit.MENU, '{"my": {"label": "Mine"}}')
        gamepit.ashura_menu()
        self.assertIn("my", gamepit.MENU.read_text())
        self.assertIn("games.add", gamepit.MENU.read_text())
        gamepit.ashura_menu(remove=True)
        self.assertEqual(gamepit.json.loads(gamepit.MENU.read_text()), {"my": {"label": "Mine"}})


if __name__ == "__main__":
    unittest.main()
