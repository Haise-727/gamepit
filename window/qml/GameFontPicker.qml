pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// One font choice: a row that opens into a list of the installed fonts.
ColumnLayout {
    id: root
    property string label
    property string value // empty: the same as the desktop
    property bool open: false
    signal picked(string family)

    // icon fonts would show their names as pictures
    readonly property var families: Qt.fontFamilies().filter(f => !/symbols|icons|emoji/i.test(f))
    function shown(family) { return family || Translation.tr("Same as the desktop"); }

    Layout.fillWidth: true
    spacing: 4

    RippleButton {
        Layout.fillWidth: true
        implicitHeight: 40
        buttonRadius: Appearance.rounding.small
        horizontalPadding: 10
        colBackground: Appearance.m3colors.m3surfaceContainerHigh
        onClicked: root.open = !root.open
        contentItem: RowLayout {
            spacing: 10
            StyledText { text: root.label; color: Appearance.colors.colOnLayer1 }
            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignRight
                elide: Text.ElideRight
                text: root.shown(root.value)
                color: Appearance.colors.colSubtext
            }
            MaterialSymbol {
                text: root.open ? "expand_less" : "expand_more"
                iconSize: 18
                color: Appearance.colors.colSubtext
            }
        }
    }
    Loader {
        Layout.fillWidth: true
        active: root.open
        visible: active
        sourceComponent: ColumnLayout {
            spacing: 4
            MaterialTextField {
                id: find
                Layout.fillWidth: true
                implicitHeight: 44
                placeholderText: Translation.tr("Search fonts")
                Component.onCompleted: forceActiveFocus()
            }
            StyledListView {
                Layout.fillWidth: true
                Layout.preferredHeight: 224
                clip: true
                spacing: 0
                boundsBehavior: Flickable.StopAtBounds
                model: [""].concat(root.families.filter(f => f.toLowerCase().includes(find.text.toLowerCase())))
                delegate: RippleButton {
                    id: choice
                    required property string modelData
                    width: ListView.view.width
                    implicitHeight: 32
                    buttonRadius: Appearance.rounding.small
                    horizontalPadding: 10
                    toggled: modelData === root.value
                    onClicked: { root.picked(modelData); root.open = false; }
                    contentItem: StyledText {
                        text: root.shown(choice.modelData)
                        elide: Text.ElideRight
                        font.family: choice.modelData || Appearance.font.family.main
                        color: choice.toggled ? Appearance.colors.colOnPrimary : Appearance.colors.colOnLayer1
                    }
                }
            }
        }
    }
}
