#!/usr/bin/env python3
"""Cuts the two small icon fonts the window carries out of Material Symbols
Rounded (Apache 2.0, github.com/google/material-design-icons). Run it again
after using a new icon; it needs fontTools.

    python3 make-icons.py "MaterialSymbolsRounded[FILL,GRAD,opsz,wght].ttf"
"""
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ICONS = """add apps block bolt build check_circle close content_copy create_new_folder delete
delete_forever deployed_code description download edit error expand_less expand_more favorite folder
folder_open folder_special hard_drive health_and_safety history image install_desktop keyboard
manage_search notes open_in_new palette panorama play_arrow play_circle refresh restart_alt search
settings shield sort speed sports_esports stop sync sync_disabled terminal title trophy tune tv undo
visibility visibility_off warning""".split()

OUT = Path(__file__).resolve().parent.parent / "fonts"


def cut(source, filled, family, file):
    font = instancer.instantiateVariableFont(TTFont(source), {"FILL": filled, "GRAD": 0, "opsz": 24, "wght": 400})
    names = set(font.getGlyphOrder())
    missing = [icon for icon in ICONS if icon not in names]
    if missing:
        sys.exit("not in this font: " + " ".join(missing))
    options = subset.Options()
    options.layout_closure = False
    options.layout_features = ["*"]
    options.glyph_names = True
    options.name_IDs = ["*"]
    cutter = subset.Subsetter(options)
    # the letters an icon's name is spelled with, and the icons themselves
    cutter.populate(text="".join(sorted(set("".join(ICONS)))), glyphs=ICONS)
    cutter.subset(font)
    for record in font["name"].names:
        if record.nameID in (1, 16):
            record.string = family
        elif record.nameID == 4:
            record.string = family
        elif record.nameID == 6:
            record.string = family.replace(" ", "")
    OUT.mkdir(exist_ok=True)
    font.save(OUT / file)
    print(f"{file}: {(OUT / file).stat().st_size // 1024} KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    cut(sys.argv[1], 0, "gamepit Icons", "icons.ttf")
    cut(sys.argv[1], 1, "gamepit Icons Filled", "icons-filled.ttf")
