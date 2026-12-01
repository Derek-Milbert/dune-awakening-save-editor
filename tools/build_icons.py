"""Convert the game's icon textures to small WebP images for the editor UI (web/icons/<texture name>.webp).

1. Extract the icon textures with retoc (Unreal IoStore -> legacy .uasset/.uexp):
       retoc to-legacy --no-shaders --no-script-objects -f "Textures/Icons/" <Paks> <raw icons dir>
2. python tools/build_icons.py <raw icons dir> [--max 128] [--all] [--force]
   Only the icons that the catalogues in data/*.json refer to (key "i") are converted, unless --all is given;
   icons that already exist are skipped unless --force.
   Needs Pillow (pip install pillow): it decodes the block-compressed (BC7/BC4/DXT) pixel data.

A cooked Texture2D export ends in FTexturePlatformData: SizeX, SizeY, packed flags, the pixel format as an FString
("PF_BC7"), FirstMipToSerialize, NumMips and then the mips. These icon textures keep their mips inline, so mip 0 is the
data that follows the three dwords after the format string; its size follows from the format and the dimensions."""
import json, os, re, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'web', 'icons')
# pixel format -> (Pillow decoder, block bytes) ; None block = uncompressed 4 bytes/pixel
FORMATS = {'PF_BC7': ('bcn', 7, 16, 'RGBA'), 'PF_DXT5': ('bcn', 3, 16, 'RGBA'), 'PF_DXT1': ('bcn', 1, 8, 'RGBA'),
           'PF_BC4': ('bcn', 4, 8, 'L'), 'PF_BC5': ('bcn', 5, 16, 'RGB'), 'PF_B8G8R8A8': ('raw', 'BGRA', 0, 'RGBA')}


def decode(path):
    """-> PIL.Image of mip 0, or raises ValueError"""
    from PIL import Image
    x = open(path, 'rb').read()
    m = re.search(rb'PF_\w+\x00', x)
    if not m: raise ValueError('no pixel format')
    fmt = m.group()[:-1].decode()
    if fmt not in FORMATS: raise ValueError('unsupported ' + fmt)
    sx, sy, _ = struct.unpack_from('<iiI', x, m.start() - 16)
    kind, arg, block, mode = FORMATS[fmt]
    off = m.end() + 12                                       # FirstMipToSerialize, NumMips, then mip 0 begins
    size = sx * sy * 4 if kind == 'raw' else ((sx + 3) // 4) * ((sy + 3) // 4) * block
    if not (0 < sx <= 8192 and 0 < sy <= 8192) or off + size > len(x): raise ValueError('bad size')
    data = x[off:off + size]
    if kind == 'raw': return Image.frombytes(mode, (sx, sy), data, 'raw', arg)
    img = Image.frombytes(mode, (sx, sy), data, 'bcn', arg)
    if mode == 'L': img = img.convert('RGBA')
    elif mode == 'RGB': img = img.convert('RGBA')
    return img


def wanted_names():
    names = set()
    for f in os.listdir(os.path.join(ROOT, 'data')):
        if not f.endswith('.json'): continue
        d = json.load(open(os.path.join(ROOT, 'data', f), encoding='utf-8'))
        stack = [d]
        while stack:
            o = stack.pop()
            if isinstance(o, dict):
                if isinstance(o.get('i'), str): names.add(o['i'])
                stack += [v for v in o.values() if isinstance(v, (dict, list))]
            elif isinstance(o, list): stack += [v for v in o if isinstance(v, (dict, list))]
    return names


def main(raw, mx=128, everything=False, force=False):
    from PIL import Image
    files = {}
    for dp, _, fs in os.walk(raw):
        for f in fs:
            if f.endswith('.uexp'): files.setdefault(f[:-5], os.path.join(dp, f))
    want = set(files) if everything else wanted_names()
    os.makedirs(OUT, exist_ok=True)
    done = missing = failed = 0
    for name in sorted(want):
        if name not in files: missing += 1; continue
        if not force and os.path.exists(os.path.join(OUT, name + '.webp')): continue
        try:
            img = decode(files[name])
            bbox = img.getchannel('A').getbbox() if img.mode == 'RGBA' else None
            if bbox: img = img.crop(bbox)                    # drop the transparent margin so icons fill their tile
            img.thumbnail((mx, mx), Image.LANCZOS)
            img.save(os.path.join(OUT, name + '.webp'), 'WEBP', quality=82, method=6)
            done += 1
        except (ValueError, struct.error) as e:
            failed += 1; print('skip', name, e)
    total = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print(f'{done} icons written to web/icons ({total / 1e6:.1f} MB); {missing} referenced but not in the extracted textures; {failed} failed')


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: raise SystemExit(__doc__)
    mx = 128
    if '--max' in a: i = a.index('--max'); mx = int(a[i + 1]); del a[i:i + 2]
    everything = '--all' in a
    if everything: a.remove('--all')
    force = '--force' in a
    if force: a.remove('--force')
    main(a[0], mx, everything, force)
