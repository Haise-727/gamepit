# gamepit

A library of the games you choose, on Linux. Steam games start through Steam.
Windows games outside Steam run with Proton, inside a sandbox. Nothing appears
in the library until you add it.

gamepit is two downloads:

* **gamepit** does the work. It is a command line program.
* **gamepit window** shows your library in a window. It reads everything from
  gamepit, so install that one too. It is written for any desktop.

## Install

Unpack each download and run the `install.sh` inside it. Each copies itself to
`~/.local/lib/gamepit`, so you can delete the download after.

    ./install.sh          # in the gamepit folder
    ./install.sh          # then the same in the gamepit-window folder

From a git clone, run `./install.sh` and `window/install.sh`. They use the clone
where it is, so `git pull` updates it.

On Arch Linux you can build one package with both in it instead. pacman then removes and
replaces it like any other:

    cd packaging/arch && makepkg -si

The installers ask your package manager for what is needed. They know pacman,
apt, dnf and zypper. Where there is no package for `umu-run` or PySide6, they
fetch it from its makers. `--no-packages` skips all of that, and `--remove`
takes gamepit off again. Your games, saves and settings stay.

Then check that everything is in place:

    gamepit doctor

It says what is missing and what to type. The window has the same list under
Settings, Doctor.

With [Ashura](https://github.com/Haise-727/ashura), which carries gamepit as the
`gamepit/` submodule, you also get a tab in the left sidebar and a Games page in
the menu, and the window takes the desktop's colours and fonts.

## The window

Open it from your apps, with `gamepit app`, or under Ashura with Super+Shift+G.

* The chosen game's banner is across the top, with your covers below it.
* A Steam game shows how many achievements you have. Press the trophy button for
  the list, with the ones you unlocked first.
* Filters for favourites, played, EXE and Steam games. Hidden games get a tab of their own only when
  you turn it on in Settings.
* Options for each game: performance overlay, game mode, sandbox, frame limit,
  Proton version, launch options and more.
* Add games by picking a `.exe`, running a setup file, or watching a folder.
* If a game got the wrong cover or description, pick the right store page from
  its options.
* Now playing, at the side, shows what is running and for how long, with a
  button to hold to stop it.
* The Space page shows what takes up room, clears folders no game uses, and
  fetches or removes Proton versions.
* Settings has three tabs. Appearance changes the colours, the cover size, the
  banner height, the size of the rows in lists, the text size, the fonts and the
  icon beside the title. Key remaps and macros are for games only, see
  Remapping below. Doctor checks what games need.
* A controller works everywhere in the window. A presses, B goes back or
  cancels a game that is starting, X opens a game's options, Y marks a
  favourite, the shoulder buttons change the filter (in Settings, the tab), and
  Start turns couch mode on and off. Couch mode fills the screen.
* Anything that deletes asks you to hold the button down. Let go and the bar
  drains back.

Keys: arrows move, Enter plays, start typing to search, Ctrl+O opens the options,
Ctrl+T opens the achievements, Ctrl+N adds games, Ctrl+, opens Settings, F11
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
    gamepit doctor                      # is everything a game needs here
    gamepit search NAME                 # store pages under that name
    gamepit match ID APPID              # take art and facts from that page
    gamepit app                         # the window (app settings, app add, ...)
    gamepit steam                       # open Steam itself

Covers, banners and descriptions come from the Steam store, which is searched
with the game's name, and then with the name written inside its `.exe`. A
program's own icon is used when there is nothing else. Renaming a game looks it
up again.

Achievements are read from the files Steam keeps on your computer, so there is
no sign-in or key. Only their pictures come from Steam's servers. If a game shows
no count, start it once from Steam.

## Remapping

gamepit can make one key type another, and play macros. It does this only while
a game has focus. Your desktop, browser and chat keep their normal keys. It is
off until you turn it on.

**Some online games ban remappers and macros.** Where gamepit finds anti cheat
files in a game's folder, it keeps only plain one key for one key remaps there.
Macros and repeats are turned off. It cannot find every kind of anti cheat, so
check the rules of the games you play. Use this at your own risk.

    gamepit remap set all CAPSLOCK ESC           # in every game
    gamepit remap set ID KPSLASH Q               # in one game
    gamepit remap game ID only                   # all, own, only or off
    gamepit remap macro ID MOUSE4 "E, wait 100, SHIFT+W 500"
    gamepit remap macro ID F "SPACE 30" --repeat hold     # or toggle
    gamepit remap on                             # off, status, show [ID]
    gamepit remap keys                           # the names of the keys

There is one profile for every game, and each game can have its own. A game's
profile says one of four things. `all`: the keys of every game. `own`: those,
and its own on top. `only`: its own and nothing else. `off`: no remapping. Its
own keys are what you set with its ID. In the window, the profiles are listed
under Settings, Key remaps.

A window counts as a game if gamepit started it, or Steam did. You can add to
that and take away with `gamepit remap include` and `gamepit remap exclude`.

gamepit asks Hyprland or X11 which window has focus. It is tested on Hyprland.
On GNOME and KDE under Wayland it has not been tried, so check that your keys
are normal again after you switch away from a game.

It reads the keyboard and makes a virtual one, so your user needs these rights:

    sudo usermod -aG input "$USER"
    echo 'KERNEL=="uinput", GROUP="input", MODE="0660"' |
        sudo tee /etc/udev/rules.d/99-gamepit-uinput.rules
    sudo udevadm control --reload && sudo udevadm trigger

Then log out and in. Know what this means: any program you run as yourself can
then read every key you press. Skip remapping if you do not want that.

## Sandbox

A Windows game outside Steam runs inside bubblewrap. It sees its own folder, its
Windows folder and its saves. It does not see the rest of your home folder, your
other drives or your keyboard, and it cannot type into your desktop.

To let one game into one more folder, choose it under the game's options, or
`gamepit access ID add FOLDER`. It can only read there unless you add `--write`.
Inside the game that folder is on drive `Z:` under the same path.

Some systems do not let ordinary programs make such a sandbox. `gamepit doctor`
says so when that is the case. Ubuntu limits it through AppArmor, and hardened
kernels can switch it off. If you cannot allow it, turn the sandbox off for a
game with `gamepit set ID sandbox false`. That game can then read your files.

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
* Controller buttons are numbered as on an Xbox pad.
* The window has been run on Arch Linux. Its installer has been tried on Debian
  and Fedora in containers, not on real machines.
* The games drive must be owned by your Linux user, or some games cannot write.
* Windows must shut down fully (Fast Startup off).
* The sandbox hides your home and other drives from a game. The network stays
  on. It is not a defence against a determined attack.
* Games with kernel anticheat will not run. Some others will not either.
