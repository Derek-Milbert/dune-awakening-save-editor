"""Dump the game's string tables (ST_Localization_*.uexp, extracted with retoc) to {key: text} JSON files.
    retoc to-legacy --no-shaders --no-script-objects -f "Dune/Localization/" <Paks> <out>
usage: python tools/dump_localization.py <dir containing ST_Localization_*.uexp> <output dir>
A string table is a flat run of FStrings, key then text, so the pairs are recovered with the same FString scanner the
building catalogue uses."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_building_data import read_fstrings, find  # noqa: E402

KEY = re.compile(r'^[A-Za-z0-9_]+/[A-Za-z0-9_.\-]+$')


def main(src, out):
    os.makedirs(out, exist_ok=True)
    for dp, _, fs in os.walk(src):
        for f in sorted(fs):
            if not (f.startswith('ST_Localization_') and f.endswith('.uexp')): continue
            strings = read_fstrings(open(os.path.join(dp, f), 'rb').read()); table = {}
            for k, v in zip(strings, strings[1:]):
                if KEY.match(k) and k not in table: table[k] = v
            name = f[:-5]
            json.dump(table, open(os.path.join(out, name + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            print(f'{name}: {len(table)} strings')


if __name__ == '__main__':
    if len(sys.argv) < 3: raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
