"""Re-index the game's content after a game update: extracts the data tables and icon textures from the game's Paks with retoc,
rebuilds every catalogue in data/ and the icon images in web/icons/, and flags what is new since the previous version.

usage: python tools/update_game_data.py --retoc <retoc.exe> --paks <...\\DuneSandbox\\Content\\Paks> --work <scratch dir>
           [--previous <dir with the previous data/*.json>] [--old-save <game.db> --new-save <game.db>] [--build N] [--date YYYY-MM-DD]
           [--protect-save <game.db> ...] [--skip-extract]

--previous   a copy of data/ from before the update (e.g. `git show HEAD:data/items.json` into a folder); entries that are not in it
             get "new": 1. Without it nothing is flagged.
--old-save / --new-save   two saves from before / after the update; trait ("keystone") ids that only the new save has are flagged
             new (the game adds them to the save's specialization table when it first loads the save).
--protect-save   a real save whose entries must never be removed by the WIP filter (repeatable; see tools/filter_wip.py)
--skip-extract   reuse the files already in --work (re-run the builders only).
Needs Pillow (pip install pillow) for the icons. data/skills.json is not rebuilt here (it is derived from a save: see
tools/build_skills_data.py)."""
import json, os, subprocess, sys, shutil, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
FILTERS = ['Systems/Items/', 'Customization/', 'Systems/Building/Data/', 'Systems/Currency/', 'Systems/Specialization/',
           'Systems/TechKnowledge/', 'Dune/Localization/', 'Systems/Crafting/']


def run(*cmd):
    print('>', ' '.join(str(c) for c in cmd)[:200], flush=True)
    subprocess.run([str(c) for c in cmd], check=True)


def new_traits(old_save, new_save):
    sys.path.insert(0, ROOT)
    import sqlite3
    from pathlib import Path
    from dune_editor import savefile

    def traits(path):
        raw = savefile.read_db(Path(path)); tmp = tempfile.mkdtemp(); f = os.path.join(tmp, 'x.sqlite'); open(f, 'wb').write(raw)
        c = sqlite3.connect(f); out = [r[0] for r in c.execute('select name from specialization_keystones_map')]; c.close(); shutil.rmtree(tmp, ignore_errors=True)
        return out
    old = set(traits(old_save))
    return [n for n in traits(new_save) if n not in old]


def main(a):
    opt = lambda k: a[a.index(k) + 1] if k in a else None
    retoc, paks, work = opt('--retoc'), opt('--paks'), opt('--work')
    if not (retoc and paks and work): raise SystemExit(__doc__)
    prev = opt('--previous')
    x, loc, raw = os.path.join(work, 'x'), os.path.join(work, 'loc'), os.path.join(work, 'icons_raw')
    content = os.path.join(x, 'DuneSandbox', 'Content', 'Dune')
    if '--skip-extract' not in a:
        for f in FILTERS: run(retoc, 'to-legacy', '--no-shaders', '--no-script-objects', '-f', f, paks, x)
        run(retoc, 'to-legacy', '--no-shaders', '--no-script-objects', '-f', 'Textures/Icons/', paks, raw)
    run(PY, os.path.join(HERE, 'dump_localization.py'), os.path.join(content, 'Localization'), loc)
    items = [PY, os.path.join(HERE, 'build_item_data.py'), os.path.join(content, 'Systems', 'Items', 'BaseItems'), os.path.join(loc, 'ST_Localization_Items.json')]
    run(*items, *(['--previous', os.path.join(prev, 'items.json')] if prev else []))
    run(PY, os.path.join(HERE, 'build_building_data.py'), os.path.join(content, 'Systems', 'Building', 'Data'), os.path.join(content, 'Localization'))
    run(PY, os.path.join(HERE, 'build_customization_data.py'), x, os.path.join(loc, 'ST_Localization_Items.json'))
    run(PY, os.path.join(HERE, 'build_keystone_data.py'), content, loc)
    run(PY, os.path.join(HERE, 'build_recipe_data.py'), os.path.join(content, 'Systems'), *(['--previous', os.path.join(prev, 'recipes.json')] if prev else []))
    wip = [PY, os.path.join(HERE, 'filter_wip.py')]
    for i, x in enumerate(a):
        if x == '--protect-save': wip += ['--protect-save', a[i + 1]]
    run(*wip)                                   # drop unfinished / placeholder entries (never ones a real save holds)
    enrich = [PY, os.path.join(HERE, 'enrich_catalogues.py')]
    if prev: enrich += ['--previous', prev]
    if opt('--old-save'): enrich += ['--old-save', opt('--old-save')]
    for k in ('--build', '--date'):
        if opt(k): enrich += [k, opt(k)]
    run(*enrich)
    if opt('--old-save') and opt('--new-save'):
        meta_path = os.path.join(ROOT, 'data', 'meta.json'); meta = json.load(open(meta_path, encoding='utf-8'))
        meta['new_traits'] = new_traits(opt('--old-save'), opt('--new-save')); meta.setdefault('new', {})['traits'] = len(meta['new_traits'])
        json.dump(meta, open(meta_path, 'w', encoding='utf-8'), indent=1)
        print(len(meta['new_traits']), 'new specialization traits')
    run(PY, os.path.join(HERE, 'build_icons.py'), raw, '--max', '128')


if __name__ == '__main__':
    main(sys.argv[1:])
