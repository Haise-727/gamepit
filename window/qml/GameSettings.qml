pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// What is set once and then left: how the window looks, the keys games get, and
// what this computer is missing.
Item {
    id: root
    required property var library
    property bool active: false
    property string section: "look" // look, remaps or doctor
    property string who: "all"      // whose keys the remaps show
    signal picked(string section)
    signal chose(string id)

    readonly property var sections: ["look", "remaps", "doctor"]
    function cycle(by) {
        picked(sections[(sections.indexOf(section) + by + sections.length) % sections.length]);
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 18
            StyledText {
                text: Translation.tr("Settings")
                font { family: Appearance.font.family.title; pixelSize: Appearance.font.pixelSize.title }
                color: Appearance.colors.colOnLayer0
            }
            ConfigSelectionArray {
                currentValue: root.section
                onSelected: value => root.picked(value)
                options: [
                    { displayName: Translation.tr("Appearance"), icon: "palette", value: "look" },
                    { displayName: root.library.remapping ? Translation.tr("Key remaps, on") : Translation.tr("Key remaps"),
                      icon: "keyboard", value: "remaps" },
                    { displayName: root.library.troubles > 0 ? Translation.tr("Doctor (%1)").arg(root.library.troubles)
                                                             : Translation.tr("Doctor"),
                      icon: "health_and_safety", value: "doctor" }
                ]
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            GameLook {
                anchors.fill: parent
                visible: root.section === "look"
                library: root.library
            }
            GameRemaps {
                anchors.fill: parent
                visible: root.section === "remaps"
                library: root.library
                active: root.active && root.section === "remaps"
                who: root.who
                onChose: id => root.chose(id)
            }
            GameDoctor {
                anchors.fill: parent
                visible: root.section === "doctor"
                library: root.library
                active: root.active && root.section === "doctor"
            }
        }
    }
}
