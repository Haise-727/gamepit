# gamepit

A library of the games you choose, on Arch Linux. Steam games start through
Steam. Windows games outside Steam run with Proton, inside a sandbox. Nothing
appears in the library until you add it.

It is a command line program. With [Ashura](https://github.com/Haise-727/ashura)
it also has a window, a tab in the left sidebar and a Games page in the menu.
Ashura carries gamepit as the `gamepit/` submodule.

## Install

    ./install.sh

## The window (Ashura)

Open it with Super+Shift+G, from your apps, or with `gamepit app`.

* The chosen game's banner is across the top, with your covers below it.
* A Steam game shows how many achievements you have. Press the trophy button for
  the list, with the ones you unlocked first.
* Filters for favourites, played, EXE, Steam and hidden games.
* Options for each game: performance overlay, game mode, sandbox, frame limit,
  Proton version, launch options and more.
* Add games by picking a `.exe`, running a setup file, or watching a folder.
* Appearance changes the cover size, the banner height, the text size, the
  fonts and the icon beside the title. Changes show at once.
* The Space page shows what takes up room, clears folders no game uses, and
  fetches or removes Proton versions.
* Couch mode fills the screen and works with a controller. Start turns it on
  and off, A plays, B goes back, Y marks a favourite, and the shoulder buttons
  change the filter.
* Anything that deletes asks you to hold the button down. Let go and the bar
  drains back.

Keys: arrows move, Enter plays, Ctrl+F searches, Ctrl+O opens the options,
Ctrl+T opens the achievements, Ctrl+N adds games, Ctrl+, opens Appearance, F11
turns couch mode on and off.

## Commands

    gamepit folder add /path/to/games   # where your Windows games are
    gamepit found                       # what could be added
    gamepit add ID                      # or: gamepit add /path/to/game.exe
    gamepit browse                      # pick a .exe in a file window
    gamepit install setup.exe           # run a setup program, then add the game
    gamepit run ID                      # --hud for the performance overlay
    gamepit stop ID
    gamepit check ID                    # try it without changing game files
    gamepit achievements ID             # what you have unlocked in a Steam game

    gamepit set ID fps 60               # also: hud, sandbox, gamemode, favourite,
                                        # hidden, proton, args, env, verbs, exe
    gamepit tool ID program             # run a patch or settings tool for a game
    gamepit tool ID winecfg             # Wine's own settings for that game

    gamepit rename ID "New name"
    gamepit cover ID                    # choose a cover, or --banner
    gamepit refresh                     # fetch missing art, descriptions, sizes
                                        # (a new game is looked up by itself)

    gamepit space                       # what takes up room
    gamepit proton check                # is there a newer GE-Proton
    gamepit proton install

    gamepit share ID on                 # one copy of the saves for both systems
    gamepit remove ID                   # takes it off the list
    gamepit app                         # the window
    gamepit steam                       # open Steam itself

Covers, banners and descriptions come from the Steam store, which is searched
with the game's name, and then with the name written inside its `.exe`. A
program's own icon is used when there is nothing else. Renaming a game looks it
up again.

Achievements are read from the files Steam keeps on your computer, so there is
no sign-in or key. Only their pictures come from Steam's servers. If a game shows
no count, start it once from Steam.

## Disk space

Adding a game does not copy it. It stays where it is. Each game outside Steam
gets a small Windows folder under `~/Games/prefixes`, usually a few hundred MB,
for its settings and saves. `gamepit install` shows your first games folder to
the setup program as drive G:. Install there to keep the game on that drive.

`gamepit remove` never touches the game's files. With `--delete-files` it also
deletes the Windows folder, after copying your saves to
`~/.local/state/gamepit/backups`.

## Saves

Adding a game copies that game's own settings and saves from your Windows user
folder, once, and never over newer files. Other programs' folders are left
alone. It finds them by name, so it can miss one. `--no-import` skips this.

After that each system keeps its own saves. To use one copy on both, see
[CROSS-SAVES.md](CROSS-SAVES.md). Steam Cloud already does this for most Steam
games.

## Limits

* There is no sign-in to Epic Games, GOG or Amazon Games, so gamepit cannot list
  or download what you own there. You can still add such a game: run its setup
  file with `gamepit install` (GOG offers offline ones), or add the `.exe` of an
  installed copy, if it starts without the store's own program.
* Steam games earn achievements and use Steam Cloud as usual, because Steam
  runs them. Games outside Steam get no store achievements and no online backup
  of saves.
* Couch mode has not been tried with a real controller yet. Buttons are numbered
  as on an Xbox pad.
* The games drive must be owned by your Linux user, or some games cannot write.
* Windows must shut down fully (Fast Startup off).
* The sandbox hides your home and other drives from a game. The network stays
  on. It is not a defence against a determined attack.
* Games with kernel anticheat will not run. Some others will not either.
