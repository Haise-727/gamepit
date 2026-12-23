pragma ComponentBehavior: Bound

import QtQuick
import "kit"

// The covers. The list is kept by id, so that filtering, sorting and searching
// move the covers around instead of redrawing them.
GridView {
    id: root
    required property var library
    property var shown: []   // games, in the order to show
    property string selected: ""
    signal picked(string id)
    signal stepped(int by)
    signal activated(var game)

    // the controller moves through the covers, and leaves at the left and top
    property bool padStop: true
    property bool padHere: false
    readonly property bool ownRing: true // the chosen cover is outlined already
    function padPress() { activated(root.library.byId[selected]); }
    function padSpot() { // the chosen cover
        return itemAtIndex(shown.findIndex(g => g.id === selected));
    }
    function padMove(way) {
        const at = shown.findIndex(g => g.id === selected);
        const column = at % columns;
        if (at < 0 || (way === "left" && column === 0) || (way === "up" && at < columns)) return false;
        const by = { left: -1, right: 1, up: -columns, down: columns }[way];
        if (way === "right" && column === columns - 1) return true;
        const last = shown.length - 1;
        // below a shorter last row, the last cover is the one under you
        if (at + by > last) { if (way === "down" && Math.floor(at / columns) < Math.floor(last / columns)) stepped(last - at); }
        else stepped(by);
        return true;
    }

    // a column is added once there is room for one of the chosen size
    readonly property int coverWidth: ({ small: 124, large: 204, huge: 262 })[Config.options.games.coverSize] ?? 160
    readonly property bool names: Config.options.games.names
    readonly property int nameHeight: names ? Appearance.font.pixelSize.small + 12 : 0
    readonly property int columns: Math.max(1, Math.floor(width / coverWidth))
    cellWidth: Math.floor(width / columns)
    // A cover grows by 3% under the mouse. The outline is set this far in, so
    // that it then still fits in its cell and the grid does not cut it off.
    readonly property int rim: Math.ceil(cellWidth * 0.023)
    readonly property int inset: rim + 5 // of the cover, inside the outline
    cellHeight: (cellWidth - inset * 2) * 1.5 + inset * 2 + nameHeight
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    model: GameModel { id: ids }

    function reveal(id) {
        const at = root.shown.findIndex(game => game.id === id);
        if (at >= 0) root.positionViewAtIndex(at, GridView.Contain);
    }
    onShownChanged: ids.sync(shown)
    Component.onCompleted: ids.sync(shown)

    populate: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 250 }
    }
    add: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 200 }
        NumberAnimation { property: "scale"; from: 0.92; to: 1; duration: 250; easing.type: Easing.OutCubic }
    }
    remove: Transition {
        NumberAnimation { property: "opacity"; to: 0; duration: 150 }
        NumberAnimation { property: "scale"; to: 0.92; duration: 150 }
    }
    displaced: Transition {
        NumberAnimation { properties: "x,y"; duration: 280; easing.type: Easing.OutCubic }
        // a cover caught half way in must not stay faded
        NumberAnimation { properties: "opacity,scale"; to: 1; duration: 150 }
    }
    move: displaced

    delegate: Item {
        id: cell
        required property string gameId
        readonly property var game: root.library.byId[gameId] ?? null
        readonly property bool chosen: root.selected === gameId
        width: root.cellWidth
        height: root.cellHeight

        Item {
            anchors.fill: parent
            scale: mouse.containsMouse ? 1.03 : 1
            Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }

            Rectangle { // the outline of the chosen one
                anchors.fill: parent
                anchors.margins: root.rim
                anchors.bottomMargin: root.rim + root.nameHeight
                radius: Appearance.rounding.normal
                color: "transparent"
                border.width: cell.chosen && root.padHere ? 4 : 3
                border.color: Appearance.colors.colPrimary
                opacity: cell.chosen ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 140 } }
            }
            GameCover {
                anchors.fill: parent
                anchors.margins: root.inset
                anchors.bottomMargin: root.inset + root.nameHeight
                game: cell.game
                named: !root.names
                Rectangle {
                    visible: root.library.status(cell.game) !== ""
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                    height: 26
                    color: cell.game?.missing ? Appearance.colors.colError : Appearance.colors.colPrimary
                    StyledText {
                        anchors.centerIn: parent
                        width: parent.width - 8
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: root.library.status(cell.game)
                        font.pixelSize: Appearance.font.pixelSize.smaller
                        color: cell.game?.missing ? Appearance.colors.colOnError : Appearance.colors.colOnPrimary
                    }
                }
            }
            StyledText {
                visible: root.names
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 7; rightMargin: 7 }
                height: root.nameHeight
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: cell.game?.name ?? ""
                color: cell.chosen ? Appearance.colors.colOnLayer0 : Appearance.colors.colSubtext
            }
        }
        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            acceptedButtons: Qt.LeftButton
            onClicked: root.picked(cell.gameId)
            onDoubleClicked: root.activated(cell.game)
        }
    }
}
