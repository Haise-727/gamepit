pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Effects
import Gamepit
import "kit"

// The window of gamepit, the game library. Filters on the left, the chosen
// game's banner across the top and the covers under it.
ApplicationWindow {
    id: root
    title: "gamepit"
    visible: true
    minimumWidth: 940
    minimumHeight: 600
    width: 1200
    height: 800
    color: Appearance.m3colors.m3background

    property string page: "library" // library, add, space or settings
    property string section: "look" // of the settings: look, remaps or doctor
    property bool options: false
    property bool trophies: false // the achievements drawer
    property bool couch: false
    property string filter: "all"
    property string search: ""
    property bool searching: false // the search box is out
    property string selected: ""
    property string remapWho: "all"
    property string confirmStop: "" // the running game one more press would stop, in couch mode
    readonly property string order: Config.options.games.order

    readonly property var filters: [
        { key: "all", icon: "apps", name: Translation.tr("All games") },
        { key: "favourite", icon: "favorite", name: Translation.tr("Favourites") },
        { key: "played", icon: "history", name: Translation.tr("Played") },
        { key: "exe", icon: "deployed_code", name: "EXE" },
        { key: "steam", image: "steam-symbolic", name: "Steam" },
        { key: "hidden", icon: "visibility_off", name: Translation.tr("Hidden") }
    ].filter(f => f.key !== "hidden" || shelf.showHidden && (root.filter === "hidden" || shelf.games.some(g => g.hidden)))
    function matches(game, key) {
        if (key === "hidden") return game.hidden;
        if (game.hidden) return false;
        return key === "favourite" ? game.favourite : key === "played" ? game.last > 0
            : key === "exe" ? !game.steam : key === "steam" ? !!game.steam : true;
    }
    readonly property var shown: {
        const list = shelf.games.filter(g => matches(g, filter) && g.name.toLowerCase().includes(search.toLowerCase()));
        if (order === "name") list.sort((a, b) => a.name.localeCompare(b.name));
        else if (order === "time") list.sort((a, b) => b.seconds - a.seconds);
        return list; // gamepit sends them most recently played first
    }
    readonly property var current: shown.find(g => g.id === selected) ?? shown[0] ?? null
    readonly property var starting: shelf.games.find(g => shelf.preparing(g)) ?? null
    // as words, so that a card is only made when another game starts, not at
    // every look at the library (which would let go of a held button)
    readonly property string playingList: shelf.playing.map(g => g.id).join("\n")
    readonly property var playingIds: playingList ? playingList.split("\n") : []
    onCurrentChanged: {
        if (!current) options = false;
        if (!current?.achievements) trophies = false;
        confirmStop = "";
    }

    // Nothing on the screen blinks until something is looked for: the keyboard
    // rests on an item of its own, and typing brings the search box out.
    function rest() { keyboard.forceActiveFocus(); }
    function lookFor(text) {
        open("library");
        searching = true;
        searchField.forceActiveFocus();
        if (text) searchField.insert(searchField.cursorPosition, text);
    }
    function endSearch() {
        searching = false;
        searchField.text = "";
        rest();
    }
    // Enter plays and the arrows choose, from the search box or without it.
    function browse(event, typing) {
        const by = { [Qt.Key_Up]: -grid.columns, [Qt.Key_Down]: grid.columns,
                     [Qt.Key_Left]: -1, [Qt.Key_Right]: 1 }[event.key];
        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) activate(current);
        // left and right move the caret once something is typed
        else if (by !== undefined && !(typing && Math.abs(by) === 1)) step(by);
        else return false;
        event.accepted = true;
        return true;
    }
    Item {
        id: keyboard
        focus: true
        Keys.onPressed: event => {
            if (root.page !== "library" || root.layer !== shell || root.browse(event, false)) return;
            const held = event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier);
            if (held || !/^[^\x00-\x20\x7f]$/.test(event.text)) return;
            root.lookFor(event.text);
            event.accepted = true;
        }
    }

    onCouchChanged: {
        visibility = couch ? Window.FullScreen : Window.Windowed;
        confirmStop = "";
        if (couch) { options = trophies = false; couchView.forceActiveFocus(); }
        else rest();
    }

    function open(which) {
        options = trophies = false;
        if (["look", "remaps", "doctor"].includes(which)) {
            section = which;
            which = "settings";
        }
        page = which;
        rest();
    }
    // The drawers share one side, so opening one puts the other away.
    function showOptions() {
        trophies = false;
        options = !options;
    }
    function showTrophies() {
        if (page !== "library" || couch || !current?.achievements) return;
        options = false;
        trophies = !trophies;
    }
    function showRemaps(who) {
        remapWho = who;
        open("remaps");
    }
    function choose(key) {
        filter = key;
        open("library");
    }
    function reveal(id) { // this game, whatever was being looked for
        endSearch();
        choose("all");
        selected = id;
    }
    function cycle(by) {
        const at = filters.findIndex(f => f.key === filter);
        choose(filters[(at + by + filters.length) % filters.length].key);
    }
    function step(by) {
        const at = shown.findIndex(g => g.id === current?.id) + by;
        if (at < 0 || at >= shown.length) return;
        selected = shown[at].id;
        grid.reveal(selected);
    }
    // Play the chosen game; cancel it if it is still starting; if it is running,
    // go to its Stop button, so that stopping takes a second press.
    function activate(game) {
        if (!game) return;
        if (shelf.preparing(game)) shelf.run(["stop", game.id]);
        else if (game.running) { pad.shown = true; pad.go(hero.playButton); }
        else shelf.play(game);
    }
    // The same from the sofa, where the second press is on the same button.
    function couchActivate() {
        const game = current;
        if (!game) return;
        if (shelf.preparing(game)) shelf.run(["stop", game.id]);
        else if (!game.running) shelf.play(game);
        else if (confirmStop === game.id) { shelf.run(["stop", game.id]); confirmStop = ""; }
        else { confirmStop = game.id; forgetStop.restart(); }
    }
    Timer { id: forgetStop; interval: 4000; onTriggered: root.confirmStop = "" }

    // What the controller moves about in: whatever is on top.
    readonly property Item layer: shareBox.shown ? shareBox : matchBox.shown ? matchBox
        : options ? optionsDrawer : trophies ? trophyDrawer : shell
    onLayerChanged: arrive.restart()
    onSectionChanged: arrive.restart()
    Timer { // after a drawer has slid in, or away
        id: arrive
        interval: 280
        onTriggered: if (pad.shown && !root.couch) pad.settle(root.page === "library" ? grid : null)
    }

    // One word from the controller.
    function act(word) {
        if (word === "accept-up") { pad.release(); return; }
        // A game that is starting can be called off even after another window,
        // Steam's own, has taken the focus.
        if (!root.active) {
            if (word === "back" && root.starting) shelf.run(["stop", root.starting.id]);
            return;
        }
        if (word === "back") back();
        else if (word === "menu") { if (couch || current) { open("library"); couch = !couch; } }
        else if (couch) {
            if (word === "previous") cycle(-1);
            else if (word === "next") cycle(1);
            else if (word === "left") step(-1);
            else if (word === "right") step(1);
            else if (word === "accept") couchActivate();
            else if (word === "favourite") favourite();
        }
        else if (word === "previous" || word === "next") {
            // the shoulder buttons: the tabs of the settings, else the filters
            const by = word === "next" ? 1 : -1;
            if (layer !== shell) return;
            if (page === "settings") settings.cycle(by);
            else cycle(by);
        }
        else if (word === "up" || word === "down" || word === "left" || word === "right")
            pad.move(word, page === "library" ? grid : null);
        else if (word === "accept") pad.press();
        else if (word === "favourite") { if (page === "library") favourite(); }
        else if (word === "options" && page === "library" && current) showOptions();
    }
    function favourite() {
        if (current) shelf.change(["set", current.id, "favourite", String(!current.favourite)]);
    }
    function back() {
        if (shareBox.shown) shareBox.close();
        else if (matchBox.shown) matchBox.close();
        else if (couch) couch = false;
        else if (options) options = false;
        else if (trophies) trophies = false;
        else if (searching && page === "library") endSearch();
        else if (shelf.preparing(current) && page === "library" && pad.shown) shelf.run(["stop", current.id]);
        else if (page !== "library") page = "library";
        else if (pad.shown && pad.target !== grid) pad.go(grid);
        if (!couch) rest();
    }

    Component.onCompleted: shelf.checkUp()

    GameData {
        id: shelf
        focused: root.active
        onShowHiddenChanged: if (!showHidden && root.filter === "hidden") root.filter = "all"
    }

    Process { // a controller, while this window has the focus or a game is starting
        running: root.active || root.starting !== null
        command: ["gamepit", "pad"]
        stdout: SplitParser { onRead: word => root.act(word) }
    }
    Connections { // asked to come forward: gamepit app was run again
        target: Shell
        function onRaised() { root.show(); root.raise(); root.requestActivate(); }
        function onPageRequested(which) { root.couch = false; root.open(which); }
    }

    Shortcut { sequences: ["Ctrl+W", "Ctrl+Q"]; onActivated: root.close() }
    Shortcut { sequence: "Ctrl+F"; onActivated: { root.couch = false; root.lookFor(""); } }
    Shortcut { sequence: "Ctrl+N"; onActivated: root.open("add") }
    Shortcut { sequence: "Ctrl+O"; onActivated: if (root.page === "library" && root.current) root.showOptions() }
    Shortcut { sequence: "Ctrl+T"; onActivated: root.showTrophies() }
    Shortcut { sequence: "Ctrl+,"; onActivated: { root.couch = false; root.open("settings"); } }
    Shortcut { sequence: "F11"; onActivated: root.act("menu") }
    Shortcut { sequence: "Escape"; onActivated: root.back() }

    component NavButton: RippleButton {
        id: nav
        property string glyph
        property string image // one of gamepit's own icons, where the font has none
        property string label
        property string count
        property bool alarm: false
        Layout.fillWidth: true
        implicitHeight: 40
        buttonRadius: Appearance.rounding.small
        colBackgroundToggled: Appearance.colors.colSecondaryContainer
        colBackgroundToggledHover: Appearance.colors.colSecondaryContainerHover
        contentItem: RowLayout {
            spacing: 12
            MaterialSymbol {
                Layout.leftMargin: 6
                visible: nav.image === ""
                text: nav.glyph
                iconSize: 20
                fill: nav.toggled ? 1 : 0
                color: nav.toggled ? Appearance.colors.colOnSecondaryContainer : Appearance.colors.colOnLayer1
            }
            CustomIcon {
                Layout.leftMargin: 7
                Layout.rightMargin: 1
                Layout.preferredWidth: 18
                Layout.preferredHeight: 18
                visible: nav.image !== ""
                source: nav.image
                colorize: true
                color: nav.toggled ? Appearance.colors.colOnSecondaryContainer : Appearance.colors.colOnLayer1
            }
            StyledText {
                Layout.fillWidth: true
                text: nav.label
                elide: Text.ElideRight
                color: nav.toggled ? Appearance.colors.colOnSecondaryContainer : Appearance.colors.colOnLayer1
            }
            StyledText {
                Layout.rightMargin: 6
                text: nav.count
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: nav.alarm ? Appearance.colors.colError : Appearance.colors.colSubtext
            }
        }
    }
    // A page fades and rises into place.
    component Page: Item {
        id: sheet
        property bool shown
        anchors.fill: parent
        opacity: shown ? 1 : 0
        visible: opacity > 0
        enabled: shown
        Behavior on opacity { NumberAnimation { duration: 180 } }
        transform: Translate { y: (1 - sheet.opacity) * 14 }
    }
    // Each drawer animates how far out it is, not its position: the position also
    // changes while the window finds its size, which slid them past on opening.
    component Drawer: Item {
        id: drawer
        property bool wanted
        property real out: wanted ? 1 : 0
        default property alias content: drawer.data
        width: 340
        height: parent.height
        x: parent.width + 8 - out * (width + 8)
        visible: out > 0
        enabled: wanted
        Behavior on out { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    }

    // Moving the mouse puts the controller's ring away. A panel sliding in under
    // a resting mouse reports a change too, so it is the place that is compared.
    HoverHandler {
        id: mouseWatch
        property point last: Qt.point(-1, -1)
        target: null
        onPointChanged: {
            const at = point.scenePosition;
            if (last.x >= 0 && Math.abs(at.x - last.x) + Math.abs(at.y - last.y) > 3) pad.shown = false;
            last = at;
        }
    }

    RowLayout {
        id: shell
        anchors.fill: parent
        anchors.margins: 8
        spacing: 8
        visible: !root.couch

        // ---------------- filters and pages
        Rectangle {
            readonly property bool padArea: true
            Layout.fillHeight: true
            Layout.preferredWidth: 200
            radius: Appearance.rounding.normal
            color: Appearance.m3colors.m3surfaceContainerLow
            StyledFlickable {
                anchors.fill: parent
                anchors.margins: 10
                clip: true
                contentHeight: Math.max(height, side.implicitHeight)
                ColumnLayout {
                    id: side
                    width: parent.width
                    height: parent.height
                    spacing: 4
                    RowLayout {
                        Layout.margins: 8
                        spacing: 10
                        GameMark {}
                        StyledText {
                            Layout.fillWidth: true
                            text: "gamepit"
                            font { family: Appearance.font.family.title; pixelSize: Appearance.font.pixelSize.title }
                        }
                    }
                    Repeater {
                        model: root.filters
                        delegate: NavButton {
                            required property var modelData
                            glyph: modelData.icon ?? ""
                            image: modelData.image ?? ""
                            label: modelData.name
                            count: shelf.games.filter(g => root.matches(g, modelData.key)).length
                            toggled: root.page === "library" && root.filter === modelData.key
                            onClicked: root.choose(modelData.key)
                        }
                    }
                    Item { Layout.fillHeight: true; Layout.minimumHeight: 8 }
                    StyledText {
                        Layout.leftMargin: 6
                        visible: shelf.playing.length > 0
                        text: Translation.tr("Now playing")
                        font.pixelSize: Appearance.font.pixelSize.smaller
                        color: Appearance.colors.colPrimary
                    }
                    Repeater {
                        model: root.playingIds
                        delegate: GameNow {
                            required property string modelData
                            library: shelf
                            game: shelf.byId[modelData] ?? null
                            onPicked: root.reveal(modelData)
                        }
                    }
                    Item { visible: shelf.playing.length > 0; implicitHeight: 6 }
                    NavButton {
                        glyph: "add"
                        label: Translation.tr("Add games")
                        count: shelf.installs.length || ""
                        toggled: root.page === "add"
                        onClicked: root.open("add")
                    }
                    NavButton {
                        glyph: "hard_drive"
                        label: Translation.tr("Space")
                        toggled: root.page === "space"
                        onClicked: root.open("space")
                    }
                    NavButton {
                        glyph: "tv"
                        label: Translation.tr("Couch mode")
                        enabled: shelf.games.length > 0
                        onClicked: { root.open("library"); root.couch = true; }
                    }
                    NavButton {
                        visible: shelf.hasSteam
                        image: "steam-symbolic"
                        label: Translation.tr("Open Steam")
                        onClicked: shelf.run(["steam"])
                    }
                    NavButton {
                        glyph: "settings"
                        label: Translation.tr("Settings")
                        count: shelf.troubles || ""
                        alarm: true
                        toggled: root.page === "settings"
                        onClicked: root.open(shelf.troubles > 0 ? "doctor" : "settings")
                    }
                }
            }
        }

        // ---------------- the page
        Item {
            id: content
            readonly property bool padArea: true
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            Page {
                shown: root.page === "library"

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    Item {
                        id: banner
                        visible: shelf.games.length > 0
                        Layout.fillWidth: true
                        // [least, share of the page, most] for each banner size
                        readonly property var span: ({ compact: [210, 0.3, 250], large: [340, 0.62, 640] })
                            [Config.options.games.banner] ?? [280, 0.45, 440]
                        Layout.preferredHeight: Math.max(span[0], Math.min(content.height * span[1], span[2]))

                        Item {
                            anchors.fill: parent
                            layer.enabled: true
                            layer.effect: RoundMask { maskSource: bannerShape }
                            GameBackdrop {
                                anchors.fill: parent
                                game: root.current
                                shade: Appearance.m3colors.m3background
                            }
                            MaskShape { id: bannerShape; radius: Appearance.rounding.normal }
                        }
                        GameHero {
                            id: hero
                            anchors.fill: parent
                            library: shelf
                            game: root.current
                            compact: Config.options.games.banner === "compact"
                            onOptionsRequested: root.showOptions()
                            onAchievementsRequested: root.showTrophies()
                        }
                    }
                    GameGrid {
                        id: grid
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        visible: shelf.games.length > 0
                        library: shelf
                        shown: root.shown
                        selected: root.current?.id ?? ""
                        onPicked: id => { root.selected = id; root.rest(); }
                        onStepped: by => root.step(by)
                        onActivated: game => root.activate(game)

                        StyledText {
                            anchors.centerIn: parent
                            visible: shelf.games.length > 0 && root.shown.length === 0
                            color: Appearance.colors.colSubtext
                            text: Translation.tr("Nothing here")
                        }
                    }
                }
                // search and order, over the banner: two quiet buttons
                RowLayout {
                    id: corner
                    readonly property color glass: {
                        const c = Appearance.m3colors.m3surfaceContainer;
                        return Qt.rgba(c.r, c.g, c.b, 0.6);
                    }
                    anchors { right: parent.right; top: parent.top; margins: 12 }
                    visible: shelf.games.length > 0
                    spacing: 6
                    ToolbarTextField {
                        id: searchField
                        visible: root.searching
                        implicitWidth: 220
                        placeholderText: Translation.tr("Search")
                        onTextChanged: root.search = text
                        onActiveFocusChanged: if (!activeFocus && text === "") root.searching = false
                        Keys.onPressed: event => root.browse(event, text !== "")
                    }
                    RoundButton {
                        visible: !root.searching
                        implicitWidth: 40
                        implicitHeight: 40
                        glyph: "search"
                        colBackground: corner.glass
                        colBackgroundHover: Appearance.m3colors.m3surfaceContainerHigh
                        onClicked: root.lookFor("")
                        StyledToolTip { text: Translation.tr("Search: just type, or Ctrl+F") }
                    }
                    StyledComboBox {
                        Layout.fillWidth: false
                        glyph: "sort"
                        colBackground: corner.glass
                        colBackgroundHover: Appearance.m3colors.m3surfaceContainerHigh
                        textRole: "name"
                        model: [{ name: Translation.tr("Recent first"), key: "recent" },
                                { name: Translation.tr("By name"), key: "name" },
                                { name: Translation.tr("Most played"), key: "time" }]
                        currentIndex: Math.max(0, ["recent", "name", "time"].indexOf(root.order))
                        onActivated: index => Config.options.games.order = model[index].key
                    }
                }
                ColumnLayout { // nothing in the library yet
                    anchors.centerIn: parent
                    visible: shelf.games.length === 0 && (shelf.loaded || !shelf.installed)
                    spacing: 10
                    MaterialSymbol {
                        Layout.alignment: Qt.AlignHCenter
                        text: "sports_esports"
                        iconSize: 56
                        color: Appearance.colors.colSubtext
                    }
                    StyledText {
                        Layout.alignment: Qt.AlignHCenter
                        color: Appearance.colors.colSubtext
                        text: shelf.installed ? Translation.tr("No games yet. Nothing is added until you add it.")
                                              : Translation.tr("The gamepit command is not installed, or does not run")
                    }
                    RippleButtonWithIcon {
                        Layout.alignment: Qt.AlignHCenter
                        visible: shelf.installed
                        implicitHeight: 40
                        materialIcon: "add"
                        mainText: Translation.tr("Add games")
                        onClicked: root.open("add")
                    }
                    RippleButtonWithIcon {
                        Layout.alignment: Qt.AlignHCenter
                        visible: shelf.troubles > 0
                        implicitHeight: 40
                        materialIcon: "health_and_safety"
                        mainText: Translation.tr("Something is missing: see the Doctor")
                        onClicked: root.open("doctor")
                    }
                }
            }

            Page {
                shown: root.page === "add"
                GameAdd { anchors.fill: parent; library: shelf; active: root.page === "add" }
            }
            Page {
                shown: root.page === "space"
                GameSpace { anchors.fill: parent; library: shelf; active: root.page === "space" }
            }
            Page {
                shown: root.page === "settings"
                GameSettings {
                    id: settings
                    anchors.fill: parent
                    library: shelf
                    active: root.page === "settings"
                    section: root.section
                    who: root.remapWho
                    onPicked: which => root.section = which
                    onChose: id => root.remapWho = id
                }
            }

            // ---------------- the drawers: options and achievements
            Rectangle {
                anchors.fill: parent
                radius: Appearance.rounding.normal
                color: Qt.rgba(0, 0, 0, 0.4)
                opacity: root.options || root.trophies ? 1 : 0
                visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: 200 } }
                MouseArea { anchors.fill: parent; onClicked: root.back() }
            }
            Drawer {
                id: optionsDrawer
                wanted: root.options
                GameOptions {
                    anchors.fill: parent
                    library: shelf
                    game: root.current
                    onClosed: { root.options = false; root.rest(); }
                    onShareRequested: shareBox.open(root.current)
                    onMatchRequested: matchBox.open(root.current)
                    onRemapRequested: root.showRemaps(root.current.id)
                }
            }
            Drawer {
                id: trophyDrawer
                wanted: root.trophies
                GameAchievements {
                    anchors.fill: parent
                    library: shelf
                    game: root.current
                    shown: root.trophies
                    onClosed: { root.trophies = false; root.rest(); }
                }
            }
        }
    }

    GameCouch {
        id: couchView
        anchors.fill: parent
        opacity: root.couch ? 1 : 0
        visible: opacity > 0
        enabled: root.couch
        Behavior on opacity { NumberAnimation { duration: 220 } }
        library: shelf
        games: root.shown
        game: root.current
        confirming: root.confirmStop !== "" && root.confirmStop === root.current?.id
        filterName: root.filters.find(f => f.key === root.filter)?.name ?? ""
        onPicked: id => root.selected = id
        onActivated: root.couchActivate()
        Keys.onPressed: event => {
            const word = { [Qt.Key_Left]: "left", [Qt.Key_Right]: "right", [Qt.Key_Return]: "accept",
                           [Qt.Key_Enter]: "accept", [Qt.Key_F]: "favourite", [Qt.Key_PageUp]: "previous",
                           [Qt.Key_PageDown]: "next" }[event.key];
            if (!word) return;
            root.act(word);
            event.accepted = true;
        }
    }

    GameShare {
        id: shareBox
        anchors.fill: parent
        library: shelf
    }
    GameMatch {
        id: matchBox
        anchors.fill: parent
        library: shelf
    }
    PadFocus {
        id: pad
        anchors.fill: parent
        visible: !root.couch
        scope: root.layer
    }
}
