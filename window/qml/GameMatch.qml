pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// Choosing which page of the Steam store a game takes its pictures and facts
// from, when the one found by its name is wrong or none was.
Item {
    id: root
    required property var library
    property var game: null
    property bool shown: false
    readonly property var found: library.matches

    function open(which) {
        root.game = which;
        root.shown = true;
        words.text = which.name;
        root.library.search(which.name);
    }
    function close() { root.shown = false; }
    function take(appid) {
        root.library.change(["match", root.game.id, appid]);
        root.close();
    }

    visible: opacity > 0
    enabled: shown
    opacity: shown ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 160 } }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0, 0, 0, 0.55)
        MouseArea { anchors.fill: parent; onClicked: root.close() }
    }
    Rectangle {
        anchors.centerIn: parent
        width: Math.min(560, parent.width - 48)
        height: Math.min(600, parent.height - 48)
        radius: Appearance.rounding.normal
        color: Appearance.m3colors.m3surfaceContainerHigh
        MouseArea { anchors.fill: parent }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 20
            spacing: 10

            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: Translation.tr("Store page of %1").arg(root.game?.name ?? "")
                font.pixelSize: Appearance.font.pixelSize.larger
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                MaterialTextField {
                    id: words
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Search the Steam store")
                    onAccepted: root.library.search(text)
                }
                RippleButtonWithIcon {
                    implicitHeight: 40
                    materialIcon: "search"
                    mainText: Translation.tr("Search")
                    onClicked: root.library.search(words.text)
                }
            }
            StyledIndeterminateProgressBar {
                Layout.fillWidth: true
                visible: root.shown && root.found === null
            }
            StyledText {
                Layout.fillWidth: true
                visible: !!root.found && root.found.rows.length === 0
                wrapMode: Text.Wrap
                color: Appearance.colors.colSubtext
                text: root.found?.failed ? Translation.tr("The store cannot be reached. Check the connection.")
                                         : Translation.tr("Nothing by that name. Try fewer words.")
            }
            StyledListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 4
                model: root.found?.rows ?? []
                delegate: RippleButton {
                    id: row
                    required property var modelData
                    width: ListView.view.width
                    implicitHeight: 56
                    toggled: root.game?.match === modelData.id
                    colBackground: Appearance.colors.colLayer2
                    colBackgroundHover: Appearance.colors.colLayer2Hover
                    onClicked: root.take(modelData.id)
                    contentItem: RowLayout {
                        spacing: 10
                        Image {
                            Layout.preferredWidth: 105
                            Layout.preferredHeight: 40
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            source: row.modelData.image
                        }
                        StyledText {
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                            text: row.modelData.name
                            color: row.toggled ? Appearance.colors.colOnPrimary : Appearance.colors.colOnLayer2
                        }
                    }
                }
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                DialogButton { buttonText: Translation.tr("No store page"); onClicked: root.take("none") }
                DialogButton { buttonText: Translation.tr("Find by name"); onClicked: root.take("auto") }
                DialogButton { buttonText: Translation.tr("Close"); onClicked: root.close() }
            }
        }
    }
}
