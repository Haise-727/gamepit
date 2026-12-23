pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// Everything that can be put into the library: a program, a setup file, a
// folder, and what was found on this computer.
Item {
    id: root
    required property var library
    property bool active: false
    property string adding: ""

    onActiveChanged: if (active) library.findGames()
    readonly property string places: library.folders.join("\n") + "|" + library.games.length
    onPlacesChanged: if (active) library.findGames()

    function tail(path) { return path.split("/").slice(-2).join("/"); }

    component Heading: StyledText {
        Layout.topMargin: 14
        font.pixelSize: Appearance.font.pixelSize.larger
        color: Appearance.colors.colOnLayer0
    }
    component Card: Rectangle {
        default property alias content: inner.data
        Layout.fillWidth: true
        implicitHeight: inner.implicitHeight + 20
        radius: Appearance.rounding.small
        color: Appearance.colors.colLayer1
        ColumnLayout {
            id: inner
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10; leftMargin: 14 }
            spacing: 6
        }
    }
    component Big: RippleButton {
        id: big
        property string glyph
        property string title
        property string note
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: Appearance.box(88)
        buttonRadius: Appearance.rounding.normal
        colBackground: Appearance.colors.colLayer1
        colBackgroundHover: Appearance.colors.colLayer1Hover
        contentItem: ColumnLayout {
            spacing: 2
            MaterialSymbol {
                Layout.alignment: Qt.AlignHCenter
                text: big.glyph
                iconSize: Appearance.boxText(24)
                color: Appearance.colors.colPrimary
            }
            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: big.title
                color: Appearance.colors.colOnLayer1
            }
            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: big.note
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Appearance.colors.colSubtext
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
            width: parent.width
            spacing: 6

            StyledText {
                text: Translation.tr("Add games")
                font { family: Appearance.font.family.title; pixelSize: Appearance.font.pixelSize.title }
                color: Appearance.colors.colOnLayer0
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6
                spacing: 8
                Big {
                    glyph: "folder_open"
                    title: Translation.tr("Browse for a .exe")
                    note: Translation.tr("A game that is already unpacked")
                    onClicked: root.library.run(["browse"])
                }
                Big {
                    glyph: "install_desktop"
                    title: Translation.tr("Run a setup file")
                    note: Translation.tr("Installs it, then adds it")
                    onClicked: root.library.run(["install"])
                }
                Big {
                    glyph: "create_new_folder"
                    title: Translation.tr("Watch a folder")
                    note: Translation.tr("Games in it show up below")
                    onClicked: root.library.run(["folder", "pick"])
                }
            }

            // ---------------- setups under way
            Heading { visible: root.library.installs.length > 0; text: Translation.tr("Being installed") }
            Repeater {
                model: root.library.installs
                delegate: Card {
                    id: install
                    required property var modelData
                    StyledText {
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        text: install.modelData.name
                        color: Appearance.colors.colOnLayer1
                    }
                    StyledText {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        font.pixelSize: Appearance.font.pixelSize.small
                        color: Appearance.colors.colSubtext
                        text: install.modelData.state === "running"
                                ? Translation.tr("The setup program is open. Install to G:\\ to keep the game on your games drive.")
                            : install.modelData.state === "choose" ? Translation.tr("Which program starts the game?")
                            : install.modelData.state === "nothing" ? Translation.tr("The setup ended without leaving a program.")
                            : Translation.tr("The setup did not finish.")
                    }
                    StyledIndeterminateProgressBar {
                        Layout.fillWidth: true
                        visible: install.modelData.state === "running"
                    }
                    Repeater {
                        model: install.modelData.state === "choose" ? install.modelData.exes : []
                        delegate: RippleButtonWithIcon {
                            required property string modelData
                            Layout.fillWidth: true
                            materialIcon: "play_circle"
                            materialIconFill: false
                            mainText: root.tail(modelData)
                            onClicked: root.library.change(["install-finish", install.modelData.id, modelData])
                        }
                    }
                    HoldButton {
                        visible: install.modelData.state !== "running"
                        materialIcon: "close"
                        mainText: Translation.tr("Hold to discard")
                        onHeld: root.library.change(["install-cancel", install.modelData.id])
                    }
                }
            }

            // ---------------- found
            Heading { text: Translation.tr("Found on this computer") }
            StyledText {
                visible: root.library.found.length === 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Appearance.colors.colSubtext
                text: Translation.tr("Nothing new. Steam games and games in the watched folders show up here.")
            }
            Repeater {
                model: root.library.found
                delegate: Rectangle {
                    id: entry
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: Appearance.box(48)
                    radius: Appearance.rounding.small
                    color: Appearance.colors.colLayer1
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: Appearance.box(14)
                        anchors.rightMargin: 8
                        spacing: 12
                        StyledText {
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                            text: entry.modelData.name
                            font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.small)
                            color: Appearance.colors.colOnLayer1
                        }
                        StyledText {
                            text: entry.modelData.steam ? "Steam" : "EXE"
                            font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.smaller)
                            color: Appearance.colors.colSubtext
                        }
                        RippleButtonWithIcon {
                            boxed: true
                            materialIcon: "add"
                            enabled: root.adding !== entry.modelData.id
                            mainText: enabled ? Translation.tr("Add") : Translation.tr("Adding")
                            onClicked: {
                                root.adding = entry.modelData.id;
                                root.library.change(["add", entry.modelData.id], () => root.adding = "");
                            }
                        }
                    }
                }
            }

            // ---------------- watched folders
            Heading { visible: root.library.folders.length > 0; text: Translation.tr("Watched folders") }
            Repeater {
                model: root.library.folders
                delegate: RowLayout {
                    id: folderRow
                    required property string modelData
                    Layout.fillWidth: true
                    spacing: 8
                    MaterialSymbol { text: "folder"; iconSize: 18; color: Appearance.colors.colSubtext }
                    StyledText {
                        Layout.fillWidth: true
                        elide: Text.ElideMiddle
                        text: folderRow.modelData
                        color: Appearance.colors.colSubtext
                    }
                    RippleButtonWithIcon {
                        materialIcon: "close"
                        mainText: Translation.tr("Stop watching")
                        onClicked: root.library.change(["folder", "remove", folderRow.modelData])
                    }
                }
            }
        }
    }
}
