pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Gamepit
import "kit"

// What `gamepit doctor` found, worst first, with a button where gamepit can fix it.
Item {
    id: root
    required property var library
    property bool active: false
    property bool fetching: false

    onActiveChanged: if (active) library.checkUp()

    StyledFlickable {
        anchors.fill: parent
        anchors.margins: 16
        clip: true
        contentHeight: column.implicitHeight

        ColumnLayout {
            id: column
            width: Math.min(parent.width, 720)
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                StyledText {
                    Layout.fillWidth: true
                    text: Translation.tr("Doctor")
                    font { family: Appearance.font.family.title; pixelSize: Appearance.font.pixelSize.title }
                }
                RippleButtonWithIcon {
                    implicitHeight: 36
                    materialIcon: "refresh"
                    mainText: Translation.tr("Check again")
                    onClicked: root.library.checkUp()
                }
            }
            StyledIndeterminateProgressBar {
                Layout.fillWidth: true
                visible: root.library.doctor === null
            }
            Repeater {
                model: root.library.doctor ?? []
                delegate: Rectangle {
                    id: card
                    required property var modelData
                    readonly property bool fine: modelData.state === "ok"
                    Layout.fillWidth: true
                    implicitHeight: row.implicitHeight + 18
                    radius: Appearance.rounding.small
                    color: Appearance.colors.colLayer1
                    RowLayout {
                        id: row
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 12 }
                        spacing: 12
                        MaterialSymbol {
                            Layout.alignment: Qt.AlignTop
                            text: card.fine ? "check_circle" : card.modelData.state === "warn" ? "warning" : "error"
                            fill: 1
                            iconSize: 20
                            color: card.fine ? Appearance.colors.colPrimary
                                 : card.modelData.state === "warn" ? Appearance.colors.colOnLayer1 : Appearance.colors.colError
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            StyledText {
                                Layout.fillWidth: true
                                text: card.modelData.title
                                elide: Text.ElideRight
                                color: Appearance.colors.colOnLayer1
                            }
                            StyledText {
                                Layout.fillWidth: true
                                text: card.modelData.detail
                                wrapMode: Text.Wrap
                                font.pixelSize: Appearance.font.pixelSize.smaller
                                color: Appearance.colors.colSubtext
                            }
                            StyledText {
                                Layout.fillWidth: true
                                visible: !card.fine && card.modelData.how !== ""
                                text: card.modelData.how
                                wrapMode: Text.WrapAnywhere
                                font { family: "monospace"; pixelSize: Appearance.font.pixelSize.smaller }
                                color: Appearance.colors.colOnLayer1
                            }
                        }
                        RoundButton {
                            visible: !card.fine && card.modelData.how !== "" && card.modelData.fix.length === 0
                            glyph: "content_copy"
                            glyphSize: 17
                            onClicked: Shell.copy(card.modelData.how)
                            StyledToolTip { text: Translation.tr("Copy") }
                        }
                        RippleButtonWithIcon {
                            visible: !card.fine && card.modelData.fix.length > 0
                            implicitHeight: 34
                            materialIcon: "build"
                            enabled: !(root.fetching && card.modelData.id === "proton")
                            mainText: enabled ? Translation.tr("Fix") : Translation.tr("Fetching, see Space")
                            onClicked: {
                                const fix = card.modelData.fix;
                                if (fix[0] !== "proton") root.library.change(fix, () => root.library.checkUp());
                                else { root.fetching = true; root.library.run(fix); }
                            }
                        }
                    }
                }
            }
        }
    }
}
