pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// Keys and macros that act only while a game has focus. There is one profile for
// every game, and a game can have its own.
Item {
    id: root
    required property var library
    property bool active: false
    property string who: "all"
    signal chose(string id)

    readonly property var set: library.remap?.id === who ? library.remap : null
    readonly property var state: library.remapState
    readonly property bool editing: who === "all" || set?.use === "own" || set?.use === "only"
    // kept while another profile is being read, so that the list does not blink
    property var profiles: ({})
    onSetChanged: if (set) profiles = set.profiles ?? {}
    readonly property var profiled: library.games.filter(g => g.id === who || g.id in profiles)
    readonly property var others: library.games.filter(g => g.id !== who && !(g.id in profiles))
    readonly property var modes: ({
        all: [Translation.tr("same as every game"), Translation.tr("This game gets the keys of every game, nothing else.")],
        own: [Translation.tr("its own keys added"), Translation.tr("The keys of every game, and the ones below on top. Where both name one key, the one below counts.")],
        only: [Translation.tr("only its own keys"), Translation.tr("Only the keys below. The keys of every game are left out.")],
        off: [Translation.tr("off"), Translation.tr("Nothing is remapped while this game is in front.")]
    })
    property string repeat: "once"

    function load() {
        if (!active) return;
        library.loadKeys();
        library.loadRemap(who);
        library.loadRemapState();
    }
    function change(args) { library.change(["remap"].concat(args), () => root.load()); }
    onActiveChanged: load()
    onWhoChanged: load()

    component Heading: StyledText {
        Layout.topMargin: 16
        font.pixelSize: Appearance.font.pixelSize.larger
    }
    component Note: StyledText {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.pixelSize: Appearance.font.pixelSize.smaller
        color: Appearance.colors.colSubtext
    }
    component Line: Rectangle {
        id: line
        property string title
        property string detail
        signal removed
        Layout.fillWidth: true
        implicitHeight: Appearance.box(44)
        radius: Appearance.rounding.small
        color: Appearance.colors.colLayer1
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 6
            spacing: 12
            StyledText {
                Layout.preferredWidth: Appearance.box(150)
                elide: Text.ElideRight
                text: line.title
                font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.small)
                color: Appearance.colors.colOnLayer1
            }
            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: line.detail
                font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.small)
                color: Appearance.colors.colOnLayer1
            }
            RoundButton { glyph: "delete"; glyphSize: 18; boxed: true; onClicked: line.removed() }
        }
    }
    component Profile: RippleButton {
        id: chip
        property string name
        property string tag
        implicitHeight: Appearance.box(38)
        horizontalPadding: 16
        buttonRadius: toggled ? height / 2 : Appearance.rounding.verysmall
        colBackground: Appearance.colors.colSecondaryContainer
        colBackgroundHover: Appearance.colors.colSecondaryContainerHover
        contentItem: Row {
            spacing: 8
            StyledText {
                anchors.verticalCenter: parent.verticalCenter
                text: chip.name
                font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.small)
                color: chip.toggled ? Appearance.colors.colOnPrimary : Appearance.colors.colOnSecondaryContainer
            }
            StyledText {
                anchors.verticalCenter: parent.verticalCenter
                visible: text !== ""
                text: chip.tag
                font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.smaller)
                opacity: 0.7
                color: chip.toggled ? Appearance.colors.colOnPrimary : Appearance.colors.colOnSecondaryContainer
            }
        }
    }
    // a word to add to a list of windows
    component Adder: RowLayout {
        id: adder
        property string list
        property string placeholder
        Layout.fillWidth: true
        spacing: 8
        function add() {
            if (!word.text.trim()) return;
            root.change([adder.list, "add", word.text.trim()]);
            word.text = "";
        }
        MaterialTextField {
            id: word
            Layout.fillWidth: true
            placeholderText: adder.placeholder
            onAccepted: adder.add()
        }
        RippleButtonWithIcon { implicitHeight: 40; materialIcon: "add"; mainText: Translation.tr("Add"); onClicked: adder.add() }
    }
    component Words: Flow {
        id: words
        property var items: []
        property string list
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: words.items
            delegate: RippleButtonWithIcon {
                required property string modelData
                implicitHeight: 30
                materialIcon: "close"
                mainText: modelData
                onClicked: root.change([words.list, "remove", modelData])
            }
        }
    }

    StyledFlickable {
        anchors.fill: parent
        clip: true
        contentHeight: column.implicitHeight

        ColumnLayout {
            id: column
            width: Math.min(parent.width, Appearance.box(720))
            spacing: 6

            GameToggle {
                glyph: "keyboard"
                label: Translation.tr("Remap keys while a game is in front")
                on: root.state?.on ?? false
                enabled: !!root.state && (root.state.on || !root.state.access)
                onClicked: root.change([on ? "off" : "on"])
            }
            Note { text: Translation.tr("Outside games the keyboard is left alone. Both Shift keys with Esc switch remapping off.") }
            Note {
                visible: !!root.state?.access
                color: Appearance.colors.colError
                text: Translation.tr("This computer does not allow it yet: %1. See the README, under Remapping.").arg(root.state?.access ?? "")
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4
                spacing: 8
                MaterialSymbol { Layout.alignment: Qt.AlignTop; text: "warning"; iconSize: 18; color: Appearance.colors.colError }
                Note { text: root.state?.warning ?? "" }
            }

            // ---------------- whose keys
            Heading { text: Translation.tr("Profiles") }
            Flow {
                Layout.fillWidth: true
                spacing: 4
                Profile {
                    name: Translation.tr("Every game")
                    toggled: root.who === "all"
                    onClicked: root.chose("all")
                }
                Repeater {
                    model: root.profiled
                    delegate: Profile {
                        required property var modelData
                        name: modelData.name
                        tag: root.modes[root.profiles[modelData.id] ?? "all"][0]
                        toggled: root.who === modelData.id
                        onClicked: root.chose(modelData.id)
                    }
                }
            }
            StyledComboBox {
                visible: root.others.length > 0
                Layout.fillWidth: false
                implicitWidth: 320
                model: root.others.map(g => g.name)
                currentIndex: -1
                displayText: Translation.tr("Give a game its own profile")
                onActivated: index => {
                    const id = root.others[index].id;
                    currentIndex = -1;
                    root.chose(id);
                    root.change(["game", id, "own"]);
                }
            }
            Note {
                visible: root.who === "all"
                text: Translation.tr("These are used in every game whose profile does not say otherwise.")
            }
            ConfigSelectionArray {
                visible: root.who !== "all"
                Layout.topMargin: 6
                currentValue: root.set?.use ?? "all"
                onSelected: value => root.change(["game", root.who, value])
                options: [
                    { displayName: Translation.tr("Every game's keys"), value: "all" },
                    { displayName: Translation.tr("Those and its own"), value: "own" },
                    { displayName: Translation.tr("Only its own"), value: "only" },
                    { displayName: Translation.tr("No remapping"), value: "off" }
                ]
            }
            Note {
                visible: root.who !== "all" && !!root.set
                text: root.modes[root.set?.use ?? "all"][1]
            }
            Note {
                visible: !!root.set?.anticheat
                color: Appearance.colors.colError
                text: Translation.tr("This game has anti cheat. Only one key for one key is used here; macros stay off.")
            }
            GameToggle {
                visible: root.who !== "all" && (!root.set?.anticheat || root.set?.marked === true)
                glyph: "shield"
                label: Translation.tr("This game has anti cheat")
                on: root.set?.marked ?? false
                onClicked: root.change(["anticheat", root.who, on ? "no" : "yes"])
            }

            // ---------------- one key for another
            Heading { visible: root.editing; text: Translation.tr("One key types another") }
            Repeater {
                model: root.editing ? Object.entries(root.set?.keys ?? {}) : []
                delegate: Line {
                    required property var modelData
                    title: modelData[0]
                    detail: Translation.tr("types %1").arg(modelData[1])
                    onRemoved: root.change(["set", root.who, modelData[0], "none"])
                }
            }
            RowLayout {
                visible: root.editing
                Layout.fillWidth: true
                spacing: 10
                KeyCapture { id: from; names: root.library.keyNames; placeholder: Translation.tr("When I press") }
                KeyCapture { id: to; names: root.library.keyNames; placeholder: Translation.tr("type this") }
                RippleButtonWithIcon {
                    implicitHeight: 40
                    materialIcon: "add"
                    mainText: Translation.tr("Add")
                    enabled: from.value !== "" && to.value !== ""
                    onClicked: {
                        root.change(["set", root.who, from.value, to.value]);
                        from.value = to.value = "";
                    }
                }
            }

            // ---------------- macros
            Heading { visible: root.editing; text: Translation.tr("Macros") }
            Repeater {
                model: root.editing ? (root.set?.macros ?? []) : []
                delegate: Line {
                    required property var modelData
                    title: modelData.trigger
                    detail: modelData.steps + (modelData.repeat === "hold" ? Translation.tr("  (again while held)")
                        : modelData.repeat === "toggle" ? Translation.tr("  (until pressed again)") : "")
                    onRemoved: root.change(["macro", root.who, modelData.trigger, "none"])
                }
            }
            KeyCapture {
                id: trigger
                visible: root.editing
                mouse: true
                names: root.library.keyNames
                placeholder: Translation.tr("Started by")
            }
            MaterialTextField {
                id: steps
                visible: root.editing
                Layout.fillWidth: true
                placeholderText: "E, wait 100, SHIFT+W 500"
            }
            Note {
                visible: root.editing
                text: Translation.tr("Keys with commas between. A number after a key holds it that many milliseconds. \"wait 100\" pauses. SHIFT+W presses both.")
            }
            RowLayout {
                visible: root.editing
                Layout.fillWidth: true
                spacing: 10
                ConfigSelectionArray {
                    currentValue: root.repeat
                    onSelected: value => root.repeat = value
                    options: [
                        { displayName: Translation.tr("Once"), value: "once" },
                        { displayName: Translation.tr("While held"), value: "hold" },
                        { displayName: Translation.tr("On and off"), value: "toggle" }
                    ]
                }
                RippleButtonWithIcon {
                    implicitHeight: 40
                    materialIcon: "add"
                    mainText: Translation.tr("Add macro")
                    enabled: trigger.value !== "" && steps.text.trim() !== ""
                    onClicked: {
                        root.change(["macro", root.who, trigger.value, steps.text.trim(), "--repeat", root.repeat]);
                        trigger.value = "";
                        steps.text = "";
                    }
                }
            }

            // ---------------- which windows count
            Heading { visible: root.who === "all"; text: Translation.tr("Also treat as a game") }
            Note { visible: root.who === "all"; text: Translation.tr("Games from gamepit and Steam are known already. Add others by a word from their window.") }
            Words { visible: root.who === "all"; list: "include"; items: root.set?.include ?? [] }
            Adder { visible: root.who === "all"; list: "include"; placeholder: "factorio" }
            Heading { visible: root.who === "all"; text: Translation.tr("Never remap in") }
            Words { visible: root.who === "all"; list: "exclude"; items: root.set?.exclude ?? [] }
            Adder { visible: root.who === "all"; list: "exclude"; placeholder: "launcher" }
        }
    }
}
