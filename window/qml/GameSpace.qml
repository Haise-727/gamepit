pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "kit"

// What takes up room, and the Proton versions.
Item {
    id: root
    required property var library
    property bool active: false
    readonly property var report: library.space
    readonly property var download: library.protonDownload
    readonly property bool downloading: (download.state === "downloading" || download.state === "unpacking")
        && Date.now() / 1000 - (download.at ?? 0) < 90
    readonly property var latest: library.protonLatest

    onActiveChanged: if (active) library.measure()
    // a finished download is another version to list
    onDownloadingChanged: if (!downloading && active) { library.measure(); library.protonLatest = null; }

    function again(args) { root.library.change(args, () => root.library.measure()); }
    function size(bytes) { return root.library.sizeText(bytes) || "0 MB"; }

    component Heading: StyledText {
        Layout.topMargin: 14
        font.pixelSize: Appearance.font.pixelSize.larger
        color: Appearance.colors.colOnLayer0
    }
    component Line: Rectangle {
        id: line
        property string title
        property string note
        property string amount
        default property alias extra: slot.data
        Layout.fillWidth: true
        implicitHeight: Appearance.box(52)
        radius: Appearance.rounding.small
        color: Appearance.colors.colLayer1
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: Appearance.box(14)
            anchors.rightMargin: 8
            spacing: 12
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                StyledText {
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    text: line.title
                    font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.small)
                    color: Appearance.colors.colOnLayer1
                }
                StyledText {
                    Layout.fillWidth: true
                    visible: text !== ""
                    elide: Text.ElideRight
                    text: line.note
                    font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.smaller)
                    color: Appearance.colors.colSubtext
                }
            }
            StyledText {
                text: line.amount
                font.pixelSize: Appearance.boxText(Appearance.font.pixelSize.small)
                color: Appearance.colors.colOnLayer1
            }
            RowLayout { id: slot; Layout.fillWidth: false }
        }
    }

    StyledFlickable {
        anchors.fill: parent
        anchors.margins: 16
        clip: true
        contentHeight: column.implicitHeight

        ColumnLayout {
            id: column
            width: parent.width
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                StyledText {
                    Layout.fillWidth: true
                    text: Translation.tr("Space")
                    font { family: Appearance.font.family.title; pixelSize: Appearance.font.pixelSize.title }
                    color: Appearance.colors.colOnLayer0
                }
                StyledText {
                    visible: !!root.report
                    text: Translation.tr("%1 free").arg(root.size(root.report?.free ?? 0))
                    color: Appearance.colors.colSubtext
                }
            }
            StyledIndeterminateProgressBar {
                Layout.fillWidth: true
                visible: !root.report
            }

            Heading { visible: !!root.report; text: Translation.tr("Games") }
            Repeater {
                model: root.report?.games ?? []
                delegate: Line {
                    id: gameLine
                    required property var modelData
                    title: modelData.name
                    note: modelData.steam ? Translation.tr("Installed and looked after by Steam")
                        : modelData.inside ? Translation.tr("Installed inside its Windows folder")
                        : modelData.prefix ? Translation.tr("Windows folder on Linux: %1. The game itself is not copied.").arg(root.size(modelData.prefix))
                        : Translation.tr("No Windows folder yet")
                    amount: root.library.sizeText(modelData.size)
                }
            }

            Heading { visible: (root.report?.leftovers.length ?? 0) > 0; text: Translation.tr("Left over") }
            Repeater {
                model: root.report?.leftovers ?? []
                delegate: Line {
                    id: stray
                    required property var modelData
                    title: modelData.name
                    note: Translation.tr("A Windows folder no game uses. Its saves are backed up first.")
                    amount: root.size(modelData.size)
                    HoldButton {
                        boxed: true
                        mainText: Translation.tr("Hold to delete")
                        onHeld: root.again(["leftover", stray.modelData.name])
                    }
                }
            }

            Heading { visible: !!root.report; text: "Proton" }
            Repeater {
                model: root.report?.protons ?? []
                delegate: Line {
                    id: version
                    required property var modelData
                    readonly property bool needed: modelData.newest || modelData.steam || modelData.games.length > 0
                    title: modelData.name
                    note: modelData.games.length > 0 ? Translation.tr("Used by %1").arg(modelData.games.join(", "))
                        : modelData.newest ? Translation.tr("Newest, used unless a game asks for another")
                        : modelData.steam ? Translation.tr("Steam is set to use it")
                        : Translation.tr("Nothing uses it")
                    amount: root.size(modelData.size)
                    HoldButton {
                        boxed: true
                        visible: !version.needed
                        mainText: Translation.tr("Hold to delete")
                        onHeld: root.again(["proton", "remove", version.modelData.name])
                    }
                }
            }
            Repeater {
                model: root.report?.shared ?? []
                delegate: Line {
                    required property var modelData
                    title: modelData.name
                    note: Translation.tr("Shared by every game")
                    amount: root.size(modelData.size)
                }
            }

            RowLayout {
                visible: !!root.report && !root.downloading
                Layout.topMargin: 6
                spacing: 10
                RippleButtonWithIcon {
                    implicitHeight: 38
                    materialIcon: "refresh"
                    mainText: Translation.tr("Look for a newer GE-Proton")
                    onClicked: root.library.checkProton()
                }
                RippleButtonWithIcon {
                    implicitHeight: 38
                    visible: !!root.latest && !root.latest.error && !root.latest.installed
                    materialIcon: "download"
                    mainText: Translation.tr("Get %1, %2").arg(root.latest?.name ?? "").arg(root.size(root.latest?.size ?? 0))
                    onClicked: root.library.run(["proton", "install"])
                }
                StyledText {
                    Layout.fillWidth: true
                    visible: text !== ""
                    elide: Text.ElideRight
                    color: Appearance.colors.colSubtext
                    text: root.latest?.error ? Translation.tr("Could not reach GitHub")
                        : root.latest?.installed ? Translation.tr("You have the newest one")
                        : root.download.state === "failed" ? Translation.tr("The download failed: %1").arg(root.download.why) : ""
                }
            }
            ColumnLayout {
                visible: root.downloading
                Layout.fillWidth: true
                Layout.topMargin: 6
                spacing: 4
                StyledText {
                    color: Appearance.colors.colOnLayer1
                    text: root.download.state === "unpacking" ? Translation.tr("Unpacking %1").arg(root.download.name)
                        : Translation.tr("Downloading %1: %2 of %3").arg(root.download.name)
                              .arg(root.size(root.download.done)).arg(root.size(root.download.total))
                }
                StyledProgressBar {
                    Layout.fillWidth: true
                    value: root.download.total ? root.download.done / root.download.total : 0
                }
            }
        }
    }
}
