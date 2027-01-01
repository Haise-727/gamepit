import QtQuick
import Gamepit
import "kit"

// The library as gamepit sees it. Views read it from here and change it only
// through the `gamepit` command. While `active` it is read again every few
// seconds, which is how running games and finished file windows show up: often
// while something is under way, and seldom while the window is left behind.
Item {
    id: root
    property bool active: true
    property bool focused: true
    property int now: 0 // the time, for how long a session has run
    property var games: []
    property var folders: []
    property var protons: []
    property var installs: []
    property var protonDownload: ({})
    property var found: []
    property var space: null        // filled while the space page is open
    property var protonLatest: null // answer to "is there a newer GE-Proton"
    property var share: null        // saves of the game being asked about
    property var trophies: null     // achievements of the game being looked at
    property bool hasSteam: false
    property bool remapping: false
    property bool agentPrivacy: true
    property bool showHidden: false // the Hidden tab; off, hidden games are not here at all
    property var doctor: null       // the checks, once asked for
    property var remap: null        // the remaps of one game, or of all
    property var remapState: null
    property var keyNames: null     // {names, codes}
    property var matches: null      // store pages under a name
    readonly property int troubles: (doctor ?? []).filter(c => c.state === "fail").length
    property bool installed: true
    property bool loaded: false
    property string seen: ""

    readonly property var playing: games.filter(g => g.running)
    readonly property bool busy: games.some(g => preparing(g) || g.phase === "stopping")
        || installs.some(i => i.state === "running")
        || protonDownload.state === "downloading" || protonDownload.state === "unpacking"
    readonly property var byId: {
        const map = {};
        for (const game of games) map[game.id] = game;
        return map;
    }

    function refresh() { reader.running = true; }
    function findGames() { finder.running = true; }
    function measure() { measurer.running = true; }
    function checkProton() { protonLatest = null; checker.running = true; }
    function checkShare(id) {
        share = null;
        job.createObject(root, {
            command: ["gamepit", "share", id, "status"], quiet: true,
            answer: text => {
                try { root.share = Object.assign({ id: id }, JSON.parse(text)); }
                catch (e) { root.share = { id: id, possible: false, on: false, why: Translation.tr("Could not look at the saves") }; }
            }
        });
    }

    // ask gamepit something and hand the answer over, without changing anything
    function ask(args, answer) {
        job.createObject(root, {
            command: ["gamepit"].concat(args), quiet: true,
            answer: text => {
                try { answer(JSON.parse(text)); }
                catch (e) { answer(null); }
            }
        });
    }
    function checkUp() { ask(["doctor", "--json"], found => { if (found) root.doctor = found; }); }
    function loadRemap(who) {
        ask(["remap", "show"].concat(who === "all" ? [] : [who]).concat(["--json"]),
            found => { if (found) root.remap = Object.assign({ id: who }, found); });
    }
    function loadRemapState() { ask(["remap", "status", "--json"], found => { if (found) root.remapState = found; }); }
    function loadKeys() { if (!keyNames) ask(["remap", "keys", "--json"], found => { if (found) root.keyNames = found; }); }
    function search(text) {
        matches = null;
        ask(["search", "--json", "--", text],
            found => root.matches = { query: text, rows: found ?? [], failed: found === null });
    }

    function loadTrophies(id) {
        job.createObject(root, {
            command: ["gamepit", "achievements", id, "--json"], quiet: true,
            answer: text => {
                try {
                    const found = JSON.parse(text);
                    root.trophies = found.total ? Object.assign({ id: id }, found) : null;
                } catch (e) {
                    console.warn("[GameData] could not read the achievements:", e);
                }
            }
        });
    }

    // Long jobs (a game, a download, a file window) live on by themselves.
    function run(args) {
        Shell.execDetached(["gamepit"].concat(args));
        soon.restart();
    }
    function setShowHidden(enabled) {
        Shell.setShowHidden(enabled);
        root.showHidden = enabled;
        soon.restart();
    }
    function setAgentPrivacy(enabled) {
        Shell.setAgentPrivacy(enabled);
        root.agentPrivacy = enabled;
        soon.restart();
    }
    // Quick changes: wait for them, then read the library again.
    function change(args, after) {
        job.createObject(root, { command: ["gamepit"].concat(args), after: after ?? null });
    }

    // not playing yet: Steam is still working on it, or its Windows folders are
    // being set up. One press calls it off.
    function preparing(game) { return game?.phase === "starting" || game?.phase === "setup"; }
    function play(game) {
        if (game && !game.running && !game.missing) root.run(["run", game.id]);
    }
    function status(game) {
        if (!game) return "";
        return game.missing ? Translation.tr("File not found")
            : game.phase === "setup" ? Translation.tr("Setting up for first launch")
            : game.phase === "starting" && game.asking ? Translation.tr("Steam is asking a question")
            : game.phase === "starting" ? (game.step ? Translation.tr(game.step) : Translation.tr("Starting in Steam"))
            : !game.running ? ""
            : game.phase === "stopping" ? Translation.tr("Stopping")
            : !game.since ? Translation.tr("Running")
            : now - game.since < 60 ? Translation.tr("Just started")
            : Translation.tr("Playing for %1").arg(sessionTime(now - game.since));
    }
    function sessionTime(seconds) {
        const minutes = Math.floor(seconds / 60);
        return minutes < 60 ? Translation.tr("%1 min").arg(minutes)
            : Translation.tr("%1 h %2 min").arg(Math.floor(minutes / 60)).arg(minutes % 60);
    }
    function playTime(seconds) {
        if (seconds <= 0) return Translation.tr("Not played yet");
        if (seconds < 60) return Translation.tr("Under a minute played");
        const minutes = Math.floor(seconds / 60);
        return minutes < 60 ? Translation.tr("%1 min played").arg(minutes)
            : Translation.tr("%1 h played").arg((minutes / 60).toFixed(1));
    }
    function sizeText(bytes) {
        if (!bytes) return "";
        return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(bytes / 1e6))} MB`;
    }
    function date(seconds) {
        return new Date(seconds * 1000).toLocaleDateString(Qt.locale(), "d MMM yyyy");
    }
    // A file path as a picture source, safe for names with # or ? in them.
    function url(path) {
        return path ? "file://" + encodeURIComponent(path).replace(/%2F/g, "/") : "";
    }

    onActiveChanged: if (active) refresh()
    onFocusedChanged: if (focused) { now = Date.now() / 1000; refresh(); }
    Component.onCompleted: { refresh(); fetcher.running = true; }

    Component {
        id: job
        Process {
            id: one
            property var after: null
            property var answer: null
            property bool quiet: false // only asks, changes nothing
            running: true
            stdout: StdioCollector {
                onStreamFinished: if (one.answer) one.answer(text)
            }
            onExited: code => {
                if (after) after(code);
                if (!quiet) root.refresh();
                destroy(1000);
            }
        }
    }
    Process {
        id: reader
        command: ["gamepit", "library", "--all", "--hidden"]
        stdout: StdioCollector {
            onStreamFinished: {
                if (text === root.seen) return; // unchanged: leave the covers alone
                try {
                    const data = JSON.parse(text);
                    root.seen = text;
                    root.showHidden = data.show_hidden === true;
                    root.games = data.games.filter(g => root.showHidden || !g.hidden);
                    root.folders = data.folders;
                    root.protons = data.protons;
                    root.installs = data.installs;
                    root.protonDownload = data.proton;
                    root.hasSteam = data.has_steam;
                    root.remapping = data.remapping;
                    root.agentPrivacy = data.agent_privacy !== false;
                    root.loaded = true;
                } catch (e) {
                    console.warn("[GameData] could not read the library:", e);
                }
            }
        }
        onExited: code => root.installed = code === 0
    }
    Process {
        id: finder
        command: ["gamepit", "found", "--json"]
        stdout: StdioCollector {
            onStreamFinished: {
                try { root.found = JSON.parse(text); }
                catch (e) { console.warn("[GameData] could not read what was found:", e); }
            }
        }
    }
    Process {
        id: measurer
        command: ["gamepit", "space", "--json"]
        stdout: StdioCollector {
            onStreamFinished: {
                try { root.space = JSON.parse(text); }
                catch (e) { console.warn("[GameData] could not read the sizes:", e); }
            }
        }
    }
    Process {
        id: checker
        command: ["gamepit", "proton", "check"]
        stdout: StdioCollector {
            onStreamFinished: {
                try { root.protonLatest = JSON.parse(text); }
                catch (e) { root.protonLatest = { error: true }; }
            }
        }
    }
    Process { // missing art, descriptions and sizes
        id: fetcher
        command: ["gamepit", "refresh"]
        onExited: root.refresh()
    }
    Timer { id: soon; interval: 700; onTriggered: root.refresh() }
    Timer { // each read starts gamepit, so no more of them than are of use
        interval: root.busy ? 2000 : root.focused ? 4000 : 10000
        repeat: true
        running: root.active
        onTriggered: root.refresh()
    }
    Timer {
        interval: 10000
        repeat: true
        running: root.active && root.playing.length > 0
        triggeredOnStart: true
        onTriggered: root.now = Date.now() / 1000
    }
}
