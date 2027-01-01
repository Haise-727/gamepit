pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Gamepit
import "kit"

// How the window looks, one tab of the settings. Every change shows at once.
StyledFlickable {
    id: root
    required property var library
    readonly property var settings: Config.options.games

    function reset() {
        settings.icon = "distro";
        settings.coverSize = "medium";
        settings.banner = "medium";
        settings.names = false;
        settings.about = true;
        settings.textSize = "normal";
        settings.listSize = "normal";
        settings.font = "";
        settings.titleFont = "";
        settings.theme = "auto";
    }

    component Heading: StyledText {
        Layout.topMargin: 14
        Layout.leftMargin: 4
        Layout.bottomMargin: 2
        font.pixelSize: Appearance.font.pixelSize.small
        color: Appearance.colors.colPrimary
    }

    clip: true
    contentHeight: column.implicitHeight

    ColumnLayout {
        id: column
        width: Math.min(root.width, 560)
        spacing: 4

        Heading { Layout.topMargin: 0; text: Translation.tr("Covers") }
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

        Heading { text: Translation.tr("Boxes in lists") }
        ConfigSelectionArray {
            currentValue: root.settings.listSize
            onSelected: value => root.settings.listSize = value
            options: [
                { displayName: Translation.tr("Normal"), value: "normal" },
                { displayName: Translation.tr("Large"), value: "large" },
                { displayName: Translation.tr("Huge"), value: "huge" }
            ]
        }
        Rectangle { // what one looks like at this size
            Layout.fillWidth: true
            Layout.topMargin: 6
            implicitHeight: Appearance.box(52)
            radius: Appearance.rounding.small
            color: Appearance.colors.colLayer1
            RowLayout {
                anchors { fill: parent; leftMargin: Appearance.box(14); rightMargin: 14 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    StyledText {
                        text: Translation.tr("A game")
                        font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.small)
                        color: Appearance.colors.colOnLayer1
                    }
                    StyledText {
                        text: Translation.tr("As the rows of Space, Doctor and Add games")
                        font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.smaller)
                        color: Appearance.colors.colSubtext
                    }
                }
                StyledText {
                    text: "4.1 GB"
                    font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.small)
                    color: Appearance.colors.colOnLayer1
                }
            }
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

        Heading { text: Translation.tr("Privacy") }
        GameToggle {
            glyph: "visibility"
            label: Translation.tr("Show the Hidden tab")
            on: root.library.showHidden
            onClicked: root.library.setShowHidden(!root.library.showHidden)
        }
        GameToggle {
            glyph: "visibility_off"
            label: Translation.tr("Keep hidden games from AI agents")
            on: root.library.agentPrivacy
            onClicked: root.library.setAgentPrivacy(!root.library.agentPrivacy)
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
