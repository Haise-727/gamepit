pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// The library from the sofa: one game large, the others in a row, everything
// reachable with a controller or the arrow keys.
Rectangle {
    id: root
    required property var library
    property var games: []
    property var game: null
    property string filterName: ""
    property bool confirming: false // one more press stops the game
    signal picked(string id)
    signal activated

    color: Appearance.m3colors.m3background

    function follow() {
        const at = root.games.findIndex(g => g.id === root.game?.id);
        if (at >= 0) row.currentIndex = at;
    }
    onGamesChanged: { ids.sync(root.games); follow(); }
    onGameChanged: follow()

    MouseArea { anchors.fill: parent } // nothing behind is clicked
    GameModel { id: ids }
    GameBackdrop {
        anchors.fill: parent
        game: root.game
        shade: Appearance.m3colors.m3background
    }
    StyledText {
        anchors { left: parent.left; top: parent.top; margins: 48 }
        text: root.filterName
        font { family: Appearance.font.family.title; pixelSize: Appearance.font.pixelSize.title }
        color: Appearance.colors.colOnLayer0
    }
    GameHero {
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: row.top }
        library: root.library
        game: root.game
        large: true
    }
    ListView {
        id: row
        anchors { left: parent.left; right: parent.right; bottom: hints.top; bottomMargin: 12 }
        height: 270
        orientation: ListView.Horizontal
        model: ids
        boundsBehavior: Flickable.StopAtBounds
        leftMargin: 40
        rightMargin: 40
        highlightRangeMode: ListView.ApplyRange
        preferredHighlightBegin: 40
        preferredHighlightEnd: width * 0.6
        highlightMoveDuration: 260
        highlightMoveVelocity: -1
        displaced: Transition { NumberAnimation { properties: "x"; duration: 260; easing.type: Easing.OutCubic } }

        delegate: Item {
            id: cell
            required property string gameId
            readonly property bool chosen: root.game?.id === gameId
            width: 176
            height: row.height
            GameCover {
                anchors.centerIn: parent
                width: 156
                height: 234
                game: root.library.byId[cell.gameId] ?? null
                scale: cell.chosen ? 1.08 : 0.92
                opacity: cell.chosen ? 1 : 0.55
                Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: 220 } }
            }
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                width: cell.chosen ? 40 : 0
                height: 4
                radius: 2
                color: Appearance.colors.colPrimary
                Behavior on width { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.picked(cell.gameId)
                onDoubleClicked: { root.picked(cell.gameId); root.activated(); }
            }
        }
    }
    component Hint: RowLayout {
        id: hint
        property string key
        property string label
        spacing: 6
        Rectangle {
            implicitWidth: Math.max(24, keyText.implicitWidth + 10)
            implicitHeight: 24
            radius: 12
            color: Appearance.m3colors.m3surfaceContainerHighest
            StyledText {
                id: keyText
                anchors.centerIn: parent
                text: hint.key
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Appearance.colors.colOnLayer2
            }
        }
        StyledText { text: hint.label; color: Appearance.colors.colSubtext }
    }
    RowLayout {
        id: hints
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 20 }
        spacing: 24
        Hint {
            key: "A"
            label: root.library.preparing(root.game) ? Translation.tr("Cancel")
                 : root.confirming ? Translation.tr("Press again to stop")
                 : root.game?.running ? Translation.tr("Stop") : Translation.tr("Play")
        }
        Hint { key: "Y"; label: Translation.tr("Favourite") }
        Hint { key: "LB RB"; label: Translation.tr("Filter") }
        Hint { key: "B"; label: Translation.tr("Leave") }
    }
}
