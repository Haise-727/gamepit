"""Library rules, on made-up Steam, game and Windows folders."""
import contextlib
import importlib.machinery
import importlib.util
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOME = Path(tempfile.mkdtemp())
os.environ["HOME"] = str(HOME)
# Nothing a test does may raise a real notification: this stands in for notify-send.
SENT = HOME / "notifications"
stand_in = HOME / "bin/notify-send"
stand_in.parent.mkdir()
stand_in.write_text(f'#!/bin/sh\nprintf "%s|" "$@" >> "{SENT}"\necho >> "{SENT}"\n')
stand_in.chmod(0o755)
os.environ["PATH"] = f"{stand_in.parent}:{os.environ['PATH']}"
REPO = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("gamepit_command", str(REPO / "gamepit"))
command = importlib.util.module_from_spec(importlib.util.spec_from_loader("gamepit_command", loader))
loader.exec_module(command)

from gamepitlib import (achievements, art, common, doctor, engine, games, keys, launch, menu,  # noqa: E402
                        pad, proton, remap, saves, steam, tools)

STEAM = HOME / ".local/share/Steam"
SAVE = "drive_c/users/steamuser/AppData/Roaming"


def put(path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def one_game(name, **extra):
    """A library holding one game with an .exe."""
    exe = put(HOME / "drive" / name / f"{name}.exe")
    ident = common.slug(name)
    data = {"games": {ident: {"name": name, "exe": str(exe), "folder": str(exe.parent), "saves": [], **extra}},
            "folders": [str(HOME / "drive")], "store": "", "windows_home": str(HOME / "win/Users/me")}
    return data, ident


class Library(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        put(STEAM / "config/libraryfolders.vdf", f'"path"  "{STEAM}"')
        put(STEAM / "steamapps/appmanifest_1.acf", '"appid" "1"\n"name" "Real Game"')
        put(STEAM / "steamapps/appmanifest_2.acf", '"appid" "2"\n"name" "Proton 9.0"')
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
        names = [c["name"] for c in games.candidates(self.data)]
        self.assertEqual(names, ["Real Game", "Sword Quest"])
        self.assertEqual(self.data["games"], {})

    def test_2_adding_brings_only_that_games_settings(self):
        games.add(self.data, "sword-quest")
        users = common.PREFIXES / "sword-quest/drive_c/users/steamuser/AppData"
        copied = sorted(p.relative_to(users).as_posix() for p in users.rglob("*") if p.is_file())
        self.assertEqual(copied, ["Local/SwordData/options.ini",
                                  "Roaming/Studio/Sword Quest/more.cfg",
                                  "Roaming/SwordQuest/slot1.sav"])
        self.assertEqual([c["name"] for c in games.candidates(self.data)], ["Real Game"])

    def test_3_importing_again_keeps_newer_linux_files(self):
        mine = common.PREFIXES / "sword-quest" / SAVE / "SwordQuest/slot1.sav"
        mine.write_text("linux")
        os.utime(mine, (2e9, 2e9))
        saves.import_settings(self.data, "sword-quest")
        self.assertEqual(mine.read_text(), "linux")

    def test_4_a_picked_exe_is_named_after_its_game_folder(self):
        root = HOME / "picked"
        exe = put(root / "Deep Game [repack]/bin/x64/start.exe")
        data = {"games": {}, "windows_home": str(HOME / "win/Users/me"), "store": "",
                "folders": [str(root)]}
        games.add(data, str(exe), configs=False)
        self.assertEqual(data["games"]["deep-game"]["folder"], str(root / "Deep Game [repack]"))


class Window(unittest.TestCase):
    def test_covers_and_play_time(self):
        data, ident = one_game("Tiny")
        put(HOME / "drive/Tiny/cover.png")
        launch.record_play(ident, 100, 90)
        game = command.library(data)["games"][0]
        self.assertEqual((game["cover"], game["seconds"], game["running"], game["missing"]),
                         (str(HOME / "drive/Tiny/cover.png"), 90, False, False))
        art.set_picture(data, ident, str(put(HOME / "art.jpg")))
        self.assertEqual(command.library(data)["games"][0]["cover"], str(common.COVERS / "tiny.jpg"))

    def test_steam_play_time_is_steams_own(self):
        put(STEAM / "userdata/7/config/localconfig.vdf",
            '"apps"\n{\n\t"1"\n\t{\n\t\t"LastPlayed"\t\t"500"\n\t\t"Playtime"\t\t"3"\n\t}\n}\n')
        data = {"games": {"real": {"name": "Real Game", "steam": "1"}}, "folders": []}
        game = command.library(data)["games"][0]
        self.assertEqual((game["last"], game["seconds"], game["exe"]), (500, 180, ""))

    def test_a_running_steam_game_is_seen_and_stopped(self):
        sleeper = [sys.executable, "-c", "import time; time.sleep(30)"]
        reaper = subprocess.Popen([*sleeper, "SteamLaunch", "AppId=4242001"])
        game = subprocess.Popen(sleeper, env={**os.environ, "SteamAppId": "4242001"})
        try:
            time.sleep(0.3)
            self.assertIn("4242001", steam.running())
            self.assertAlmostEqual(steam.started("4242001"), time.time(), delta=3)  # for "playing for"
            self.assertEqual(steam.started("1"), 0)
            self.assertEqual(steam.stop("4242001"), 1)
            game.wait(5)
        finally:
            reaper.kill()
            game.kill()
            reaper.wait()
            game.wait()

    def test_a_steam_launch_is_followed_and_can_be_cancelled(self):
        now = lambda ago=0: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - ago))
        line = "[{}] GameAction [AppID 4242002, ActionID 1] : LaunchApp {}\n"
        log = put(STEAM / "logs/console_log.txt",
                  line.format(now(5), 'changed task to SynchronizingCloud with ""')
                  + line.format(now(5), 'waiting for user response to SynchronizingControllerConfig "x"'))
        data = {"games": {"slow": {"name": "Slow", "steam": "4242002"}}, "folders": []}
        common.RUNNING.mkdir(parents=True, exist_ok=True)
        mark = common.RUNNING / "slow"
        mark.write_text("0 starting")
        os.utime(mark, (time.time() - 10, time.time() - 10))
        row = command.library(data)["games"][0]
        self.assertEqual((row["phase"], row["step"], row["asking"]),
                         ("starting", "Syncing the controller layout", True))
        sent, real = [], launch.detach
        launch.detach = lambda words, **more: sent.append(words[-2:])
        try:
            launch.stop(data, "slow")
        finally:
            launch.detach = real
        self.assertEqual(sent, [["cancel-watch", "slow"]])
        self.assertEqual(command.library(data)["games"][0]["phase"], "")
        # the game appears after all: the watcher closes it
        game = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)",
                                 "SteamLaunch", "AppId=4242002"],
                                env={**os.environ, "SteamAppId": "4242002"})
        try:
            time.sleep(0.3)
            launch.cancel_watch(data, "slow", patience=2)
            self.assertIsNotNone(game.wait(5))
        finally:
            game.kill()
        self.assertFalse(mark.exists())
        # a launch Steam gave up on is not shown as starting
        mark.write_text("0 starting")
        os.utime(mark, (time.time() - 10, time.time() - 10))
        put(STEAM / "logs/compat_log.txt",
            f"[{now()}] ReleaseSession: appID 4242002 session x released, 0 left\n")
        self.assertEqual(command.library(data)["games"][0]["phase"], "")
        log.unlink()

    def test_time_played_is_kept_however_the_launcher_ends(self):
        real, launch.BEAT = launch.BEAT, 0.3
        try:
            with self.assertRaises(SystemExit):
                with launch.timed("cut"):
                    time.sleep(1.4)
                    seen = common.read_json(common.STATE / "played.json", {})["cut"]
                    raise SystemExit(143)
        finally:
            launch.BEAT = real
        self.assertGreaterEqual(seen["seconds"], 1)   # written while still playing
        final = common.read_json(common.STATE / "played.json", {})["cut"]
        self.assertEqual(final["last"], seen["last"])
        self.assertGreaterEqual(final["seconds"], seen["seconds"])

    def test_game_mode_is_asked_for_from_outside_the_game(self):
        data, ident = one_game("Quick", sandbox=False)
        self.assertEqual(launch.wrapper(data, ident, data["games"][ident], common.PREFIXES / ident), [])
        stand_in = put(HOME / "bin/gamemoded", "#!/bin/sh\nexec sleep 30\n")
        stand_in.chmod(0o755)
        asked, real = [], subprocess.Popen

        def watch(words, **how):
            asked.append(real(words, **how))
            return asked[-1]
        launch.subprocess.Popen = watch
        try:
            with launch.performance({}):
                self.assertIsNone(asked[0].poll())  # held for as long as the game runs
            with launch.performance({"gamemode": False}):
                pass
        finally:
            launch.subprocess.Popen = real
            stand_in.unlink()
        self.assertEqual(len(asked), 1)
        self.assertIsNotNone(asked[0].poll())  # and let go afterwards

    def test_a_backslash_reaches_the_notification(self):
        common.notify("", "install it to G:\\")
        self.assertIn("G:\\\\|", SENT.read_text())  # doubled, as notify-send reads it

    def test_options_are_checked_and_kept(self):
        data, ident = one_game("Opt")
        games.set_option(data, ident, "args", '-windowed "-name two words"')
        games.set_option(data, ident, "env", "PROTON_LOG=1 NAME=a=b")
        games.set_option(data, ident, "fps", "60")
        games.set_option(data, ident, "verbs", "vcrun2022 d3dx9")
        game = command.library(data)["games"][0]
        self.assertEqual((game["args"], game["env"], game["fps"], game["verbs"]),
                         ("-windowed '-name two words'", "PROTON_LOG=1 NAME=a=b", 60, "vcrun2022 d3dx9"))
        for key, value in (("sandbox", "maybe"), ("fps", "9"), ("env", "WINEPREFIX=/x"),
                           ("env", "novalue"), ("verbs", "-q;rm")):
            with self.assertRaises(SystemExit, msg=f"{key}={value}"):
                games.set_option(data, ident, key, value)


