"""Remember which premium (MTX / store / promotional) items your account owns, from a real save.
usage: python tools/mark_owned.py <game.db> [--all-building]
Reads a COPY of the save (never writes to it) and writes local/owned.json, which the editor uses to tag premium skins and building
sets as "owned". Use a save the game has loaded since your last edits: the game drops premium skins you do not own when it loads a
save. --all-building: you own every building set (e.g. gifted), so none is shown as unowned.
local/ is git-ignored on purpose: the file describes your account."""
import os, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from pathlib import Path
from dune_editor import ownership, savefile


def main(path, all_building):
    t = Path(tempfile.mkdtemp()); (t / 'a').mkdir(); shutil.copy2(path, t / 'a' / 'game.db')
    s = savefile.Save(t / 'a' / 'game.db', t / 'b')
    try: d = ownership.snapshot(s.conn, all_building)
    finally: s.close(); shutil.rmtree(t, ignore_errors=True)
    print(f"{len(d['skins'])} premium skins/swatches recorded as owned; building sets: " + ('all owned' if d['building'] == 'all' else f"{len(d['building'])} premium sets recorded") + f" -> {ownership.LOCAL}")


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: raise SystemExit(__doc__)
    main(a[0], '--all-building' in a)
