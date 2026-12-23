import QtQuick
import QtQuick.Templates as T

T.TextField {
    id: root
    property bool padStop: true
    property bool padHere: false
    function padPress() { forceActiveFocus(); } // then typed on the keyboard

    implicitWidth: 200
    implicitHeight: 44
    leftPadding: 14
    rightPadding: 14
    verticalAlignment: TextInput.AlignVCenter
    selectByMouse: true
    font { family: Appearance.font.family.main; pixelSize: Appearance.font.pixelSize.small }
    color: Appearance.colors.colOnLayer2
    selectionColor: Appearance.colors.colSecondaryContainer
    selectedTextColor: Appearance.colors.colOnSecondaryContainer

    StyledText {
        anchors { fill: parent; leftMargin: root.leftPadding; rightMargin: root.rightPadding }
        visible: root.text === "" && root.preeditText === ""
        text: root.placeholderText
        elide: Text.ElideRight
        color: Appearance.colors.colSubtext
    }
    background: Rectangle {
        radius: Appearance.rounding.small
        color: "transparent"
        border {
            width: root.activeFocus || root.padHere ? 2 : 1
            color: root.activeFocus || root.padHere ? Appearance.colors.colPrimary : Appearance.m3colors.m3outlineVariant
        }
    }
}