class Space(unittest.TestCase):
    def test_removing_keeps_shared_saves_and_a_copy_of_the_rest(self):
        data, ident = one_game("Gone")
        prefix = common.PREFIXES / ident
        put(prefix / SAVE / "Gone/settings.ini", "mine")
        shared = HOME / "shared-saves/gone"
        put(shared / "slot.sav", "keep me")
        (prefix / SAVE / "Linked").symlink_to(shared, target_is_directory=True)
        tools.remove(data, ident, delete_files=True)
        self.assertNotIn(ident, data["games"])
        self.assertFalse(prefix.exists())
        self.assertEqual((shared / "slot.sav").read_text(), "keep me")
        self.assertTrue((HOME / "drive/Gone/Gone.exe").is_file())
        copies = list((common.STATE / "backups" / ident).rglob("settings.ini"))
        self.assertEqual([c.read_text() for c in copies], ["mine"])

    def test_only_folders_of_no_game_are_leftovers(self):
        data, ident = one_game("Kept")
        put(common.PREFIXES / ident / "user.reg")
        put(common.PREFIXES / "old-thing/user.reg", "12345")
        names = [e["name"] for e in tools.leftovers(data)]
        self.assertIn("old-thing", names)
        self.assertNotIn(ident, names)
        for bad in (ident, "..", "nothing"):
            with self.assertRaises(SystemExit):
                tools.delete_leftover(data, bad)
        tools.delete_leftover(data, "old-thing")
        self.assertFalse((common.PREFIXES / "old-thing").exists())

    def test_a_proton_version_in_use_stays(self):
        for name in ("GE-Proton9-1", "GE-Proton10-2"):
            put(common.COMPAT / name / "proton")
        data, _ = one_game("Old", proton="GE-Proton9-1")
        for name in ("GE-Proton9-1", "GE-Proton10-2", "../evil"):
            with self.assertRaises(SystemExit):
                proton.remove(data, name)
        data["games"]["old"]["proton"] = ""
        proton.remove(data, "GE-Proton9-1")
        self.assertEqual(proton.versions(), ["GE-Proton10-2"])


