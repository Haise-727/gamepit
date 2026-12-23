import QtQuick
import QtQuick.Layouts
import "kit"

// A setting that is on or off. The switch only shows it: the row changes it,
// and the switch follows once it is saved.
RippleButton {
    id: root
    property string glyph
    property string label
    property bool on
    Layout.fillWidth: true
    implicitHeight: 40
    buttonRadius: Appearance.rounding.small
    horizontalPadding: 6
    contentItem: RowLayout {
        spacing: 12
        MaterialSymbol { text: root.glyph; iconSize: 18; color: Appearance.colors.colOnLayer1 }
        StyledText {
            Layout.fillWidth: true
            text: root.label
            elide: Text.ElideRight
            color: Appearance.colors.colOnLayer1
        }
        Item {
            implicitWidth: knob.implicitWidth
            implicitHeight: knob.implicitHeight
            StyledSwitch { id: knob; checked: root.on }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.clicked()
            }
        }
    }
}
