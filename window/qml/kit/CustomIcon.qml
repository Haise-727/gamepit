import QtQuick
import QtQuick.Effects
import Gamepit

// A picture used as an icon: one of gamepit's own by name, or a file.
Item {
    id: root
    property string source
    property bool colorize: false
    property color color: Appearance.colors.colOnLayer0
    implicitWidth: 16
    implicitHeight: 16

    Image {
        id: picture
        anchors.fill: parent
        visible: !root.colorize
        source: root.source === "" || root.source.startsWith("file:") ? root.source : Shell.asset(root.source)
        sourceSize: Qt.size(Math.max(1, root.width * 2), Math.max(1, root.height * 2))
        fillMode: Image.PreserveAspectFit
    }
    MultiEffect { // whitened, then tinted, so that any drawing takes the colour
        anchors.fill: picture
        visible: root.colorize && picture.status === Image.Ready
        source: picture
        brightness: 1
        colorization: 1
        colorizationColor: root.color
    }
}
