# gamepit

A library of the games you choose, on Arch Linux. Steam games start through
Steam; Windows games outside Steam run with Proton, sandboxed. Nothing appears
in the library until you add it.

It is a command line program. With [Ashura](https://github.com/Haise-727/ashura),
`install.sh` also puts a Games page in its menu (`gamepit ashura` does the same
by hand). With Ashura there is also a library window, listed as Games in your
apps, and a Games tab in the left sidebar. Ashura carries gamepit as the
`gamepit/` submodule.

## Install

    ./install.sh

## Use

    gamepit folder add /path/to/games   # where your Windows games are
    gamepit candidates                  # what could be added
    gamepit add ID                      # or: gamepit add /path/to/game.exe
    gamepit browse                      # pick a .exe in a file window
    gamepit run ID                      # --hud for the performance overlay
    gamepit check ID                    # try it without changing game files
    gamepit cover ID                    # choose a cover picture
    gamepit rename ID "New name"
    gamepit covers                      # fetch missing art (searches the Steam store by name)
    gamepit set ID proton GE-Proton9-1  # also: hud, sandbox, favourite, args, exe
    gamepit stop ID
    gamepit app                         # the library window (needs Ashura)
    gamepit steam                       # open Steam itself
    gamepit remove ID                   # takes it off the list, deletes nothing

Adding a game copies that game's own settings and saves from your Windows user
folder, once, and never over newer files. Other programs' folders are left
alone. It finds them by name, so it can miss one. `--no-import` skips this.

For Steam games, Steam Cloud normally does this already.

## Saves

Each system keeps its own saves after that first copy. To share one copy, see
[CROSS-SAVES.md](CROSS-SAVES.md).

## Limits

- The games drive must be owned by your Linux user, or some games cannot write.
- Windows must shut down fully (Fast Startup off).
- The sandbox hides your home and other drives from a game. The network stays
  on. It is not a defence against a determined attack.
- Games with kernel anti-cheat will not run. Some others will not either.
