"""What the window's QML needs from outside: running gamepit, its own settings,
the colours to wear and a few facts about this computer. It holds no game
logic: everything about games is asked of the gamepit command."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import (Property, QFileSystemWatcher, QObject, QProcess, QTimer, QUrl, Signal,
                            Slot)
from PySide6.QtQml import QJSValue

HERE = Path(__file__).resolve().parent
HOME = Path.home()
CONFIG = HOME / ".config/gamepit/window.json"
ASHURA = HOME / ".config/ashura/config.json"
ASHURA_COLOURS = HOME / ".local/state/quickshell/user/generated/colors.json"
ASHURA_SHELL = HOME / ".config/quickshell/ashura"

DEFAULTS = {"icon": "distro", "coverSize": "medium", "banner": "medium", "names": False, "about": True,
            "textSize": "normal", "listSize": "normal", "font": "", "titleFont": "", "order": "recent", "theme": "auto"}

# Calm palettes for desktops that do not hand out their own colours.
DARK = {
    "background": "#131316", "surface_container_low": "#1a1a1e", "surface_container": "#1f1f24",
    "surface_container_high": "#29292f", "surface_container_highest": "#34343b", "on_background": "#e4e2e8",
    "on_surface": "#e4e2e8", "on_surface_variant": "#c7c5d0", "outline": "#918f9a",
    "outline_variant": "#46464f", "primary": "#b9c3ff", "on_primary": "#202c61",
    "secondary_container": "#43465a", "on_secondary_container": "#e0e1f9", "error": "#ffb4ab",
    "on_error": "#690005",
}
LIGHT = {
    "background": "#fbf8fd", "surface_container_low": "#f5f2f7", "surface_container": "#efedf1",
    "surface_container_high": "#e9e7ec", "surface_container_highest": "#e3e1e6", "on_background": "#1b1b1f",
    "on_surface": "#1b1b1f", "on_surface_variant": "#46464f", "outline": "#767680",
    "outline_variant": "#c7c5d0", "primary": "#4a5892", "on_primary": "#ffffff",
    "secondary_container": "#dee1f9", "on_secondary_container": "#161b2c", "error": "#ba1a1a",
    "on_error": "#ffffff",
}


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def plain(value):
    """A list or object from QML as Python's own."""
    return value.toVariant() if isinstance(value, QJSValue) else value


def gamepit_command():
    """How to run the gamepit this window belongs to."""
    chosen = os.environ.get("GAMEPIT_CLI")
    if chosen:
        return [chosen]
    beside = HERE.parent / "gamepit"
    if beside.is_file():
        return [sys.executable, str(beside)]
    found = shutil.which("gamepit")
    return [found] if found else []


def resolve(words):
    words = [str(w) for w in plain(words)]
    if words and words[0] == "gamepit":
        words = (gamepit_command() or ["gamepit"]) + words[1:]
    return words