class Sharing(unittest.TestCase):
    def test_both_systems_get_one_copy_and_nothing_is_lost(self):
        data, ident = one_game("Quest")
        inside = common.PREFIXES / ident / SAVE / "Quest"
        put(inside / "slot.sav", "from linux")
        put(HOME / "win/Users/me/AppData/Roaming/Quest/slot.sav", "from windows")
        state = saves.status(data, ident)
        self.assertTrue(state["possible"] and state["linux"] and state["windows"])
        with self.assertRaises(SystemExit):  # it has to be told which to keep
            saves.share(data, ident)
        saves.share(data, ident, "windows")
        shared = HOME / "drive/_saves" / ident / "AppData/Quest"
        self.assertTrue(inside.is_symlink())
        self.assertEqual((inside / "slot.sav").read_text(), "from windows")
        self.assertEqual((shared / "slot.sav").read_text(), "from windows")
        aside = common.STATE / "backups" / ident
        self.assertEqual(sorted({p.read_text() for p in aside.rglob("slot.sav")}),
                         ["from linux", "from windows"])
        self.assertTrue((HOME / "drive/_saves/link-saves.bat").is_file())
        saves.unshare(data, ident)
        self.assertFalse(inside.is_symlink())
        self.assertEqual((inside / "slot.sav").read_text(), "from windows")
        self.assertTrue((shared / "slot.sav").is_file())
        # turning it on again must not lose what Linux saved in between
        (inside / "slot.sav").write_text("later")
        saves.share(data, ident, "linux")
        self.assertEqual((inside / "slot.sav").read_text(), "later")

    def test_saves_made_while_playing_do_not_undo_library_changes(self):
        data, ident = one_game("Longplay")
        data.update(cross_save=True, store=str(HOME / "longstore"))
        common.store_config(data)
        real = {name: getattr(launch, name) for name in ("wrapper", "starter", "environment", "calm_desktop")}

        def start(*words, at=None):
            if words[0].endswith("Longplay.exe"):  # another game is added while this one is up
                now = common.load()
                now["games"]["later"] = {"name": "Later", "exe": "/x/later.exe", "folder": "/x", "saves": []}
                common.store_config(now)
                put(common.PREFIXES / ident / SAVE / "Longplay/slot1.sav")
            return 0
        launch.wrapper, launch.environment = lambda *a, **k: [], lambda *a, **k: {}
        launch.starter, launch.calm_desktop = lambda *a: start, lambda game: contextlib.nullcontext()
        try:
            launch.run(data, ident)
        finally:
            for name, value in real.items():
                setattr(launch, name, value)
        after = common.load()["games"]
        common.CONFIG.unlink()
        self.assertIn("later", after)
        self.assertEqual(after[ident]["saves"], ["AppData:Longplay"])

    def test_named_copies_do_not_push_out_the_dated_ones(self):
        store, ident = HOME / "keepstore", "keeper"
        (store / ident).mkdir(parents=True)
        (store / ident / "slot.sav").write_text("now")
        kept = common.STATE / "backups" / ident
        for n in range(12):
            (kept / f"share-202601{n + 1:02}-000000").mkdir(parents=True)
            (kept / f"202601{n + 1:02}-000000").mkdir()
        saves.backup({"store": str(store)}, ident)
        names = [p.name for p in kept.iterdir()]
        self.assertEqual(sum(n.startswith("share-") for n in names), 12)
        dated = sorted(n for n in names if n[0].isdigit())
        self.assertEqual(len(dated), 10)
        self.assertEqual((kept / dated[-1] / "slot.sav").read_text(), "now")

    def test_no_save_yet_means_nothing_to_share(self):
        data, ident = one_game("Fresh")
        state = saves.status(data, ident)
        self.assertFalse(state["possible"])
        self.assertIn("Play once", state["why"])


class Installing(unittest.TestCase):
    def test_a_name_is_read_from_the_setup_file(self):
        self.assertEqual(tools.title_from(Path("/x/setup_hollow_knight_1.5.78.exe")), "Hollow Knight")
        self.assertEqual(tools.title_from(Path("/x/Arknights_EN_Gamelauncher-1.8.1-setup.exe")),
                         "Arknights EN Gamelauncher")
        self.assertEqual(tools.title_from(Path("/x/My Game/setup.exe")), "My Game")

    def test_the_game_is_offered_and_windows_own_programs_are_not(self):
        root = HOME / "installed/drive_c"
        put(root / "windows/notepad.exe", "n" * 50)
        put(root / "Program Files/Game/unins000.exe", "u" * 60)
        put(root / "Program Files/Game/game.exe", "g" * 40)
        put(root / "Program Files/Game/config.exe", "c" * 10)
        self.assertEqual([p.name for p in tools.programs(root)], ["game.exe", "config.exe"])

    def test_finishing_adds_the_chosen_program(self):
        data = {"games": {}, "folders": [], "store": "", "windows_home": str(HOME / "win/Users/me")}
        exe = put(common.PREFIXES / "made/drive_c/Games/Made/made.exe")
        common.write_json(tools.INSTALLS / "made.json", {"id": "made", "name": "Made", "setup": "s.exe",
                                                         "target": "", "state": "choose", "exes": [str(exe)]})
        tools.install_finish(data, "made", str(exe))
        self.assertEqual(data["games"]["made"]["exe"], str(exe))
        self.assertEqual(tools.installs(), [])


