import QtQuick

MaterialTextField {
    id: root
    property color colBackground: Appearance.m3colors.m3surfaceContainer
    implicitHeight: 40
    leftPadding: 18
    background: Rectangle {
        radius: height / 2
        color: root.colBackground
        border { width: root.padHere ? 2 : 0; color: Appearance.colors.colPrimary }
    }
}
