pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// Keys and macros that act only while a game has focus: for every game, or on
// top of those for one.
Item {
    id: root
    required property var library
    property bool active: false
    property string who: "all"
    signal chose(string id)

    readonly property var set: library.remap?.id === who ? library.remap : null
    readonly property var state: library.remapState
    readonly property var choices: [{ id: "all", name: Translation.tr("Every game") }].concat(library.games)
    readonly property bool editing: who === "all" || set?.use === "own"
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
        implicitHeight: 44
        radius: Appearance.rounding.small
        color: Appearance.colors.colLayer1
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 6
            spacing: 12
            StyledText {
                Layout.preferredWidth: 150
                elide: Text.ElideRight
                text: line.title
                color: Appearance.colors.colOnLayer1
            }
            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: line.detail
                color: Appearance.colors.colOnLayer1
            }
            RoundButton { glyph: "delete"; glyphSize: 18; onClicked: line.removed() }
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
        anchors.margins: 16
        clip: true
        contentHeight: column.implicitHeight

        ColumnLayout {
            id: column
            width: Math.min(parent.width, 720)
            spacing: 6

            StyledText {
                text: Translation.tr("Key remaps")
                font { family: Appearance.font.family.title; pixelSize: Appearance.font.pixelSize.title }
            }
            GameToggle {
                Layout.topMargin: 6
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

            Heading { text: Translation.tr("For") }
            StyledComboBox {
                Layout.fillWidth: false
                implicitWidth: 320
                model: root.choices.map(c => c.name)
                currentIndex: Math.max(0, root.choices.findIndex(c => c.id === root.who))
                onActivated: index => root.chose(root.choices[index].id)
            }
            ConfigSelectionArray {
                visible: root.who !== "all"
                currentValue: root.set?.use ?? "all"
                onSelected: value => root.change(["game", root.who, value])
                options: [
                    { displayName: Translation.tr("Same as every game"), value: "all" },
                    { displayName: Translation.tr("With its own as well"), value: "own" },
                    { displayName: Translation.tr("No remapping"), value: "off" }
                ]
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
