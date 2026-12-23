import QtQuick
import QtQuick.Effects
import "kit"

// The wide picture behind a game's title. One picture fades into the next. A
// game with no banner shows its cover, blurred, so the colours still fit.
Item {
    id: root
    property var game: null
    property color shade: Appearance.m3colors.m3background
    readonly property string wanted: {
        const file = game?.banner || game?.cover || "";
        return file ? "file://" + encodeURIComponent(file).replace(/%2F/g, "/") : "";
    }
    property var front: null // the picture on show

    onWantedChanged: swap()
    Component.onCompleted: swap()
    // The picture out of sight loads the new one, and comes forward once ready.
    function swap() {
        if (!root.wanted) { root.front = null; return; }
        for (const layer of [primary, second])
            if (layer.source.toString() === root.wanted && layer.status === Image.Ready) {
                root.front = layer;
                return;
            }
        const next = root.front === primary ? second : primary;
        next.soft = !root.game?.banner;
        next.source = root.wanted;
    }
    function ready(layer) {
        if (layer.status === Image.Ready && layer.source.toString() === root.wanted) root.front = layer;
    }

    clip: true

    component Layer: Item {
        id: layer
        property alias source: picture.source
        property alias status: picture.status
        property bool soft: false
        property bool shown: false
        anchors.fill: parent
        opacity: shown ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 320; easing.type: Easing.InOutQuad } }
        Image {
            id: picture
            anchors.fill: parent
            asynchronous: true
            fillMode: Image.PreserveAspectCrop
            sourceSize.width: layer.soft ? 160 : 1920
            visible: !layer.soft
        }
        MultiEffect {
            anchors.fill: parent
            source: picture
            blurEnabled: true
            blur: 1
            blurMax: 64
            autoPaddingEnabled: false
            visible: layer.soft && picture.status === Image.Ready
        }
    }
    Layer {
        id: primary
        shown: root.front === primary
        onStatusChanged: root.ready(primary)
    }
    Layer {
        id: second
        shown: root.front === second
        onStatusChanged: root.ready(second)
    }

    // shade where the words go, so they read over any picture
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.rgba(root.shade.r, root.shade.g, root.shade.b, 0.92) }
            GradientStop { position: 0.45; color: Qt.rgba(root.shade.r, root.shade.g, root.shade.b, 0.65) }
            GradientStop { position: 1; color: Qt.rgba(root.shade.r, root.shade.g, root.shade.b, 0.05) }
        }
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: parent.height * 0.6
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(root.shade.r, root.shade.g, root.shade.b, 0) }
            GradientStop { position: 1; color: root.shade }
        }
    }
}
