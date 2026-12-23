import QtQuick

RippleButton {
    id: root
    property string buttonText
    implicitHeight: 36
    horizontalPadding: 14
    buttonRadius: Appearance.rounding.full
    contentItem: StyledText {
        horizontalAlignment: Text.AlignHCenter
        text: root.buttonText
        color: root.enabled ? Appearance.colors.colPrimary : Appearance.colors.colSubtext
    }
}
