pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Gamepit
import "kit"

// Everything that can be changed about the chosen game. Slides in from the right.
Rectangle {
    id: root
    property var game: null
    required property var library
    signal closed
    signal shareRequested
    signal matchRequested
    signal remapRequested

    readonly property bool windows: !!game && !game.steam
    readonly property string gameId: game?.id ?? ""
    property bool renaming: false
    property bool advanced: false

    function fill() {
        argsField.text = game?.args ?? "";
        envField.text = game?.env ?? "";
        verbsField.text = game?.verbs ?? "";
        renaming = false;
    }
    function set(key, value) { root.library.change(["set", root.gameId, key, String(value)]); }
    onGameIdChanged: fill()

    radius: Appearance.rounding.normal
    color: Appearance.m3colors.m3surfaceContainer

    component Heading: StyledText {
        Layout.topMargin: 12
        Layout.leftMargin: 4
        font.pixelSize: Appearance.font.pixelSize.small
        color: Appearance.colors.colPrimary
    }
    component Note: StyledText {
        Layout.fillWidth: true
        Layout.leftMargin: 4
        wrapMode: Text.Wrap
        font.pixelSize: Appearance.font.pixelSize.smaller
        color: Appearance.colors.colSubtext
    }
    component Action: RippleButtonWithIcon {
        Layout.fillWidth: true
        implicitHeight: 36
        materialIconFill: false
    }
    component Toggle: GameToggle {}
    component Field: MaterialTextField {
        Layout.fillWidth: true
        Layout.topMargin: 2
        implicitHeight: 44
    }

    MouseArea { anchors.fill: parent } // clicks stay here

    StyledFlickable {
        id: scroller
        anchors.fill: parent
        anchors.margins: 14
        clip: true
        contentHeight: column.implicitHeight

        ColumnLayout {
            id: column
            width: parent.width
            spacing: 4

            RowLayout {
                Layout.fillWidth: true
                StyledText {
                    Layout.fillWidth: true
                    Layout.leftMargin: 4
                    text: root.game?.name ?? ""
                    elide: Text.ElideRight
                    visible: !root.renaming
                    font.pixelSize: Appearance.font.pixelSize.larger
                    color: Appearance.colors.colOnLayer0
                }
                Field {
                    id: nameField
                    visible: root.renaming
                    onAccepted: {
                        if (text.trim()) root.library.change(["rename", root.gameId, text.trim()]);
                        root.renaming = false;
                    }
                }
                RippleButton {
                    visible: root.renaming
                    implicitWidth: 34
                    implicitHeight: 34
                    buttonRadius: Appearance.rounding.full
                    onClicked: {
                        if (nameField.text.trim()) root.library.change(["rename", root.gameId, nameField.text.trim()]);
                        root.renaming = false;
                    }
                    contentItem: MaterialSymbol {
                        horizontalAlignment: Text.AlignHCenter
                        text: "check_circle" // the window's own icon font has no plain tick
                        iconSize: 18
                        color: Appearance.colors.colPrimary
                    }
                    StyledToolTip { text: Translation.tr("Save") }
                }
                RippleButton {
                    implicitWidth: 34
                    implicitHeight: 34
                    buttonRadius: Appearance.rounding.full
                    onClicked: {
                        nameField.text = root.game?.name ?? "";
                        root.renaming = !root.renaming;
                        if (root.renaming) nameField.forceActiveFocus();
                    }
                    contentItem: MaterialSymbol {
                        horizontalAlignment: Text.AlignHCenter
                        text: root.renaming ? "undo" : "edit"
                        iconSize: 18
                        color: Appearance.colors.colSubtext
                    }
                    StyledToolTip { text: root.renaming ? Translation.tr("Cancel") : Translation.tr("Rename") }
                }
                RippleButton {
                    implicitWidth: 34
                    implicitHeight: 34
                    buttonRadius: Appearance.rounding.full
                    onClicked: root.closed()
                    contentItem: MaterialSymbol {
                        horizontalAlignment: Text.AlignHCenter
                        text: "close"
                        iconSize: 20
                        color: Appearance.colors.colOnLayer1
                    }
                }
            }

            // ---------------- how it runs
            Heading { visible: root.windows; text: Translation.tr("Playing") }
            Toggle {
                visible: root.windows
                glyph: "speed"
                label: Translation.tr("Performance overlay")
                on: root.game?.hud ?? false
                onClicked: root.set("hud", !on)
            }
            Toggle {
                visible: root.windows
                glyph: "bolt"
                label: Translation.tr("Game mode")
                on: root.game?.gamemode ?? true
                onClicked: root.set("gamemode", !on)
            }
            Toggle {
                visible: root.windows
                glyph: "shield"
                label: Translation.tr("Sandbox")
                on: root.game?.sandbox ?? true
                onClicked: root.set("sandbox", !on)
            }
            Note {
                visible: root.windows
                text: Translation.tr("The sandbox keeps a game out of your files. To let it into one folder, add it further down.")
            }
            StyledComboBox {
                id: limit
                Layout.topMargin: 6
                visible: root.windows
                textRole: "name"
                readonly property var rates: [0, 30, 40, 60, 90, 120, 144]
                    .concat([0, 30, 40, 60, 90, 120, 144].includes(root.game?.fps ?? 0) ? [] : [root.game.fps])
                model: rates.map(rate => ({ name: rate ? Translation.tr("Limit to %1 frames").arg(rate)
                                                       : Translation.tr("No frame limit"), rate: rate }))
                currentIndex: rates.indexOf(root.game?.fps ?? 0)
                onActivated: index => root.set("fps", rates[index] || "")
            }
            StyledComboBox {
                visible: root.windows
                model: [Translation.tr("Newest GE-Proton")].concat(root.library.protons)
                currentIndex: root.library.protons.indexOf(root.game?.proton ?? "") + 1
                onActivated: index => root.set("proton", index ? root.library.protons[index - 1] : "")
            }
            Note { visible: root.windows; Layout.topMargin: 6; text: Translation.tr("Launch options, Enter saves") }
            Field {
                id: argsField
                visible: root.windows
                placeholderText: "-windowed"
                onAccepted: root.set("args", text)
            }
            RippleButton {
                visible: root.windows
                Layout.fillWidth: true
                implicitHeight: 32
                buttonRadius: Appearance.rounding.small
                onClicked: root.advanced = !root.advanced
                contentItem: RowLayout {
                    StyledText {
                        Layout.fillWidth: true
                        Layout.leftMargin: 4
                        text: Translation.tr("Advanced")
                        color: Appearance.colors.colSubtext
                    }
                    MaterialSymbol {
                        text: "expand_more"
                        iconSize: 18
                        color: Appearance.colors.colSubtext
                        rotation: root.advanced ? 180 : 0
                        Behavior on rotation { NumberAnimation { duration: 180 } }
                    }
                }
            }
            Item {
                visible: root.windows && implicitHeight > 0
                Layout.fillWidth: true
                implicitHeight: root.advanced ? more.implicitHeight : 0
                clip: true
                Behavior on implicitHeight { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                ColumnLayout {
                    id: more
                    width: parent.width
                    spacing: 4
                    Note { text: Translation.tr("Settings for the game, as NAME=value") }
                    Field { id: envField; onAccepted: root.set("env", text) }
                    Note { text: Translation.tr("Windows components to install, by winetricks name") }
                    Field {
                        id: verbsField
                        placeholderText: "vcrun2022"
                        onAccepted: root.set("verbs", text)
                    }
                }
            }

            Action {
                Layout.topMargin: 6
                materialIcon: "keyboard"
                mainText: Translation.tr("Key remaps for this game")
                onClicked: root.remapRequested()
            }

            // ---------------- its files
            Heading { visible: root.windows; text: Translation.tr("Files") }
            Action {
                visible: root.windows
                materialIcon: "terminal"
                mainText: Translation.tr("Change its .exe")
                onClicked: root.library.run(["set", root.gameId, "exe"])
            }
            Action {
                visible: root.windows
                materialIcon: "folder_open"
                mainText: Translation.tr("Open the game's folder")
                onClicked: Shell.execDetached(["xdg-open", root.game.folder])
            }
            Action {
                visible: root.windows
                materialIcon: "folder_special"
                mainText: Translation.tr("Open its Windows folder")
                onClicked: root.library.run(["tool", root.gameId, "folder"])
            }
            Action {
                visible: root.windows
                materialIcon: "apps"
                mainText: Translation.tr("Run another program there")
                onClicked: root.library.run(["tool", root.gameId, "program"])
                StyledToolTip { text: Translation.tr("A patch, a mod tool or the game's own settings program") }
            }
            Action {
                visible: root.windows
                materialIcon: "settings"
                mainText: Translation.tr("Wine settings")
                onClicked: root.library.run(["tool", root.gameId, "winecfg"])
            }
            Action {
                visible: !!root.game?.log
                materialIcon: "description"
                mainText: Translation.tr("Open the last log")
                onClicked: Shell.execDetached(["xdg-open", root.game.log])
            }

            // ---------------- folders outside its own
            Heading { visible: root.windows && !!root.game?.sandbox; text: Translation.tr("Other folders it can see") }
            Repeater {
                model: root.windows && root.game?.sandbox ? (root.game.access ?? []) : []
                delegate: ColumnLayout {
                    id: opened
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 0
                    RowLayout {
                        Layout.fillWidth: true
                        StyledText {
                            Layout.fillWidth: true
                            Layout.leftMargin: 4
                            elide: Text.ElideMiddle
                            text: opened.modelData.path
                            color: Appearance.colors.colOnLayer0
                        }
                        RippleButton {
                            implicitWidth: 34
                            implicitHeight: 34
                            buttonRadius: Appearance.rounding.full
                            onClicked: root.library.change(["access", root.gameId, "remove", opened.modelData.path])
                            contentItem: MaterialSymbol {
                                horizontalAlignment: Text.AlignHCenter
                                text: "close"
                                iconSize: 18
                                color: Appearance.colors.colOnLayer1
                            }
                            StyledToolTip { text: Translation.tr("Take it away") }
                        }
                    }
                    Toggle {
                        glyph: "edit"
                        label: Translation.tr("It can change the files")
                        on: opened.modelData.write
                        onClicked: root.library.change(["access", root.gameId, "add", opened.modelData.path]
                            .concat(opened.modelData.write ? [] : ["--write"]))
                    }
                }
            }
            Action {
                visible: root.windows && !!root.game?.sandbox
                materialIcon: "create_new_folder"
                mainText: Translation.tr("Let it see a folder")
                onClicked: root.library.run(["access", root.gameId, "add"])
            }
            Note {
                visible: root.windows && !!root.game?.sandbox && (root.game.access?.length ?? 0) > 0
                text: Translation.tr("In the game, look on drive Z:, then the same path.")
            }

            // ---------------- saves
            Heading { visible: root.windows; text: Translation.tr("Saves") }
            Action {
                visible: root.windows
                materialIcon: root.game?.shared ? "sync" : "sync_disabled"
                mainText: root.game?.shared ? Translation.tr("Shared with Windows") : Translation.tr("Share with Windows")
                onClicked: root.shareRequested()
            }
            Action {
                visible: root.windows
                materialIcon: "download"
                mainText: Translation.tr("Bring saves from Windows once")
                onClicked: root.library.run(["import", root.gameId])
            }

            // ---------------- looks and the list
            Heading { text: Translation.tr("Library") }
            Action {
                materialIcon: "manage_search"
                mainText: Translation.tr("Wrong art? Choose its store page")
                onClicked: root.matchRequested()
            }
            Action {
                materialIcon: "image"
                mainText: Translation.tr("Change cover")
                onClicked: root.library.run(["cover", root.gameId])
            }
            Action {
                materialIcon: "edit"
                mainText: Translation.tr("Rename game")
                onClicked: {
                    nameField.text = root.game?.name ?? "";
                    root.renaming = true;
                    scroller.contentY = 0; // the name is typed at the top
                    nameField.forceActiveFocus();
                }
            }
            Action {
                materialIcon: "panorama"
                mainText: Translation.tr("Change banner")
                onClicked: root.library.run(["cover", root.gameId, "--banner"])
            }
            Action {
                visible: !!root.game?.steam
                materialIcon: "open_in_new"
                mainText: Translation.tr("Open its page in Steam")
                onClicked: root.library.run(["steam", root.gameId])
            }
            Action {
                materialIcon: root.game?.hidden ? "visibility" : "visibility_off"
                mainText: root.game?.hidden ? Translation.tr("Show in the library") : Translation.tr("Hide from the library")
                onClicked: root.set("hidden", !root.game.hidden)
            }
            HoldButton {
                Layout.fillWidth: true
                Layout.topMargin: 8
                materialIcon: "delete"
                mainText: Translation.tr("Hold to remove from library")
                enabled: !root.game?.running
                onHeld: root.library.change(["remove", root.gameId], code => { if (code === 0) root.closed(); })
            }
            HoldButton {
                visible: root.windows
                Layout.fillWidth: true
                holdTime: 1500
                materialIcon: "delete_forever"
                mainText: Translation.tr("Hold to remove with Windows folder")
                enabled: !root.game?.running
                onHeld: root.library.change(["remove", root.gameId, "--delete-files"], code => { if (code === 0) root.closed(); })
            }
            Note {
                text: root.windows ? Translation.tr("The game's own files stay. Saves are copied to a backup before its Windows folder is deleted.")
                                   : Translation.tr("The game stays installed in Steam.")
            }
        }
    }
}
