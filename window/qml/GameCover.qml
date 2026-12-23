import QtQuick
import QtQuick.Layouts
import "kit"

// A game's tall picture: its cover, else the icon from its program, else a pad.
Rectangle {
    id: root
    property var game: null
    property bool named: true // write the name when there is no cover
    readonly property string wanted: path(game?.cover)
    readonly property int stamp: game?.stamp ?? 0

    function path(file) {
        return file ? "file://" + encodeURIComponent(file).replace(/%2F/g, "/") : "";
    }
    // A picture replaced under the same name has the same address: load it again.
    onStampChanged: { cover.source = ""; cover.source = Qt.binding(() => root.wanted); }

    radius: Appearance.rounding.small
    color: Appearance.colors.colLayer2
    layer.enabled: true
    layer.effect: RoundMask { maskSource: shape }
    MaskShape { id: shape; radius: root.radius }

    ColumnLayout {
        anchors.centerIn: parent
        width: parent.width - 12
        visible: cover.status !== Image.Ready
        spacing: 8
        Image {
            id: icon
            Layout.alignment: Qt.AlignHCenter
            readonly property real side: Math.min(root.width * 0.5, 96)
            Layout.preferredWidth: side
            Layout.preferredHeight: side
            visible: status === Image.Ready
            asynchronous: true
            sourceSize: Qt.size(256, 256)
            source: root.path(root.game?.icon)
        }
        MaterialSymbol {
            Layout.alignment: Qt.AlignHCenter
            visible: !icon.visible
            text: "sports_esports"
            iconSize: Math.min(root.width * 0.4, 40)
            color: Appearance.colors.colSubtext
        }
        StyledText {
            Layout.fillWidth: true
            visible: root.named
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
            text: root.game?.name ?? ""
            color: Appearance.colors.colOnLayer2
        }
    }
    Image {
        id: cover
        anchors.fill: parent
        asynchronous: true
        cache: false
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: Math.max(1, root.width * 2)
        source: root.wanted
        opacity: status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 180 } }
    }
    Rectangle { // a quiet mark on the games Steam runs
        visible: !!root.game?.steam
        anchors { right: parent.right; top: parent.top; margins: 6 }
        width: 22
        height: 22
        radius: 11
        color: Qt.rgba(0, 0, 0, 0.6)
        CustomIcon {
            anchors.centerIn: parent
            width: 14
            height: 14
            source: "steam-symbolic"
            colorize: true
            color: "white"
        }
    }
}
