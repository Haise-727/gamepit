import QtQuick

ListView {
    id: root
    // where a scroll asked for by key or controller is heading
    property real scrollTargetY: 0
    onMovementEnded: scrollTargetY = contentY
    boundsBehavior: Flickable.StopAtBounds
    flickDeceleration: 10000
    maximumFlickVelocity: 3500
    Behavior on contentY { enabled: !root.moving; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
}
