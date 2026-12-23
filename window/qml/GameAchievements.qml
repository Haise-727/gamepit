pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// The chosen Steam game's achievements, yours first. Slides in from the right.
Rectangle {
    id: root
    property var game: null
    required property var library
    property bool shown: false
    signal closed

    readonly property var mine: library.trophies && library.trophies.id === game?.id ? library.trophies : null
    // read again when it is opened, another game is chosen or one is unlocked
    readonly property string wanted: shown && game?.achievements ? `${game.id} ${game.achievements.done}` : ""
    onWantedChanged: if (wanted) library.loadTrophies(game.id)
    function closeByPad() { closed(); }

    // counted from where the list is heading, so quick presses are not lost
    function scroll(by) {
        const end = list.originY + Math.max(0, list.contentHeight - list.height);
        list.scrollTargetY = Math.max(list.originY, Math.min(list.scrollTargetY + by, end));
        list.contentY = list.scrollTargetY;
    }

    radius: Appearance.rounding.normal
    color: Appearance.m3colors.m3surfaceContainer

    MouseArea { anchors.fill: parent } // clicks stay here

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 4
                spacing: 0
                StyledText {
                    Layout.fillWidth: true
                    text: Translation.tr("Achievements")
                    font.pixelSize: Appearance.font.pixelSize.larger
                    color: Appearance.colors.colOnLayer0
                }
                StyledText {
                    text: root.mine ? Translation.tr("%1 of %2").arg(root.mine.done).arg(root.mine.total) : ""
                    font.pixelSize: Appearance.font.pixelSize.smaller
                    color: Appearance.colors.colSubtext
                }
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
        StyledProgressBar {
            Layout.fillWidth: true
            Layout.leftMargin: 4
            Layout.rightMargin: 4
            value: root.mine ? root.mine.done / root.mine.total : 0
        }
        StyledListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 10
            property bool padStop: true
            property bool padHere: false
            function padMove(way) {
                if (way !== "up" && way !== "down") return false;
                if (way === "up" ? atYBeginning : atYEnd) return false;
                root.scroll(way === "up" ? -160 : 160);
                return true;
            }
            boundsBehavior: Flickable.StopAtBounds
            model: root.mine?.list ?? []

            delegate: ColumnLayout {
                id: row
                required property var modelData
                required property int index
                width: ListView.view.width
                spacing: 8

                StyledText {
                    Layout.leftMargin: 4
                    visible: row.index === 0 || list.model[row.index - 1]?.done !== row.modelData.done
                    text: row.modelData.done ? Translation.tr("Unlocked") : Translation.tr("Still to get")
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: Appearance.colors.colPrimary
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    opacity: row.modelData.done ? 1 : 0.6

                    Rectangle { // Steam's picture, or a trophy while there is none
                        Layout.alignment: Qt.AlignTop
                        implicitWidth: 44
                        implicitHeight: 44
                        radius: Appearance.rounding.unsharpen
                        color: Appearance.m3colors.m3surfaceContainerHigh
                        MaterialSymbol {
                            anchors.centerIn: parent
                            visible: picture.status !== Image.Ready
                            text: "trophy"
                            iconSize: 22
                            color: Appearance.colors.colSubtext
                        }
                        Image {
                            id: picture
                            anchors.fill: parent
                            source: row.modelData.icon
                            sourceSize: Qt.size(88, 88)
                            asynchronous: true
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        StyledText {
                            Layout.fillWidth: true
                            text: row.modelData.name
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                            font.pixelSize: Appearance.font.pixelSize.small
                            color: Appearance.colors.colOnLayer1
                        }
                        StyledText {
                            Layout.fillWidth: true
                            visible: text !== ""
                            text: row.modelData.desc
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                            maximumLineCount: 3
                            elide: Text.ElideRight
                            font.pixelSize: Appearance.font.pixelSize.smaller
                            color: Appearance.colors.colSubtext
                        }
                        StyledText {
                            visible: row.modelData.when > 0
                            text: root.library.date(row.modelData.when)
                            font.pixelSize: Appearance.font.pixelSize.smallest
                            color: Appearance.colors.colSubtext
                        }
                    }
                }
            }
            footer: StyledText {
                width: ListView.view.width
                visible: (root.mine?.hidden ?? 0) > 0
                topPadding: 14
                leftPadding: 4
                wrapMode: Text.Wrap
                text: Translation.tr("%1 more are hidden until you unlock them").arg(root.mine?.hidden ?? 0)
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Appearance.colors.colSubtext
            }
        }
    }
}
