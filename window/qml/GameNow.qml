import QtQuick
import QtQuick.Layouts
import "kit"

// A game that is running, or on its way, for the side of the window.
Rectangle {
    id: root
    required property var library
    property var game: null
    signal picked
    readonly property bool starting: library.preparing(game)

    Layout.fillWidth: true
    implicitHeight: body.implicitHeight + 16
    radius: Appearance.rounding.small
    color: Appearance.colors.colLayer2

    MouseArea { // under the buttons: show this game
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root.picked()
    }
    ColumnLayout {
        id: body
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 8 }
        spacing: 6
        RowLayout {
            spacing: 8
            Image {
                Layout.preferredWidth: 30
                Layout.preferredHeight: 42
                visible: status === Image.Ready
                source: root.library.url(root.game?.cover ?? "")
                sourceSize.width: 60
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                StyledText {
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    text: root.game?.name ?? ""
                    color: Appearance.colors.colOnLayer2
                }
                StyledText {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: root.library.status(root.game)
                    font.pixelSize: Appearance.font.pixelSize.smaller
                    color: Appearance.colors.colSubtext
                }
            }
        }
        HoldButton { // a touch is not enough to end a game
            Layout.fillWidth: true
            visible: !root.starting
            enabled: root.game?.phase !== "stopping"
            colBackground: Appearance.colors.colLayer3
            colBackgroundHover: Appearance.m3colors.m3surfaceContainerHighest
            materialIcon: "stop"
            mainText: Translation.tr("Hold to stop")
            onHeld: root.library.run(["stop", root.game.id])
        }
        RippleButtonWithIcon {
            Layout.fillWidth: true
            visible: root.starting
            colBackground: Appearance.colors.colLayer3
            colBackgroundHover: Appearance.m3colors.m3surfaceContainerHighest
            materialIcon: "close"
            mainText: Translation.tr("Cancel")
            onClicked: root.library.run(["stop", root.game.id])
        }
    }
}