class Shell(QObject):
    paletteChanged = Signal()
    settingChanged = Signal(str, "QVariant")
    raised = Signal()                           # gamepit app was run again
    pageRequested = Signal(str, arguments=["which"])

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.settings = self.read_settings()
        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(self.changed)
        self.watcher.directoryChanged.connect(self.changed)
        self.later = QTimer(self, singleShot=True, interval=250)
        self.later.timeout.connect(self.reread)
        self.colours = self.read_palette()
        self.watch()
        app.styleHints().colorSchemeChanged.connect(lambda *_: self.later.start())

    # ---------------- settings

    def read_settings(self):
        saved = read_json(CONFIG, None)
        if saved is None:  # first run: carry over what the old Ashura window had
            saved = read_json(ASHURA, {}).get("games", {})
        return {key: saved.get(key, value) if isinstance(saved.get(key, value), type(value)) else value
                for key, value in DEFAULTS.items()}

    @Slot(str, result="QVariant")
    def setting(self, key):
        return self.settings.get(key, DEFAULTS.get(key))

    @Slot(str, "QVariant")
    def save(self, key, value):
        value = plain(value)
        if key not in DEFAULTS or self.settings.get(key) == value:
            return
        self.settings[key] = value
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.settings, indent=2) + "\n")
        tmp.replace(CONFIG)
        if key == "theme":
            self.later.start()

    # ---------------- colours and fonts

    def read_palette(self):
        theme = self.settings["theme"]
        dark = self.app.styleHints().colorScheme().name != "Light"
        base = DARK if dark else LIGHT
        if theme in ("dark", "light"):
            return dict(DARK if theme == "dark" else LIGHT)
        found = read_json(ASHURA_COLOURS, {})  # made from the wallpaper, under Ashura
        return {**base, **{k: v for k, v in found.items() if k in base}}

    def watch(self):
        for path in (ASHURA_COLOURS, ASHURA_COLOURS.parent, CONFIG, CONFIG.parent, ASHURA):
            if path.exists() and str(path) not in self.watcher.files() + self.watcher.directories():
                self.watcher.addPath(str(path))

    def changed(self, *_):
        self.later.start()

    def reread(self):
        self.watch()  # a file that was replaced has to be watched again
        if CONFIG.exists():
            fresh = self.read_settings()
            for key, value in fresh.items():
                if self.settings.get(key) != value:
                    self.settings[key] = value
                    self.settingChanged.emit(key, value)
        colours = self.read_palette()
        if colours != self.colours:
            self.colours = colours
            self.paletteChanged.emit()

    @Property("QVariantMap", notify=paletteChanged)
    def palette(self):
        return self.colours

    @Property("QVariantMap", constant=True)
    def desktopFonts(self):
        fonts = read_json(ASHURA, {}).get("appearance", {}).get("fonts", {})
        usual = self.app.font().family()
        return {"main": fonts.get("main") or usual, "title": fonts.get("title") or usual}

    # ---------------- this computer

    @Property(bool, constant=True)
    def ashura(self):
        return ASHURA_SHELL.is_dir()

    @Property(str, constant=True)
    def distroIcon(self):
        release = {}
        try:
            for line in Path("/etc/os-release").read_text().splitlines():
                key, _, value = line.partition("=")
                release[key] = value.strip('"')
        except OSError:
            pass
        name, logo = release.get("ID", ""), release.get("LOGO", "")
        places = [ASHURA_SHELL / f"assets/icons/{name}-symbolic.svg",
                  *(Path(f"/usr/share/pixmaps/{logo}{end}") for end in (".svg", ".png") if logo),
                  *(Path(f"/usr/share/icons/hicolor/scalable/apps/{logo}.svg") for _ in [0] if logo),
                  ASHURA_SHELL / "assets/icons/linux-symbolic.svg"]
        return next((QUrl.fromLocalFile(str(p)).toString() for p in places if p.is_file()), "")

    @Slot(str, result=str)
    def asset(self, name):
        path = HERE / "assets" / (name + ".svg")
        return QUrl.fromLocalFile(str(path)).toString() if path.is_file() else ""

    @Slot("QVariant")
    def execDetached(self, words):
        """Start something that lives on by itself: a game, a download, a file window."""
        try:
            subprocess.Popen(resolve(words), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as error:
            print(f"gamepit-window: {error}", file=sys.stderr)

    @Slot(str, result=str)
    def env(self, name):
        return os.environ.get(name, "")

    @Slot(str)
    def copy(self, text):
        self.app.clipboard().setText(text)

    @Slot(bool)
    def setShowHidden(self, enabled):
        root = str(HERE.parent)
        if root not in sys.path:
            sys.path.insert(0, root)
        from gamepitlib import common, menu
        with common.locked("config"):
            menu.set_show_hidden(common.load(), bool(enabled))

    @Slot(bool)
    def setAgentPrivacy(self, enabled):
        """Toggle agent privacy directly from the UI without adding a CLI bypass flag."""
        root = str(HERE.parent)
        if root not in sys.path:
            sys.path.insert(0, root)
        from gamepitlib import common, games
        with common.locked("config"):
            games.set_agent_privacy(common.load(), bool(enabled))


class StdioCollector(QObject):
    """Everything a program prints, handed over when it has ended."""
    streamFinished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = bytearray()

    @Property(str, notify=streamFinished)
    def text(self):
        return self.data.decode(errors="replace")

    def clear(self):
        self.data.clear()

    def feed(self, chunk):
        self.data += chunk

    def finish(self):
        self.streamFinished.emit()


class SplitParser(QObject):
    """What a program prints, a line at a time."""
    read = Signal(str, arguments=["data"])

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rest = bytearray()

    def clear(self):
        self.rest.clear()

    def feed(self, chunk):
        *lines, rest = (self.rest + chunk).split(b"\n")
        self.rest = bytearray(rest)
        for line in lines:
            self.read.emit(line.decode(errors="replace"))

    def finish(self):
        pass


class Process(QObject):
    """A program run for the window: set `command`, then `running`."""
    commandChanged = Signal()
    runningChanged = Signal()
    exited = Signal(int, arguments=["exitCode"])

    def __init__(self, parent=None):
        super().__init__(parent)
        self.words, self.wanted, self.collector, self.process = [], False, None, None

    def get_command(self):
        return self.words

    def set_command(self, words):
        self.words = plain(words)
        self.commandChanged.emit()
        self.later()

    command = Property("QVariant", get_command, set_command, notify=commandChanged)

    def get_running(self):
        return self.wanted

    def set_running(self, wanted):
        if bool(wanted) == self.wanted:
            return
        self.wanted = bool(wanted)
        self.runningChanged.emit()
        if wanted:
            self.later()
        elif self.process:
            self.process.terminate()

    running = Property(bool, get_running, set_running, notify=runningChanged)

    def get_stdout(self):
        return self.collector

    def set_stdout(self, collector):
        self.collector = collector

    stdout = Property(QObject, get_stdout, set_stdout)

    def later(self):
        # once the rest of the object is filled in
        QTimer.singleShot(0, self, self.start)

    def start(self):
        if not self.wanted or self.process or not self.words:
            return
        words = resolve(self.words)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        self.process.setInputChannelMode(QProcess.InputChannelMode.ManagedInputChannel)
        if self.collector:
            self.collector.clear()
        # Through lambdas: PySide never calls a method of an object that QML made with
        # createObject when the method itself is connected, so nothing would be heard.
        self.process.readyReadStandardOutput.connect(lambda: self.read())
        self.process.finished.connect(lambda code, *_: self.finished(code))
        self.process.errorOccurred.connect(lambda error: self.failed(error))
        self.process.start(words[0], words[1:])

    def read(self):
        if self.process and self.collector:
            self.collector.feed(bytes(self.process.readAllStandardOutput()))

    def failed(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.finished(127)

    def finished(self, code):
        if not self.process:
            return
        self.read()
        self.process.deleteLater()
        self.process = None
        if self.wanted:
            self.wanted = False
            self.runningChanged.emit()
        if self.collector:
            self.collector.finish()
        self.exited.emit(code)