class Doctor(unittest.TestCase):
    def test_a_log_is_put_into_words(self):
        why, hint = doctor.diagnose("0024:err:module:import_dll Library MSVCP140.dll (which is needed by x)".replace("MSVCP", "msvcp"))
        self.assertIn("Visual C++", why)
        self.assertIn("vcrun2022", hint)
        why, _ = doctor.diagnose("err:module:import_dll Library steam_api64.dll (which is needed by y)")
        self.assertIn("steam_api64.dll", why)
        self.assertIn("read only", doctor.diagnose("mkdir: Read-only file system")[0])
        self.assertIsNone(doctor.diagnose("fixme:ntdll:NtQuerySystemInformation stub"))

    def test_the_check_names_a_missing_game_and_the_worst_comes_first(self):
        data, ident = one_game("Lost")
        Path(data["games"][ident]["exe"]).unlink()
        found = doctor.checks(data)
        mine = next(c for c in found if c["id"] == "game:lost")
        self.assertEqual(mine["state"], "fail")
        self.assertEqual([c["state"] for c in found], sorted((c["state"] for c in found),
                                                            key=["fail", "warn", "ok"].index))

    def test_a_failed_start_is_kept_until_it_works(self):
        data, ident = one_game("Broke")
        log = put(HOME / "broke.log", "bwrap: setting up uid map: Permission denied")
        doctor.closed_early(ident, log)
        self.assertEqual(command.library(data)["games"][0]["problem"]["why"], "The sandbox could not start.")
        doctor.clear_problem(ident)
        self.assertIsNone(command.library(data)["games"][0]["problem"])

    def test_each_kind_of_system_is_told_its_own_command(self):
        release = put(HOME / "os-release", 'ID=linuxmint\nID_LIKE="ubuntu debian"\n')
        self.assertEqual(doctor.family(str(release)), "debian")
        self.assertEqual(doctor.family(str(put(HOME / "os-release", "ID=arch\n"))), "arch")

    def test_a_broken_library_file_is_said_plainly(self):
        home = Path(tempfile.mkdtemp())
        put(home / ".config/gamepit/games.json", "{ not json")
        SENT.unlink(missing_ok=True)
        done = subprocess.run([sys.executable, str(REPO / "gamepit"), "list"], capture_output=True,
                              text=True, env={**os.environ, "HOME": str(home)})
        self.assertEqual(done.returncode, 1)
        self.assertIn("cannot read", done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        # with nothing to print to, it is said in a notification, headed gamepit
        self.assertIn("-a|gamepit|gamepit|cannot read", SENT.read_text())


def k(name):
    return keys.code(name)


class Keys(unittest.TestCase):
    def test_one_key_types_another_and_lets_go_the_same_way(self):
        mapper = engine.Mapper()
        mapper.load({k("KPSLASH"): k("Q")}, {})
        self.assertEqual(mapper.feed(k("KPSLASH"), 1, 0), [(k("Q"), 1)])
        # the rules change while it is held: it still comes up as what it became
        mapper.load({}, {})
        self.assertEqual(mapper.feed(k("KPSLASH"), 0, 1), [(k("Q"), 0)])
        self.assertTrue(mapper.idle())

    def test_two_keys_typing_the_same_one_do_not_let_go_early(self):
        mapper = engine.Mapper()
        mapper.load({k("KPASTERISK"): k("W")}, {})
        self.assertEqual(mapper.feed(k("W"), 1, 0), [(k("W"), 1)])
        self.assertEqual(mapper.feed(k("KPASTERISK"), 1, 0), [])
        self.assertEqual(mapper.feed(k("W"), 0, 0), [])
        self.assertEqual(mapper.feed(k("KPASTERISK"), 0, 0), [(k("W"), 0)])

    def test_a_macro_presses_in_order_and_leaves_nothing_down(self):
        mapper = engine.Mapper()
        mapper.load({}, {k("F5"): (remap.parse_steps("E, wait 100, SHIFT+W 500, R down"), "once")})
        typed = mapper.feed(k("F5"), 1, 0)
        for now in (0.031, 0.2, 0.3, 0.9, 1.5):
            typed += mapper.tick(now)
        shift, w, e, r = k("SHIFT"), k("W"), k("E"), k("R")
        self.assertEqual(typed, [(e, 1), (e, 0), (shift, 1), (w, 1), (w, 0), (shift, 0), (r, 1), (r, 0)])
        self.assertEqual((mapper.feed(k("F5"), 0, 2), mapper.idle()), ([], True))

    def test_held_and_toggled_macros_stop(self):
        mapper = engine.Mapper()
        turbo = remap.parse_steps("E")
        mapper.load({}, {k("F6"): (turbo, "hold"), k("F7"): (turbo, "toggle")})
        first = mapper.feed(k("F6"), 1, 0)
        self.assertEqual(first, [(k("E"), 1)])
        self.assertEqual(mapper.tick(0.04), [(k("E"), 0)])
        self.assertEqual(mapper.tick(0.2), [(k("E"), 1)])      # round again
        self.assertEqual(mapper.feed(k("F6"), 0, 0.21), [(k("E"), 0)])
        self.assertIsNone(mapper.next_time())
        mapper.feed(k("F7"), 1, 1)
        mapper.feed(k("F7"), 0, 1)
        self.assertIsNotNone(mapper.next_time())               # goes on after letting go
        self.assertEqual(mapper.feed(k("F7"), 1, 1.01), [(k("E"), 0)])
        self.assertIsNone(mapper.next_time())

    def test_a_long_pause_cannot_run_away(self):
        for steps in ("wait 100", "Q, wait 61000", "nokey", "Q then W", "wait x"):
            with self.assertRaises(SystemExit, msg=steps):
                remap.parse_steps(steps)

    def test_anti_cheat_leaves_only_one_key_for_one_key(self):
        data = remap.load()
        remap.set_key(data, "all", "KPSLASH", "Q")
        remap.set_macro(data, "all", "F5", "E", "hold")
        remap.set_key(data, "mine", "CAPS", "CTRL")
        remap.set_game(data, "mine", "own")
        table, macros = remap.rules_for(data, "mine", protected="")
        self.assertEqual(table, {k("KPSLASH"): k("Q"), k("CAPS"): k("CTRL")})
        self.assertEqual(list(macros), [k("F5")])
        table, macros = remap.rules_for(data, "mine", protected="BattlEye")
        self.assertEqual((len(table), macros), (2, {}))
        remap.set_game(data, "mine", "only")  # a profile of its own, without the shared keys
        self.assertEqual(remap.rules_for(data, "mine", ""), ({k("CAPS"): k("CTRL")}, {}))
        self.assertEqual(remap.report(data, {}, "all")["profiles"], {"mine": "only"})
        remap.set_game(data, "mine", "off")
        self.assertEqual(remap.rules_for(data, "mine", ""), ({}, {}))
        for source, target in (("MOUSE4", "Q"), ("ESC", "Q"), ("Q", "nokey")):
            with self.assertRaises(SystemExit):
                remap.set_key(data, "all", source, target)

    def test_anti_cheat_is_seen_in_a_games_folder(self):
        game = HOME / "online/Shooter"
        put(game / "bin/EasyAntiCheat/EasyAntiCheat_x64.dll")
        put(HOME / "online/Story/bin/story.exe")
        self.assertEqual(remap.anticheat_in(game), "Easy Anti-Cheat")
        self.assertEqual(remap.anticheat_in(HOME / "online/Story"), "")
        self.assertEqual(remap.anticheat_in(HOME / "nowhere"), "")

    def test_anti_cheat_is_seen_in_a_steam_game(self):
        put(STEAM / "config/libraryfolders.vdf", f'"path"  "{STEAM}"')
        put(STEAM / "steamapps/appmanifest_77.acf", '"appid" "77"\n"name" "Online"\n"installdir" "On Line"')
        put(STEAM / "steamapps/common/On Line/BattlEye/BEService.exe")
        library = {"online": {"name": "Online", "steam": "77"}}
        try:
            self.assertEqual(remap.anticheat_of({"anticheat": []}, library, "online"), "BattlEye")
            self.assertEqual(remap.anticheat_of({"anticheat": []}, {}, "steam:77"), "BattlEye")
        finally:
            (STEAM / "steamapps/appmanifest_77.acf").unlink()

    def test_only_games_count_as_games(self):
        data = remap.load()
        library = {"mine": {"name": "Mine", "steam": "55"}}
        of = lambda **window: remap.game_of_window(data, library, window)
        self.assertEqual(of(**{"class": "steam_app_55"}), "mine")
        self.assertEqual(of(**{"class": "steam_app_56"}), "steam:56")
        self.assertEqual(of(**{"class": "thing.exe"}), "other")
        self.assertIsNone(of(**{"class": "steam", "title": "Steam"}))
        self.assertIsNone(of(**{"class": "kitty", "title": "vim"}))
        self.assertIsNone(of(**{"class": "explorer.exe"}))
        self.assertIsNone(of())
        remap.edit_list(data, "include", "add", "Factorio")
        self.assertEqual(of(**{"class": "factorio"}), "other")
        remap.edit_list(data, "exclude", "add", "thing")
        self.assertIsNone(of(**{"class": "thing.exe"}))
        # started by gamepit: its Windows folder says which game it is
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"],
                                 env={**os.environ, "WINEPREFIX": str(common.PREFIXES / "boxed")})
        try:
            time.sleep(0.2)
            self.assertEqual(of(**{"class": "x.exe", "pid": child.pid}), "boxed")
        finally:
            child.kill()
            child.wait()

    def test_a_sandboxed_game_gets_no_keyboard(self):
        data, ident = one_game("Boxed")
        real, keys.keyboard_nodes = keys.keyboard_nodes, lambda: ["/dev/null"]
        try:
            words = launch.sandbox(data, ident, data["games"][ident], common.PREFIXES / ident)
        finally:
            keys.keyboard_nodes = real
        hidden = [words[i + 2] for i, w in enumerate(words) if w == "--dev-bind" and words[i + 1] == "/dev/null"]
        self.assertIn("/dev/null", hidden)
        self.assertLess(words.index("/dev"), words.index("/dev/null"))  # over /dev, not under it

    def test_a_sandbox_hides_the_drives_that_are_there(self):
        here, missing = HOME / "here", HOME / "missing"
        (here / "disk").mkdir(parents=True)
        mounts = put(HOME / "mounts", f"/dev/a / ext4\n/dev/b {here}/disk ntfs\n/dev/c /usr ext4\n"
                     "proc /proc proc\n/dev/d /gone-drive ext4\n")
        # A folder the system does not have cannot be covered: the sandbox would not start.
        self.assertEqual(launch.drives(mounts, (str(here), str(missing))), [here])
        mounts.write_text("/dev/b /lost+found ext4\n" if Path("/lost+found").is_dir() else "")
        self.assertEqual(launch.drives(mounts, ()), [Path("/lost+found")] if mounts.read_text() else [])

    def test_bat_can_be_added_and_launched_in_sandbox(self):
        data = common.load()
        bat = put(HOME / "drive/ToolApp/ToolApp.bat", "@echo off\n")
        games.add(data, str(bat), configs=False)
        self.assertEqual(data["games"]["toolapp"]["exe"], str(bat))
        other = put(HOME / "drive/ToolApp/Alt.bat", "@echo off\n")
        games.set_option(data, "toolapp", "exe", str(other))
        self.assertEqual(data["games"]["toolapp"]["exe"], str(other))
        prefix = common.PREFIXES / "toolapp"
        prefix.mkdir(parents=True, exist_ok=True)
        (prefix / "user.reg").write_text("")
        calls = []
        real_starter, real_proton = launch.starter, launch.proton_path
        real_bwrap = launch.shutil.which("bwrap")
        launch.proton_path = lambda g: Path("/tmp/proton")
        def fake_starter(wrap, env, out, cwd):
            calls.append((wrap, cwd))
            return lambda *cmd, at=None: (calls.append(cmd), 0)[1]
        launch.starter = fake_starter
        try:
            if real_bwrap:
                launch.run(data, "toolapp")
                self.assertEqual(calls[0][0][0], "bwrap")
                self.assertEqual(calls[1], (str(other),))
                self.assertEqual(tools.windows_command(other), [str(other)])
        finally:
            launch.starter, launch.proton_path = real_starter, real_proton

    def test_hidden_games_stay_out_of_list_and_get_agent_markers(self):
        data, ident = one_game("SecretGame")
        data["games"]["plain"] = {"name": "Plain", "exe": "", "saves": []}
        folder = Path(data["games"][ident]["folder"])
        games.set_option(data, ident, "hidden", "true")
        self.assertTrue((folder / "DO_NOT_READ_AGENTS.txt").is_file())
        self.assertTrue((common.CONFIG.parent / "AGENTS_STAY_AWAY.md").is_file())

        def answer(command, *flags):
            out = subprocess.run([sys.executable, str(REPO / "gamepit"), command, *flags],
                                 capture_output=True, text=True, check=True).stdout
            rows = common.json.loads(out)
            return sorted(g["id"] for g in (rows["games"] if command == "library" else rows))

        def check(command, *json_flag):
            self.assertEqual(answer(command, *json_flag), ["plain"])
            self.assertEqual(answer(command, *json_flag, "--all"), ["plain"])
            self.assertEqual(answer(command, *json_flag, "--hidden"), [ident])
            self.assertEqual(answer(command, *json_flag, "--all", "--hidden"), sorted(["plain", ident]))

        check("list", "--json")
        check("library")
        blocked = subprocess.run([sys.executable, str(REPO / "gamepit"), "privacy", "off"],
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("interactive terminal", blocked.stderr)
        games.set_agent_privacy(data, False)
        self.assertFalse((folder / "DO_NOT_READ_AGENTS.txt").exists())
        self.assertFalse((common.CONFIG.parent / "AGENTS_STAY_AWAY.md").exists())
        check("list", "--json")  # the switch is about the notes, not about what is listed
        games.set_agent_privacy(data, True)
        self.assertTrue((folder / "DO_NOT_READ_AGENTS.txt").is_file())
        games.set_option(data, ident, "hidden", "false")
        self.assertFalse((folder / "DO_NOT_READ_AGENTS.txt").exists())

    def test_folders_a_game_is_let_into(self):
        data, ident = one_game("Modded")
        game = data["games"][ident]
        outside = HOME / "shelf"
        read = put(outside / "mods/a.txt").parent
        change = put(outside / "exports/b.txt").parent
        secret = put(outside / "private/c.txt")
        for refused in (str(HOME), "/", str(HOME.parent)):
            with self.assertRaises(SystemExit):
                games.set_access(data, ident, "add", refused)
        with self.assertRaises(SystemExit):
            games.set_access(data, ident, "add", str(common.CONFIG.parent), write=True)
        games.set_access(data, ident, "add", str(read))
        games.set_access(data, ident, "add", str(change))
        games.set_access(data, ident, "add", str(change), write=True)
        games.set_access(data, ident, "add", str(read))  # again: it keeps its place
        self.assertEqual(game["access"], [{"path": str(read), "write": False}, {"path": str(change), "write": True}])

        if launch.shutil.which("bwrap"):
            prefix = HOME / "prefix-modded"
            prefix.mkdir(exist_ok=True)

            def inside(script, **how):
                wrap = launch.sandbox(data, ident, game, prefix, **how)
                return subprocess.run([*wrap, "sh", "-c", script], capture_output=True, text=True).returncode

            self.assertEqual(inside(f"cat {read}/a.txt"), 0)
            self.assertNotEqual(inside(f"touch {read}/new"), 0)
            self.assertEqual(inside(f"touch {change}/new"), 0)
            self.assertTrue((change / "new").is_file())
            self.assertNotEqual(inside(f"cat {secret}"), 0)
            self.assertNotEqual(inside(f"cat {read}/a.txt", write=[]), 0)  # setting up, not playing
            # a folder holding the game's own does not stop it writing there
            games.set_access(data, ident, "add", str(Path(game["folder"]).parent))
            self.assertEqual(inside(f"touch '{game['folder']}/kept'"), 0)

        games.set_access(data, ident, "remove", str(read))
        self.assertNotIn(str(read), [e["path"] for e in game["access"]])
        with self.assertRaises(SystemExit):
            games.set_access(data, ident, "remove", str(read))

    def test_nested_game_inside_another_games_folder_can_be_added(self):
        root = HOME / "nested_root"
        data = common.load()
        data["folders"] = [str(root)]
        outer = put(root / "OuterGame/Outer.exe")
        inner = put(root / "OuterGame/InnerGame/Inner.exe")
        games.add(data, str(outer), configs=False)
        games.add(data, str(inner), configs=False)
        self.assertIn("outergame", data["games"])
        self.assertIn("innergame", data["games"])
        self.assertEqual(data["games"]["innergame"]["folder"], str(inner.parent))
        # Also works when the first game's folder is itself nested under the container.
        root2 = HOME / "nested_root2"
        data["folders"] = [str(root2)]
        sub_a = put(root2 / "Container/SubA/A.exe")
        sub_b = put(root2 / "Container/SubB/B.exe")
        games.add(data, str(sub_a), name="SubA", configs=False)
        self.assertEqual(data["games"]["suba"]["folder"], str(sub_a.parent))
        games.add(data, str(sub_b), configs=False)
        self.assertIn("subb", data["games"])
        self.assertEqual(data["games"]["subb"]["folder"], str(sub_b.parent))
        # A folder of games none of which is added yet, each in a repack's folder.
        root3 = HOME / "nested_root3"
        data3 = common.load()
        data3["folders"] = [str(root3)]
        deep = put(root3 / "Kept/Tide Glass v1.0/Tide Glass/TideGlass.exe")
        put(root3 / "Kept/Other Thing/OtherThing.exe")
        games.add(data3, str(deep), configs=False)
        self.assertEqual(data3["games"]["tide-glass"]["folder"], str(deep.parent))
        # A wrapper on its own keeps the outer folder and its name.
        wrapped = put(root3 / "Good Name/site-download/Good Name Full/g.exe")
        games.add(data3, str(wrapped), configs=False)
        self.assertEqual(data3["games"]["good-name"]["folder"], str(root3 / "Good Name"))

    def test_a_game_keeps_all_its_files_in_reach(self):
        root = HOME / "shapes"
        put(root / "Alpha/Engine/x.dll")
        put(root / "Beta/Maps/m.dat")
        put(root / "Gamma/data/d.dat")
        for program, folder in (("Alpha/Proj/Binaries/Win64/a.exe", "Alpha"),
                                ("Beta/System/b.exe", "Beta"), ("Gamma/bin64/g.exe", "Gamma")):
            exe = put(root / program)
            data = {"games": {}, "folders": [str(root)]}
            self.assertEqual(games.game_folder(data, exe), root / folder, program)
        three = [put(root / f"Kept/{name}/{name}.exe") for name in ("One", "Two", "Three")]
        data = {"games": {}, "folders": [str(root)]}
        self.assertEqual(games.game_folder(data, three[0]), root / "Kept/One")

    def test_folder_never_climbs_to_your_home(self):
        data = {"games": {}, "folders": []}
        for program in ("Games/tool.exe", "Games/bin/tool.exe", "data/tool.exe"):
            exe = put(HOME / program)
            self.assertEqual(games.game_folder(data, exe), exe.parent, program)
        deep = put(HOME / "Downloads/Thing/bin/x64/t.exe")
        self.assertEqual(games.game_folder(data, deep), HOME / "Downloads/Thing")

    def test_art_lookup_strips_version_tags_and_falls_back(self):
        self.assertEqual(art.clean_title("Tide Glass v1.03 Uncensored"), "Tide Glass")
        self.assertEqual(art.clean_title("My Game - Build 1234 Eng"), "My Game")
        tried = []
        real_match = art.match_app
        art.match_app = lambda name, whole=False: (tried.append(name), "999" if name == "My Game" else None)[1]
        try:
            self.assertEqual(art.find_app({"name": "My Game v2"}), "999")
            self.assertEqual(tried, ["My Game v2", "My Game"])
        finally:
            art.match_app = real_match


class Controller(unittest.TestCase):
    def test_presses_become_words_and_a_held_direction_repeats(self):
        pad_ = pad.Pad()
        self.assertEqual(pad_.feed(1, 1, 0, 0), "accept")
        self.assertEqual(pad_.feed(0, 1, 0, 0), "accept-up")
        self.assertIsNone(pad_.feed(0, 1, 1, 0))
        self.assertIsNone(pad_.feed(1, 0x81, 0, 0))  # the state sent on opening
        self.assertEqual(pad_.feed(-32767, 2, 6, 0), "left")
        self.assertIsNone(pad_.feed(-32000, 2, 6, 0.1))
        self.assertEqual(list(pad_.repeats(0.2)), [])
        self.assertEqual(list(pad_.repeats(0.5)), ["left"])
        self.assertIsNone(pad_.feed(0, 2, 6, 0.6))
        self.assertEqual(list(pad_.repeats(2)), [])

    def test_a_recording_is_read_to_the_end(self):
        recording = HOME / "pad.bin"
        recording.write_bytes(b"".join(struct.pack("IhBB", 0, v, k, n) for v, k, n in
                                       ((1, 1, 1), (32767, 2, 0), (0, 2, 0))))
        out = subprocess.run([sys.executable, str(REPO / "gamepit"), "pad", "--device", str(recording)],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.split(), ["back", "right"])

    def test_reading_the_pad_ends_with_whoever_asked(self):
        # the output pipe closes only once the reader is gone too
        asker = subprocess.Popen(["sh", "-c", f'"{sys.executable}" "{REPO / "gamepit"}" pad & sleep 1'],
                                 stdout=subprocess.PIPE)
        started = time.monotonic()
        asker.communicate(timeout=8)
        self.assertLess(time.monotonic() - started, 6)


def vdf(tree):
    """The same nested dicts, written the way Steam writes them."""
    out = b""
    for key, value in tree.items():
        name = key.encode() + b"\0"
        if isinstance(value, dict):
            out += b"\0" + name + vdf(value)
        elif isinstance(value, str):
            out += b"\1" + name + value.encode() + b"\0"
        else:
            out += b"\2" + name + struct.pack("<i", value)
    return out + b"\x08"


def bit(name, hidden="0"):
    return {"name": "API_" + name, "display": {"name": {"english": name, "token": "TOKEN"},
            "desc": {"english": "how"}, "hidden": hidden, "icon": "yes.jpg", "icon_gray": "no.jpg"}}


class Achievements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Two groups, as Steam splits a long list, and a group with nothing in it.
        schema = {"7": {"stats": {"1": {"type": "ACHIEVEMENTS", "bits": {}},
                                  "2": {"type": "ACHIEVEMENTS", "bits": {
                                      "0": bit("Start"), "31": bit("Last")}},
                                  "3": {"type": "ACHIEVEMENTS", "bits": {
                                      "1": bit("Secret", "1"), "2": bit("Found", "1")}}}}}
        # bit 31 makes Steam's number negative
        stats = {"cache": {"2": {"data": -2147483648, "AchievementTimes": {"31": 100}},
                           "3": {"data": 4, "AchievementTimes": {"2": 200}}}}
        folder = STEAM / "appcache/stats"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "UserGameStatsSchema_7.bin").write_bytes(vdf(schema))
        (folder / "UserGameStats_99_7.bin").write_bytes(vdf(stats))

    def test_counts_what_is_unlocked(self):
        self.assertEqual(achievements.count("7"), {"done": 2, "total": 4})

    def test_newest_first_and_secrets_kept(self):
        found = achievements.read("7")
        self.assertEqual([row["name"] for row in found["list"]], ["Found", "Last", "Start"])
        self.assertEqual(found["hidden"], 1)
        self.assertTrue(found["list"][0]["icon"].endswith("/7/yes.jpg"))
        self.assertTrue(found["list"][2]["icon"].endswith("/7/no.jpg"))

    def test_nothing_saved_or_broken(self):
        self.assertIsNone(achievements.read("8"))
        (STEAM / "appcache/stats/UserGameStatsSchema_9.bin").write_bytes(b"\0broken")
        self.assertIsNone(achievements.count("9"))


