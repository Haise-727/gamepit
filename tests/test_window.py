"""The window, loaded without a screen, on a made-up gamepit. Skipped where
PySide6 is not installed."""
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

WINDOW = Path(__file__).resolve().parents[1] / "window"
try:
    import PySide6  # noqa: F401
except ImportError:
    PySide6 = None

GAME = {"id": "some-game", "name": "Some Game", "steam": "", "running": True, "phase": "running", "step": "", "since": 100,
        "asking": False, "match": "", "problem": "", "missing": False, "favourite": False, "hidden": False,
        "last": 100, "seconds": 3600, "size": 1000, "cover": "", "hero": "", "logo": "", "icon": "",
        "about": "A game.", "year": "2026", "developer": "", "genres": [], "achievements": None}


class Icons(unittest.TestCase):
    def test_every_icon_named_is_carried(self):
        # one that is not in the cut fonts shows as its name, in letters
        listed = (WINDOW / "tools/make-icons.py").read_text().split('ICONS = """')[1].split('"""')[0].split()
        named = set()
        for file in (WINDOW / "qml").rglob("*.qml"):
            named |= set(re.findall(r'\b(?:glyph|materialIcon)\s*:\s*"([a-z_]+)"', file.read_text()))
        self.assertTrue(named)
        self.assertEqual(named - set(listed), set())


@unittest.skipIf(PySide6 is None, "PySide6 is not installed")
class Window(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        library = {"games": [GAME], "folders": [], "protons": [], "installs": [], "proton": {},
                   "has_steam": False, "remapping": False}
        fake = self.home / "gamepit"
        fake.write_text(textwrap.dedent(f"""\
            #!{sys.executable}
            import sys
            words = sys.argv[1:]
            with open({str(self.home / 'asked')!r}, "a") as log:
                print(*words, file=log)
            if words[:1] == ["library"]:
                print({json.dumps(json.dumps(library))})
            elif words[:1] == ["doctor"]:
                print('[{{"id": "x", "title": "X", "state": "fail", "detail": "d", "how": "", "fix": []}}]')
            """))
        fake.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.home), GAMEPIT_CLI=str(fake), QT_QPA_PLATFORM="offscreen",
                        QT_FORCE_STDERR_LOGGING="1", PYTHONDONTWRITEBYTECODE="1",
                        GAMEPIT_WINDOW_NAME=f"gamepit-test-{os.getpid()}", XDG_RUNTIME_DIR=str(self.home))
        self.env.pop("WAYLAND_DISPLAY", None)

    def script(self, body):
        """Run a few lines with the window's own Python side."""
        head = f"import sys\nsys.path.insert(0, {str(WINDOW)!r})\nimport host\n"
        return subprocess.run([sys.executable, "-c", head + textwrap.dedent(body)], env=self.env,
                              capture_output=True, text=True, timeout=60)

    def test_a_command_made_on_the_fly_is_heard(self):
        # PySide drops the signals of objects QML made with createObject unless
        # they are connected the right way, and then nothing ever answers
        qml = textwrap.dedent("""\
            import QtQuick
            import Gamepit
            Item {
                Component {
                    id: job
                    Process {
                        id: one
                        property var answer: null // properties of its own, as the window's jobs have
                        running: true
                        stdout: StdioCollector { onStreamFinished: if (one.answer) one.answer(text) }
                        onExited: code => { console.warn("ended", code); Qt.quit(); }
                    }
                }
                Component.onCompleted: job.createObject(this, {
                    command: ["echo", "hello"], answer: text => console.warn("heard", text.trim()) })
            }
            """)
        done = self.script(f"""
            from PySide6.QtCore import QTimer
            from PySide6.QtGui import QGuiApplication
            from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
            app = QGuiApplication([])
            qmlRegisterType(host.Process, "Gamepit", 1, 0, "Process")
            qmlRegisterType(host.StdioCollector, "Gamepit", 1, 0, "StdioCollector")
            engine = QQmlApplicationEngine()
            engine.quit.connect(app.quit)
            engine.loadData({qml!r}.encode())
            QTimer.singleShot(10000, app.quit)
            app.exec()
            """)
        self.assertIn("heard hello", done.stderr)
        self.assertIn("ended 0", done.stderr)

    def test_settings_carry_over_and_are_kept(self):
        old = self.home / ".config/ashura/config.json"
        old.parent.mkdir(parents=True)
        old.write_text(json.dumps({"games": {"coverSize": "large", "names": "not a yes or no"}}))
        done = self.script("""
            from PySide6.QtGui import QGuiApplication
            shell = host.Shell(QGuiApplication([]))
            print(shell.setting("coverSize"), shell.setting("names"), shell.setting("banner"))
            shell.save("banner", "compact")
            shell.save("nonsense", "x")
            """)
        self.assertEqual(done.stdout.split(), ["large", "False", "medium"], done.stderr)
        kept = json.loads((self.home / ".config/gamepit/window.json").read_text())
        self.assertEqual((kept["banner"], kept["coverSize"]), ("compact", "large"))
        self.assertNotIn("nonsense", kept)

    def test_every_page_loads_cleanly(self):
        for page in ("library", "add", "space", "settings", "remaps", "doctor"):
            with self.subTest(page=page):
                process = subprocess.Popen([sys.executable, str(WINDOW / "gamepit-window"), page], env=self.env,
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                time.sleep(2.5)
                self.assertIsNone(process.poll(), "the window ended by itself")
                process.terminate()
                said = process.communicate(timeout=10)[0]
                for trouble in ("TypeError", "ReferenceError", "Unable to assign", "is not a type",
                                "Cannot read property", "Traceback"):
                    self.assertNotIn(trouble, said)
        asked = (self.home / "asked").read_text()
        for command in ("library", "doctor --json", "remap show --json", "space --json", "found --json"):
            self.assertIn(command, asked)


if __name__ == "__main__":
    unittest.main()
