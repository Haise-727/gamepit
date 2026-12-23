import QtQuick
import QtQuick.Layouts

RippleButton {
    id: root
    property string materialIcon
    property bool materialIconFill: true
    property string mainText

    implicitHeight: 35
    horizontalPadding: 10
    colBackground: Appearance.colors.colLayer2
    colBackgroundHover: Appearance.colors.colLayer2Hover

    contentItem: RowLayout {
        spacing: 8
        MaterialSymbol {
            text: root.materialIcon
            iconSize: Appearance.font.pixelSize.larger
            fill: root.materialIconFill ? 1 : 0
            color: Appearance.colors.colOnLayer2
        }
        StyledText {
            Layout.fillWidth: true
            elide: Text.ElideRight
            text: root.mainText
            color: Appearance.colors.colOnLayer2
        }
    }
}
