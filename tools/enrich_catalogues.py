"""Second pass over the catalogues after the build_*.py tools have run: adds descriptions and icons to building sets and
skins from items.json, and flags what is new since the previous game version.
usage: python tools/enrich_catalogues.py [--previous <dir holding the previous data/*.json>] [--old-save <game.db from before the update>] [--build N --date YYYY-MM-DD]
(--old-save: skins that save already holds are not flagged new even if the previous catalogue missed them)

* building.json: each set is the item of the same name in items.json (the "patent" you learn), which carries its icon and
  description; a set missing from the previous building.json is "new": 1.
* customization.json: skins and swatches have no icon of their own; a skin that has the same display name as an item
  (armor / cosmetic / weapon) borrows that item's icon. A skin missing from the previous file is "new": 1.
* meta.json: game build / date of the data and how many new entries each catalogue has (shown on the Overview)."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')


def load(path):
    return json.load(open(path, encoding='utf-8')) if os.path.exists(path) else None


def saved_skins(path):
    """customisation ids an (older) save already holds: those certainly existed before the update"""
    sys.path.insert(0, ROOT)
    import shutil, tempfile
    from pathlib import Path
    from dune_editor import savefile, editors
    t = Path(tempfile.mkdtemp()); (t / 'a').mkdir(); shutil.copy2(path, t / 'a' / 'game.db')
    s = savefile.Save(t / 'a' / 'game.db', t / 'b')
    try: return set(editors.get_customization(s.conn))
    finally: s.close(); shutil.rmtree(t, ignore_errors=True)


def main(prev_dir=None, build=None, date=None, old_save=None):
    items = load(os.path.join(D, 'items.json'))
    by_name = {}
    for it in items.values():
        if it.get('i') and it['c'] in ('armor', 'cosmetic', 'weapon') and not it.get('ph'): by_name.setdefault(it['n'].lower(), it['i'])
    prev = lambda f: load(os.path.join(prev_dir, f)) if prev_dir else None

    b = load(os.path.join(D, 'building.json')); pb = prev('building.json')
    for sid, s in b['sets'].items():
        it = items.get(sid)
        if it:
            if it.get('i'): s['i'] = it['i']
            if it.get('s') and not s.get('desc'): s['desc'] = it['s']
        if pb is not None and sid not in pb['sets']: s['new'] = 1
    json.dump(b, open(os.path.join(D, 'building.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)

    import re
    latest_pack = max((m for k in items for m in re.findall(r'B1C\d+', k)), default='')
    c = load(os.path.join(D, 'customization.json')); pc = {e['id'] for e in prev('customization.json') or []} | (saved_skins(old_save) if old_save else set())
    for e in c:
        icon = by_name.get(e['name'].lower())
        if icon: e['i'] = icon
        if prev_dir and e['id'] not in pc and (not e.get('pack') or e['pack'] >= latest_pack): e['new'] = 1   # skins of an older DLC pack were only missing from the old catalogue
    json.dump(c, open(os.path.join(D, 'customization.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)

    meta = load(os.path.join(D, 'meta.json')) or {}
    if build: meta['game_build'] = build
    if date: meta['updated'] = date
    recipes = load(os.path.join(D, 'recipes.json')) or []
    meta['new'] = {'items': sum('new' in v for v in items.values()), 'recipes': sum('new' in r for r in recipes),
                   'building': sum('new' in s for s in b['sets'].values()), 'skins': sum('new' in e for e in c),
                   'traits': len(meta.get('new_traits', [])) if 'new_traits' in meta else (meta.get('new') or {}).get('traits', 0)}
    json.dump(meta, open(os.path.join(D, 'meta.json'), 'w', encoding='utf-8'), indent=1)
    print('icons: building', sum('i' in s for s in b['sets'].values()), '/', len(b['sets']), '| skins', sum('i' in e for e in c), '/', len(c), '| new', meta['new'])


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = lambda k: a[a.index(k) + 1] if k in a else None
    main(opt('--previous'), opt('--build'), opt('--date'), opt('--old-save'))
