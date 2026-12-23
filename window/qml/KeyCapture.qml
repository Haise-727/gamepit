import QtQuick
import QtQuick.Layouts
import "kit"

// Choosing a key: press the button, then the key. The list beside it is for keys
// that cannot be pressed (broken ones, or ones this keyboard does not have).
RowLayout {
    id: root
    property var names: null // {names: [...], codes: {number: name}}
    property string value: ""
    property string placeholder: Translation.tr("Choose a key")
    property bool mouse: false // side buttons of a mouse count too
    spacing: 6

    function choose(name) { value = name; button.listening = false; }

    RippleButton {
        id: button
        property bool listening: false
        implicitWidth: 170
        implicitHeight: 40
        toggled: listening
        colBackground: Appearance.colors.colLayer2
        colBackgroundHover: Appearance.colors.colLayer2Hover
        onClicked: { listening = !listening; if (listening) forceActiveFocus(); }
        onActiveFocusChanged: if (!activeFocus) listening = false
        // nothing typed here is a shortcut
        Keys.onShortcutOverride: event => event.accepted = listening
        Keys.onPressed: event => {
            if (!listening) return;
            // what the system calls a key is the kernel's number plus eight
            const name = root.names?.codes[event.nativeScanCode - 8];
            if (name) root.choose(name);
            event.accepted = true;
        }
        contentItem: StyledText {
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            text: button.listening ? Translation.tr("Press it now") : root.value || root.placeholder
            color: button.toggled ? Appearance.colors.colOnPrimary
                 : root.value ? Appearance.colors.colOnLayer2 : Appearance.colors.colSubtext
        }
        MouseArea {
            anchors.fill: parent
            enabled: root.mouse && button.listening
            acceptedButtons: Qt.MiddleButton | Qt.BackButton | Qt.ForwardButton
            onPressed: event => root.choose(event.button === Qt.BackButton ? "MOUSE4"
                : event.button === Qt.ForwardButton ? "MOUSE5" : "MOUSE3")
        }
    }
    StyledComboBox {
        Layout.fillWidth: false
        implicitWidth: 56
        model: root.names?.names ?? []
        currentIndex: (root.names?.names ?? []).indexOf(root.value)
        displayText: ""
        onActivated: index => root.choose(root.names.names[index])
        popup.width: 200
    }
}
