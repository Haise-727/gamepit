pragma Singleton
import QtQuick
import Gamepit

// How you like the window. Kept in ~/.config/gamepit/window.json; a change made
// there by hand, or by another program, shows at once.
QtObject {
    id: root
    readonly property QtObject options: QtObject {
        readonly property QtObject games: QtObject {
            property string icon: Shell.setting("icon")
            property string coverSize: Shell.setting("coverSize")
            property string banner: Shell.setting("banner")
            property bool names: Shell.setting("names")
            property bool about: Shell.setting("about")
            property string textSize: Shell.setting("textSize")
            property string listSize: Shell.setting("listSize")
            property string font: Shell.setting("font")
            property string titleFont: Shell.setting("titleFont")
            property string order: Shell.setting("order")
            property string theme: Shell.setting("theme")
            onIconChanged: Shell.save("icon", icon)
            onCoverSizeChanged: Shell.save("coverSize", coverSize)
            onBannerChanged: Shell.save("banner", banner)
            onNamesChanged: Shell.save("names", names)
            onAboutChanged: Shell.save("about", about)
            onTextSizeChanged: Shell.save("textSize", textSize)
            onListSizeChanged: Shell.save("listSize", listSize)
            onFontChanged: Shell.save("font", font)
            onTitleFontChanged: Shell.save("titleFont", titleFont)
            onOrderChanged: Shell.save("order", order)
            onThemeChanged: Shell.save("theme", theme)
        }
    }
    readonly property Connections outside: Connections {
        target: Shell
        function onSettingChanged(key, value) { root.options.games[key] = value; }
    }
}
