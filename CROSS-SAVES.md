# Sharing saves between Windows and Linux

Steam Cloud games already do this, so skip them. So do games that save inside
their own folder on the shared drive. The rest save under your Windows user
folder. This moves that folder to the shared drive so both systems use it.

You need a drive that both systems mount (NTFS), owned by your Linux user, and
Fast Startup turned off in Windows.

## Share a game

Play it once on Linux and save, so there is something to find.

In the window, open the game's options and choose **Share with Windows**. Or
run:

    gamepit share ID status                 # what each side has
    gamepit share ID on                     # or: on --keep linux (or windows)

If both systems have a save, you choose which one to keep. Every copy is put in
`~/.local/state/gamepit/backups` first.

The shared copy goes in a `_saves` folder inside your first games folder.

## Then, once, in Windows

Close the game and run `link-saves.bat` from the `_saves` folder. It points the
Windows save folder at the shared one. The old folder is kept as
`<name>.before-sync`.

## Test it

Save on one system, load on the other, then the reverse.

## Undo

Linux: **Stop sharing** in the window, or `gamepit share ID off`. Linux gets its
own copy again.

Windows: delete the link (the folder with the arrow icon, which does not delete
the shared files) and rename `<name>.before-sync` back.

## When gamepit cannot find the save

Look on Windows in `%APPDATA%`, `%LOCALAPPDATA%`,
`%USERPROFILE%\AppData\LocalLow`, `Documents`, `Saved Games` and
`C:\Users\Public\Documents`.
[PCGamingWiki](https://www.pcgamingwiki.com) lists the folder for most games.

In `~/.config/gamepit/games.json` set `"store"` to a folder on the shared drive
and `"windows_home"` to your Windows user folder as Linux sees it. Then add the
folder to the game's `"saves"` list as `ROOT:PATH`:

    "saves": ["AppData:Sekiro"]

ROOT is `AppData`, `LocalAppData`, `LocalLow`, `Documents`, `SavedGames` or
`PublicDocuments`. Then:

    gamepit saves import       # copy the Windows saves to the shared folder
    gamepit windows-script     # write link-saves.bat there

The Linux side links itself the next time you start the game. Set
`"cross_save": true` at the top level to have the folders of newly added games
found and listed for you. That is a guess from file names, so check it.

For Steam games without Steam Cloud, the Linux folder is under
`~/.local/share/Steam/steamapps/compatdata/<appid>/pfx/drive_c/users/steamuser`
and has to be linked by hand with `ln -s`.