class Menu(unittest.TestCase):
    def test_entries_keep_your_own(self):
        put(menu.MENU, '{"my": {"label": "Mine"}}')
        menu.ashura_menu()
        self.assertIn("my", menu.MENU.read_text())
        self.assertIn("games.add", menu.MENU.read_text())
        menu.ashura_menu(remove=True)
        self.assertEqual(common.read_json(menu.MENU, {}), {"my": {"label": "Mine"}})

    def test_hidden_games_page_only_while_switched_on(self):
        data = common.load()
        data["games"] = {"plain": {"name": "Plain"}, "secret": {"name": "Secret", "hidden": True}}

        def ids(page):
            return [row["id"] for row in menu.menu_rows(data, page)]

        put(menu.MENU, "{}")
        menu.set_show_hidden(data, True)
        self.assertEqual(common.read_json(menu.MENU, None), {})  # pages never added stay out
        menu.set_show_hidden(data, False)
        menu.ashura_menu()
        for shown in (False, True, False):
            menu.set_show_hidden(data, shown)
            self.assertEqual("games.hidden" in common.read_json(menu.MENU, {}), shown)
            self.assertIn("plain", ids("games"))
            self.assertNotIn("secret", ids("games"))
            self.assertEqual("secret" in ids("hidden"), shown)
            self.assertEqual("secret" in ids("remove"), shown)


