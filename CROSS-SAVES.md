# Sharing saves between Windows and Linux

Steam Cloud games already do this; skip them. So do games that save inside
their own folder on the shared drive. The rest save under your Windows user
folder, and this moves that folder to the shared drive so both systems use it.

You need: a drive both systems mount (NTFS), owned by your Linux user, and Fast
Startup turned off in Windows.

## 1. Find the save folder (on Windows)

Play once, save, then look in `%APPDATA%`, `%LOCALAPPDATA%`,
`%USERPROFILE%\AppData\LocalLow`, `Documents`, `Saved Games` and
`C:\Users\Public\Documents`. [PCGamingWiki](https://www.pcgamingwiki.com) lists
the folder for most games. Back it up before going on.

## 2. Tell gamepit

In `~/.config/gamepit/games.json` set `"store"` to a folder on the shared drive
and `"windows_home"` to your Windows user folder as Linux sees it. Then add the
folder to the game's `"saves"` list as `ROOT:PATH`:

    "saves": ["AppData:Sekiro"]

ROOT is `AppData`, `LocalAppData`, `LocalLow`, `Documents`, `SavedGames` or
`PublicDocuments`. Set `"cross_save": true` at the top level if you want the
folders of newly added games found and listed for you. That is a guess from
file names, so check it.

## 3. Link both sides

    gamepit saves import       # copy the Windows saves to the store
    gamepit windows-script     # write link-saves.bat into the store

Boot Windows, close the game, run `link-saves.bat` from the store once. The old
folder is kept as `<name>.before-sync`. The Linux side links itself the next
time you start the game.

## 4. Test it

Save on one system, load on the other, then the reverse.

## Undo

Windows: delete the link (the folder with the arrow icon; this does not delete
the shared files) and rename `<name>.before-sync` back.
Linux: remove the game's `"saves"` list and delete the link in
`~/Games/prefixes/<id>/drive_c/users/`.

For Steam games without Steam Cloud, the Linux folder is under
`~/.local/share/Steam/steamapps/compatdata/<appid>/pfx/drive_c/users/steamuser`
and has to be linked by hand with `ln -s`.
