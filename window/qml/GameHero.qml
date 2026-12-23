import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Gamepit
import "kit"

// The chosen game across the top: title, what it is, and the buttons for it.
Item {
    id: root
    property var game: null
    required property var library
    property bool large: false // the couch view
    property bool compact: false // a short banner has no room for the description
    signal optionsRequested
    signal achievementsRequested
    readonly property alias playButton: playButton

    function line(parts) { return parts.filter(x => x).join("  ·  "); }
    readonly property string facts: line([game?.year, game?.developer, (game?.genres ?? []).join(", ")])
    readonly property string mine: !game ? "" : line([
        library.playTime(game.seconds),
        game.last > 0 ? Translation.tr("last on %1").arg(library.date(game.last)) : "",
        // the couch view has no button for them, so it says them here
        large && game.achievements
            ? Translation.tr("%1 of %2 achievements").arg(game.achievements.done).arg(game.achievements.total) : "",
        library.sizeText(game.size)])

    // the words settle into place when another game is chosen
    readonly property string gameId: game?.id ?? ""
    onGameIdChanged: settle.restart()
    ParallelAnimation {
        id: settle
        NumberAnimation { target: words; property: "opacity"; from: 0; to: 1; duration: 220 }
        NumberAnimation { target: shift; property: "y"; from: 10; to: 0; duration: 280; easing.type: Easing.OutCubic }
    }

    ColumnLayout {
        id: words
        anchors { left: parent.left; bottom: parent.bottom; margins: root.large ? 48 : 20; bottomMargin: root.large ? 16 : 12 }
        width: Math.min(parent.width - anchors.margins * 2, root.large ? 900 : 660)
        spacing: root.large ? 10 : 6
        transform: Translate { id: shift }
        visible: root.game !== null

        StyledText {
            Layout.fillWidth: true
            text: root.game?.name ?? ""
            elide: Text.ElideRight
            maximumLineCount: 2
            wrapMode: Text.Wrap
            font {
                family: Appearance.font.family.title
                // follows the chosen text size, as the rest of the window does
                pixelSize: Math.round((root.large ? 48 : 32) * Appearance.font.pixelSize.huge / 22)
                weight: Font.DemiBold
            }
            color: Appearance.colors.colOnLayer0
        }
        StyledText {
            Layout.fillWidth: true
            visible: text !== ""
            text: root.facts
            elide: Text.ElideRight
            font.pixelSize: root.large ? Appearance.font.pixelSize.larger : Appearance.font.pixelSize.small
            color: Appearance.colors.colOnLayer1
        }
        StyledText {
            Layout.fillWidth: true
            visible: text !== "" && Config.options.games.about && !root.compact
            text: root.game?.about ?? ""
            wrapMode: Text.Wrap
            maximumLineCount: root.large ? 3 : 2
            elide: Text.ElideRight
            font.pixelSize: root.large ? Appearance.font.pixelSize.normal : Appearance.font.pixelSize.small
            color: Appearance.colors.colSubtext
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            StyledText {
                Layout.maximumWidth: words.width - (root.game?.steam ? 80 : 0)
                text: root.mine
                elide: Text.ElideRight
                font.pixelSize: root.large ? Appearance.font.pixelSize.normal : Appearance.font.pixelSize.small
                color: Appearance.colors.colOnLayer1
            }
            CustomIcon {
                Layout.leftMargin: 6
                Layout.preferredWidth: 15
                Layout.preferredHeight: 15
                width: 15
                height: 15
                visible: !!root.game?.steam
                source: "steam-symbolic"
                colorize: true
                color: Appearance.colors.colOnLayer1
            }
            StyledText {
                visible: !!root.game?.steam
                text: "Steam"
                font.pixelSize: root.large ? Appearance.font.pixelSize.normal : Appearance.font.pixelSize.small
                color: Appearance.colors.colOnLayer1
            }
            Item { Layout.fillWidth: true }
        }
        RowLayout {
            Layout.topMargin: 6
            spacing: 10
            RippleButton {
                id: playButton
                implicitWidth: root.large ? 200 : 140
                implicitHeight: root.large ? 56 : 44
                buttonRadius: height / 2
                enabled: !!root.game && !root.game.missing
                readonly property bool running: root.game?.running ?? false
                readonly property bool starting: root.library.preparing(root.game)
                colBackground: running ? Appearance.colors.colSecondaryContainer : Appearance.colors.colPrimary
                colBackgroundHover: running ? Appearance.colors.colSecondaryContainerHover : Appearance.colors.colPrimaryHover
                colRipple: running ? Appearance.colors.colSecondaryContainerActive : Appearance.colors.colPrimaryActive
                onClicked: running ? root.library.run(["stop", root.game.id]) : root.library.play(root.game)
                contentItem: Item {
                    RowLayout {
                        anchors.centerIn: parent
                        spacing: 6
                        MaterialSymbol {
                            text: playButton.starting ? "close" : playButton.running ? "stop" : "play_arrow"
                            fill: 1
                            iconSize: root.large ? 30 : 24
                            color: playButton.running ? Appearance.colors.colOnSecondaryContainer : Appearance.colors.colOnPrimary
                        }
                        StyledText {
                            text: playButton.starting ? Translation.tr("Cancel")
                                : playButton.running ? Translation.tr("Stop") : Translation.tr("Play")
                            font.pixelSize: root.large ? Appearance.font.pixelSize.larger : Appearance.font.pixelSize.normal
                            color: playButton.running ? Appearance.colors.colOnSecondaryContainer : Appearance.colors.colOnPrimary
                        }
                    }
                }
            }
            RippleButton {
                padStop: !root.large // the sofa view has its own buttons for it
                implicitWidth: playButton.implicitHeight
                implicitHeight: playButton.implicitHeight
                buttonRadius: height / 2
                colBackground: Appearance.m3colors.m3surfaceContainerHigh
                onClicked: root.library.change(["set", root.game.id, "favourite", String(!root.game.favourite)])
                contentItem: MaterialSymbol {
                    horizontalAlignment: Text.AlignHCenter
                    text: "favorite"
                    fill: root.game?.favourite ? 1 : 0
                    iconSize: 22
                    color: root.game?.favourite ? Appearance.colors.colPrimary : Appearance.colors.colOnLayer2
                }
                StyledToolTip { text: Translation.tr("Favourite") }
            }
            RippleButton {
                visible: !root.large
                implicitWidth: playButton.implicitHeight
                implicitHeight: playButton.implicitHeight
                buttonRadius: height / 2
                colBackground: Appearance.m3colors.m3surfaceContainerHigh
                onClicked: root.optionsRequested()
                contentItem: MaterialSymbol {
                    horizontalAlignment: Text.AlignHCenter
                    text: "tune"
                    iconSize: 22
                    color: Appearance.colors.colOnLayer2
                }
                StyledToolTip { text: Translation.tr("Options (Ctrl+O)") }
            }
            RippleButton {
                visible: !root.large && !!root.game?.achievements
                implicitWidth: trophy.implicitWidth + 30
                implicitHeight: playButton.implicitHeight
                buttonRadius: height / 2
                colBackground: Appearance.m3colors.m3surfaceContainerHigh
                onClicked: root.achievementsRequested()
                contentItem: Item {
                    RowLayout {
                        id: trophy
                        anchors.centerIn: parent
                        spacing: 6
                        MaterialSymbol {
                            text: "trophy"
                            iconSize: 20
                            fill: root.game?.achievements && root.game.achievements.done === root.game.achievements.total ? 1 : 0
                            color: Appearance.colors.colOnLayer2
                        }
                        StyledText {
                            text: `${root.game?.achievements?.done ?? 0} / ${root.game?.achievements?.total ?? 0}`
                            color: Appearance.colors.colOnLayer2
                        }
                    }
                }
                StyledToolTip { text: Translation.tr("Achievements (Ctrl+T)") }
            }
            ColumnLayout {
                visible: root.library.status(root.game) !== ""
                Layout.leftMargin: 6
                spacing: 4
                StyledText {
                    text: root.library.status(root.game)
                    color: root.game?.missing ? Appearance.colors.colError : Appearance.colors.colOnLayer1
                }
                StyledIndeterminateProgressBar {
                    Layout.preferredWidth: 180
                    visible: root.game?.phase === "setup" || root.game?.phase === "starting"
                }
            }
            RippleButtonWithIcon {
                visible: !!root.game?.asking
                implicitHeight: 36
                materialIcon: "open_in_new"
                mainText: Translation.tr("Show Steam")
                onClicked: root.library.run(["steam"])
            }
        }
        RowLayout { // why it did not start last time
            readonly property var problem: root.game && !root.game.running ? root.game.problem : null
            visible: !!problem
            Layout.fillWidth: true
            spacing: 8
            MaterialSymbol { text: "error"; iconSize: 18; color: Appearance.colors.colError }
            StyledText {
                Layout.maximumWidth: words.width - 140
                text: parent.problem ? `${parent.problem.why} ${parent.problem.hint}`.trim() : ""
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
                color: Appearance.colors.colError
                font.pixelSize: Appearance.font.pixelSize.smaller
            }
            RippleButtonWithIcon {
                visible: !!parent.problem?.log
                implicitHeight: 30
                materialIcon: "description"
                mainText: Translation.tr("Log")
                onClicked: Shell.execDetached(["xdg-open", parent.problem.log])
            }
            Item { Layout.fillWidth: true }
        }
    }
}