def program(path, version):
    """The smallest Windows program that carries a version block."""
    def folder(ident, value):
        return struct.pack("<IIHHHHII", 0, 0, 0, 0, 0, 1, ident, value)

    block = b"".join((key + "\0\0" + value + "\0").encode("utf-16le") for key, value in version.items())
    # type 16 (version), then one name, one language, and where the bytes are
    tree = folder(16, 0x80000018) + folder(1, 0x80000030) + folder(1033, 72)
    section = tree + struct.pack("<IIII", 0x1000 + 88, len(block), 0, 0) + block
    optional = bytearray(240)
    struct.pack_into("<H", optional, 0, 0x20B)
    struct.pack_into("<I", optional, 112 + 16, 0x1000)
    header = bytearray(64)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 0x3C, 64)
    coff = b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, len(optional), 0)
    table = struct.pack("<8sIIII16x", b".rsrc", len(section), 0x1000, len(section), 512)
    start = bytes(header) + coff + bytes(optional) + table
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(start.ljust(512, b"\0") + section)
    return path


class Icons(unittest.TestCase):
    def test_a_file_that_is_not_a_program_has_no_icon(self):
        self.assertIsNone(art.exe_icon(put(HOME / "bad.exe", "not a program")))
        self.assertEqual(art.exe_names(HOME / "bad.exe"), [])


