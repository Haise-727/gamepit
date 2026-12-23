import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

T.ComboBox {
    id: root
    Layout.fillWidth: true
    implicitWidth: 200
    implicitHeight: 40
    leftPadding: 14
    rightPadding: 34
    hoverEnabled: true
    focusPolicy: Qt.NoFocus
    opacity: enabled ? 1 : 0.4

    // A controller steps to the next choice. The choice shown follows whatever
    // the setting turns into, so nothing is set here.
    property bool padStop: true
    property bool padHere: false
    function padPress() { if (count > 1) activated((currentIndex + 1) % count); }

    HoverHandler { cursorShape: Qt.PointingHandCursor }

    background: Rectangle {
        radius: Appearance.rounding.full
        color: root.hovered || root.padHere ? Appearance.colors.colSecondaryContainerHover
                                            : Appearance.colors.colSecondaryContainer
        Behavior on color { ColorAnimation { duration: 120 } }
    }
    contentItem: StyledText {
        text: root.displayText
        elide: Text.ElideRight
        color: Appearance.colors.colOnSecondaryContainer
    }
    indicator: MaterialSymbol {
        x: root.width - width - 12
        y: (root.height - height) / 2
        text: "expand_more"
        iconSize: 18
        color: Appearance.colors.colOnSecondaryContainer
        rotation: root.popup.visible ? 180 : 0
    }
    delegate: T.ItemDelegate {
        id: choice
        required property int index
        width: ListView.view.width
        implicitHeight: 34
        leftPadding: 10
        hoverEnabled: true
        contentItem: StyledText {
            text: root.textAt(choice.index)
            elide: Text.ElideRight
            color: root.currentIndex === choice.index ? Appearance.colors.colOnPrimary : Appearance.colors.colOnLayer2
        }
        background: Rectangle {
            radius: Appearance.rounding.verysmall
            color: root.currentIndex === choice.index ? Appearance.colors.colPrimary
                 : choice.hovered ? Appearance.colors.colLayer2Hover : "transparent"
        }
    }
    popup: T.Popup {
        y: root.height + 4
        width: root.width
        height: Math.min(contentItem.implicitHeight + 12, 320)
        padding: 6
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: root.popup.visible ? root.delegateModel : null
            currentIndex: root.highlightedIndex
            boundsBehavior: Flickable.StopAtBounds
        }
        background: Rectangle {
            radius: Appearance.rounding.small
            color: Appearance.m3colors.m3surfaceContainerHigh
            border { width: 1; color: Appearance.m3colors.m3outlineVariant }
        }
    }
}
