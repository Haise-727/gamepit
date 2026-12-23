pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Gamepit
import "kit"

// How the window looks. Slides in from the right, and every change shows at once.
Rectangle {
    id: root
    signal closed
    readonly property var settings: Config.options.games

    function reset() {
        settings.icon = "distro";
        settings.coverSize = "medium";
        settings.banner = "medium";
        settings.names = false;
        settings.about = true;
        settings.textSize = "normal";
        settings.font = "";
        settings.titleFont = "";
        settings.theme = "auto";
    }

    radius: Appearance.rounding.normal
    color: Appearance.m3colors.m3surfaceContainer

    component Heading: StyledText {
        Layout.topMargin: 12
        Layout.leftMargin: 4
        Layout.bottomMargin: 2
        font.pixelSize: Appearance.font.pixelSize.small
        color: Appearance.colors.colPrimary
    }

    MouseArea { anchors.fill: parent } // clicks stay here

    StyledFlickable {
        anchors.fill: parent
        anchors.margins: 14
        clip: true
        contentHeight: column.implicitHeight

        ColumnLayout {
            id: column
            width: parent.width
            spacing: 4

            RowLayout {
                Layout.fillWidth: true
                StyledText {
                    Layout.fillWidth: true
                    Layout.leftMargin: 4
                    text: Translation.tr("Appearance")
                    font.pixelSize: Appearance.font.pixelSize.larger
                    color: Appearance.colors.colOnLayer0
                }
                RippleButton {
                    implicitWidth: 34
                    implicitHeight: 34
                    buttonRadius: Appearance.rounding.full
                    onClicked: root.closed()
                    contentItem: MaterialSymbol {
                        horizontalAlignment: Text.AlignHCenter
                        text: "close"
                        iconSize: 20
                        color: Appearance.colors.colOnLayer1
                    }
                }
            }

            Heading { text: Translation.tr("Covers") }
            ConfigSelectionArray {
                currentValue: root.settings.coverSize
                onSelected: value => root.settings.coverSize = value
                options: [
                    { displayName: Translation.tr("Small"), value: "small" },
                    { displayName: Translation.tr("Medium"), value: "medium" },
                    { displayName: Translation.tr("Large"), value: "large" },
                    { displayName: Translation.tr("Huge"), value: "huge" }
                ]
            }
            GameToggle {
                glyph: "title"
                label: Translation.tr("Names under covers")
                on: root.settings.names
                onClicked: root.settings.names = !on
            }

            Heading { text: Translation.tr("Banner") }
            ConfigSelectionArray {
                currentValue: root.settings.banner
                onSelected: value => root.settings.banner = value
                options: [
                    { displayName: Translation.tr("Compact"), value: "compact" },
                    { displayName: Translation.tr("Medium"), value: "medium" },
                    { displayName: Translation.tr("Large"), value: "large" }
                ]
            }
            GameToggle {
                glyph: "notes"
                label: Translation.tr("Game description")
                enabled: root.settings.banner !== "compact"
                opacity: enabled ? 1 : 0.5
                on: root.settings.about
                onClicked: root.settings.about = !on
            }

            Heading { text: Translation.tr("Text") }
            ConfigSelectionArray {
                currentValue: root.settings.textSize
                onSelected: value => root.settings.textSize = value
                options: [
                    { displayName: Translation.tr("Small"), value: "small" },
                    { displayName: Translation.tr("Normal"), value: "normal" },
                    { displayName: Translation.tr("Large"), value: "large" }
                ]
            }
            GameFontPicker {
                Layout.topMargin: 6
                label: Translation.tr("Titles")
                value: root.settings.titleFont
                onPicked: family => root.settings.titleFont = family
            }
            GameFontPicker {
                label: Translation.tr("Other text")
                value: root.settings.font
                onPicked: family => root.settings.font = family
            }

            Heading { text: Translation.tr("Colours") }
            ConfigSelectionArray {
                currentValue: root.settings.theme
                onSelected: value => root.settings.theme = value
                options: [
                    { displayName: Translation.tr("The desktop's"), value: "auto" },
                    { displayName: Translation.tr("Dark"), value: "dark" },
                    { displayName: Translation.tr("Light"), value: "light" }
                ]
            }

            Heading { text: Translation.tr("Icon beside the title") }
            ConfigSelectionArray {
                currentValue: root.settings.icon
                onSelected: value => root.settings.icon = value
                options: [
                    { displayName: Translation.tr("Distro"), icon: "deployed_code", value: "distro" },
                    ...(Shell.ashura ? [{ displayName: "阿 Ashura", value: "ashura" }] : []),
                    { displayName: Translation.tr("None"), icon: "block", value: "none" }
                ]
            }

            RippleButtonWithIcon {
                Layout.fillWidth: true
                Layout.topMargin: 16
                implicitHeight: 36
                materialIcon: "restart_alt"
                materialIconFill: false
                mainText: Translation.tr("Back to the defaults")
                onClicked: root.reset()
            }
        }
    }
}
