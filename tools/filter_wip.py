"""Remove clearly unfinished / test / placeholder entries from the catalogues in data/ and write what was removed to
data/removed_wip.json (so it can be reviewed, and so the editor's cleanup option knows what to look for in a save).
usage: python tools/filter_wip.py [--protect-save <game.db> ...]

An entry is "WIP" when its in-game display name is developer text instead of a title: it starts with PH_ / XX / ZZ_, ends
with NAME, or contains NOTUSED, WIP, REMOVE or "Not in use". (NA_ names are NOT treated as WIP on their own: the game
grants some sets whose name text is simply missing.)
--protect-save   a real save: anything that save already holds (unlocked skins, learned building sets, inventory items,
                 known recipes) is never removed, because the game itself put it there. Give it a save from before you
                 edited anything, plus your current one."""
import json, os, re, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')
WIP = re.compile(r'^(PH_|XX|ZZ_)|NOT ?USED|\bWIP\b|REMOVE|Not in use|\bNAME$|^PH ', re.I)
# 'NA_<something>' items are unfinished too, but only when no real save holds them (see --protect-save)
NA = re.compile(r'^NA_', re.I)


def held_by_saves(paths):
    sys.path.insert(0, ROOT)
    from pathlib import Path
    from dune_editor import savefile, editors
    held = {'skins': set(), 'building': set(), 'items': set(), 'recipes': set()}
    for p in paths:
        t = Path(tempfile.mkdtemp()); (t / 'a').mkdir(); shutil.copy2(p, t / 'a' / 'game.db')
        s = savefile.Save(t / 'a' / 'game.db', t / 'b')
        try:
            held['skins'] |= set(editors.get_customization(s.conn)); held['building'] |= set(editors.get_building(s.conn)['sets'])
            held['recipes'] |= {r['id'] for r in editors.get_recipes(s.conn)}
            held['items'] |= {i['template'] for g in editors.get_inventory(s.conn) for i in g['items']}
        finally: s.close(); shutil.rmtree(t, ignore_errors=True)
    return held


def is_wip(ident, name):
    return bool(WIP.search(name or '') or WIP.search(ident) or NA.search(name or ''))


def main(protect=()):
    held = held_by_saves(protect) if protect else {k: set() for k in ('skins', 'building', 'items', 'recipes')}
    items = json.load(open(os.path.join(D, 'items.json'), encoding='utf-8'))
    cust = json.load(open(os.path.join(D, 'customization.json'), encoding='utf-8'))
    bld = json.load(open(os.path.join(D, 'building.json'), encoding='utf-8'))
    rec = json.load(open(os.path.join(D, 'recipes.json'), encoding='utf-8'))
    removed = {'items': {}, 'skins': {}, 'building': {}, 'recipes': {}}; kept_protected = {'items': {}, 'skins': {}, 'building': {}, 'recipes': {}}

    def decide(kind, ident, name, extra=''):
        if not is_wip(ident, name): return False
        if ident in held[kind]: kept_protected[kind][ident] = name; return False
        removed[kind][ident] = name + extra; return True

    items = {k: v for k, v in items.items() if not decide('items', k, v['n'], f" [{v['c']}]")}
    cust = [e for e in cust if not decide('skins', e['id'], e['name'], f" [{e['kind']}]")]
    bld['sets'] = {k: v for k, v in bld['sets'].items() if not decide('building', k, v['name'])}
    rec = [r for r in rec if not decide('recipes', r['id'], r['name'])]
    json.dump(items, open(os.path.join(D, 'items.json'), 'w', encoding='utf-8'), separators=(',', ':'), sort_keys=True)
    json.dump(cust, open(os.path.join(D, 'customization.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    json.dump(bld, open(os.path.join(D, 'building.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    json.dump(rec, open(os.path.join(D, 'recipes.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({'removed': removed, 'kept_because_a_save_holds_them': kept_protected}, open(os.path.join(D, 'removed_wip.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    print('removed:', {k: len(v) for k, v in removed.items()}, '| kept (held by a save):', {k: len(v) for k, v in kept_protected.items()})


if __name__ == '__main__':
    a = sys.argv[1:]; protect = []
    while '--protect-save' in a:
        i = a.index('--protect-save'); protect.append(a[i + 1]); del a[i:i + 2]
    main(protect)
