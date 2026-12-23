pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// Asking before two systems are given one copy of a game's saves.
Item {
    id: root
    required property var library
    property var game: null
    property bool shown: false
    property string keep: ""
    readonly property var saves: library.share?.id === game?.id ? library.share : null
    readonly property bool both: !!saves?.linux && !!saves?.windows

    function open(which) {
        root.game = which;
        root.keep = "";
        root.shown = true;
        root.library.checkShare(which.id);
    }
    function close() { root.shown = false; }
    function apply(args) {
        const id = root.game.id;
        root.library.change(["share", id].concat(args), () => root.library.checkShare(id));
    }

    visible: opacity > 0
    enabled: shown
    opacity: shown ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 160 } }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0, 0, 0, 0.55)
        MouseArea { anchors.fill: parent; onClicked: root.close() }
    }

    component Side: RippleButton {
        id: side
        property string title
        property var found: null
        property var other: null
        property bool choosable: false
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: 86
        buttonRadius: Appearance.rounding.small
        enabled: choosable
        opacity: 1
        colBackground: Appearance.m3colors.m3surfaceContainerHighest
        colBackgroundToggled: Appearance.colors.colSecondaryContainer
        colBackgroundToggledHover: Appearance.colors.colSecondaryContainerHover
        contentItem: ColumnLayout {
            spacing: 2
            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: side.title
                font.pixelSize: Appearance.font.pixelSize.larger
                color: side.toggled ? Appearance.colors.colOnSecondaryContainer : Appearance.colors.colOnLayer2
            }
            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: side.found ? Translation.tr("%1 files, %2").arg(side.found.files)
                          .arg(new Date(side.found.changed * 1000).toLocaleString(Qt.locale(), "d MMM, hh:mm"))
                    : Translation.tr("No save here")
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Appearance.colors.colSubtext
            }
            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                opacity: !!side.found && !!side.other && side.found.changed > side.other.changed ? 1 : 0
                text: Translation.tr("Newer")
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Appearance.colors.colPrimary
            }
        }
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(540, parent.width - 48)
        height: column.implicitHeight + 40
        radius: Appearance.rounding.normal
        color: Appearance.m3colors.m3surfaceContainerHigh
        scale: root.shown ? 1 : 0.96
        Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        MouseArea { anchors.fill: parent }

        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
            spacing: 10

            StyledText {
                text: Translation.tr("Saves of %1").arg(root.game?.name ?? "")
                Layout.fillWidth: true
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.larger
                color: Appearance.colors.colOnLayer0
            }
            StyledText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Appearance.colors.colSubtext
                text: !root.saves ? Translation.tr("Looking at the saves")
                    : !root.saves.possible ? root.saves.why
                    : root.saves.on ? Translation.tr("Linux and Windows use one copy of these saves. On Windows, run link-saves.bat once if you have not yet.")
                    : root.both ? Translation.tr("Both systems have a save. Pick the one to keep. Both are backed up first.")
                    : Translation.tr("Linux and Windows will use one copy of these saves. A backup is made first.")
            }
            StyledIndeterminateProgressBar {
                Layout.fillWidth: true
                visible: !root.saves
            }
            RowLayout {
                Layout.fillWidth: true
                visible: !!root.saves && root.saves.possible && !root.saves.on
                spacing: 8
                Side {
                    title: "Linux"
                    found: root.saves?.linux ?? null
                    other: root.saves?.windows ?? null
                    choosable: root.both
                    toggled: root.keep === "linux"
                    onClicked: root.keep = "linux"
                }
                Side {
                    title: "Windows"
                    found: root.saves?.windows ?? null
                    other: root.saves?.linux ?? null
                    choosable: root.both
                    toggled: root.keep === "windows"
                    onClicked: root.keep = "windows"
                }
            }
            StyledText {
                Layout.fillWidth: true
                visible: !!root.saves?.script && (root.saves.possible || root.saves.on)
                wrapMode: Text.WrapAnywhere
                text: root.saves?.script ?? ""
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Appearance.colors.colSubtext
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Layout.topMargin: 6
                spacing: 8
                DialogButton {
                    buttonText: Translation.tr("Close")
                    onClicked: root.close()
                }
                DialogButton {
                    visible: !!root.saves?.on
                    buttonText: Translation.tr("Stop sharing")
                    onClicked: root.apply(["off"])
                }
                DialogButton {
                    visible: !!root.saves && root.saves.possible && !root.saves.on
                    enabled: !root.both || root.keep !== ""
                    buttonText: Translation.tr("Share")
                    onClicked: root.apply(root.keep ? ["on", "--keep", root.keep] : ["on"])
                }
            }
        }
    }
}
