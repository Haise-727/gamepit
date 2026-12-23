import QtQuick

// A round button holding one icon.
RippleButton {
    id: root
    property string glyph
    property real glyphSize: 20
    property bool filled: false
    property color glyphColor: Appearance.colors.colOnLayer1

    implicitWidth: 34
    implicitHeight: 34
    buttonRadius: Appearance.rounding.full
    contentItem: MaterialSymbol {
        horizontalAlignment: Text.AlignHCenter
        text: root.glyph
        iconSize: root.glyphSize
        fill: root.filled ? 1 : 0
        color: root.glyphColor
    }
}