class Names(unittest.TestCase):
    def test_a_program_says_what_it_is_called(self):
        exe = program(HOME / "named/NFS14.exe",
                      {"ProductName": "Need for Speed\u2122 Rivals", "FileDescription": "Launcher"})
        self.assertEqual(art.exe_names(exe), ["Need for Speed\u2122 Rivals"])

    def test_the_program_name_is_tried_when_the_short_one_is_unknown(self):
        exe = program(HOME / "short/PBZ.exe", {"ProductName": "Phantom Blade Zero"})
        known = {"Phantom Blade Zero": "42"}
        real, art.match_app = art.match_app, lambda name, whole=False: known.get(name)
        try:
            self.assertEqual(art.find_app({"name": "PhantomBlade0", "exe": str(exe)}), "42")
            self.assertEqual(art.find_app({"name": "Kept", "steam": "7"}), "7")
        finally:
            art.match_app = real

    def test_a_chosen_store_page_wins_over_the_name(self):
        exe = program(HOME / "picked2/Some Game/x.exe", {"ProductName": "Other"})
        data = {"games": {"some": {"name": "Some Game", "exe": str(exe), "folder": str(exe.parent)}},
                "folders": []}
        real = art.refresh
        art.refresh = lambda data, force=False, only=None: None
        try:
            art.choose_match(data, "some", "99")
            self.assertEqual(art.find_app(data["games"]["some"]), "99")
            art.choose_match(data, "some", "none")
            self.assertIsNone(art.find_app(data["games"]["some"]))
            art.choose_match(data, "some", "auto")
            self.assertNotIn("match", data["games"]["some"])
            with self.assertRaises(SystemExit):
                art.choose_match(data, "some", "../x")
        finally:
            art.refresh = real

    def test_a_game_just_added_is_looked_up(self):
        looked, saved = [], (command.look_up, command.store_config)
        command.look_up = looked.append
        try:
            exe = put(HOME / "fresh/Fresh Game/fresh.exe")
            data = {"games": {}, "folders": [str(HOME / "fresh")], "store": "",
                    "windows_home": str(HOME / "win/Users/me")}
            command.act(data, command.parser().parse_args(["add", str(exe), "--no-import"]))
            self.assertEqual(looked, ["fresh-game"])
            command.act(data, command.parser().parse_args(["rename", "fresh-game", "Better Name"]))
            self.assertEqual(looked, ["fresh-game", "fresh-game"])
        finally:
            command.look_up, command.store_config = saved


if __name__ == "__main__":
    unittest.main()
