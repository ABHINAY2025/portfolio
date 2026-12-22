"""Pack the Blender renders for the site.

python scripts/pack_footer.py <plate.png | 'strip*.png'> <truck_dir>

Writes assets/footer/landscape-{2400,1400}.webp, assets/footer/truck.webp (all
frames, tightly cropped, in one sheet) and src/data/footer-truck.json, whose
frames are [sheetX, sheetY, w, h, sceneX, sceneY] in pixels of a `w`-wide scene.
"""
import glob, json, os, sys
import numpy as np
from PIL import Image

plate, frames_dir = sys.argv[1:3]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(root, 'assets', 'footer')
os.makedirs(out, exist_ok=True)



def load_plate(pattern):
    """one full render, or a glob of FOOTER_STRIP renders cross-faded over their overlap"""
    files = sorted(glob.glob(pattern))
    if len(files) == 1:
        return Image.open(files[0]).convert('RGBA')
    n, total, weight = len(files), 0, 0
    for i, f in enumerate(files):
        a = np.asarray(Image.open(f).convert('RGBA')).astype(np.float32)
        a[..., :3] *= a[..., 3:] / 255
        w = a.shape[1]
        u, half = (np.arange(w) + .5) / w, .008  # just inside the .01 overlap
        k = np.ones(w, np.float32)
        if i:
            k *= np.clip((u - i / n + half) / (2 * half), 0, 1)
        if i < n - 1:
            k *= np.clip(((i + 1) / n + half - u) / (2 * half), 0, 1)
        total, weight = total + a * k[None, :, None], weight + k
    assert np.allclose(weight, 1, atol=1e-3), 'strips do not cover the plate'
    total[..., :3] /= np.maximum(total[..., 3:] / 255, 1e-4)
    return Image.fromarray(np.clip(total + .5, 0, 255).astype(np.uint8), 'RGBA')


im = load_plate(plate)
for w in (2400, 1400):
    r = im if w == im.width else im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    r.save(os.path.join(out, f'landscape-{w}.webp'), quality=84, alpha_quality=90, method=6)

SHADOW = np.array([92, 26, 6], np.float32)  # warm shadow rather than flat black
FLOOR = 26.0  # faint ambient occlusion that would reveal the render region's edge

crops = []
for f in sorted(glob.glob(os.path.join(frames_dir, '*.png'))):
    a = np.asarray(Image.open(f).convert('RGBA')).astype(np.float32)
    size = a.shape[1], a.shape[0]
    alpha = np.clip((a[..., 3] - FLOOR) / (255 - FLOOR), 0, 1)
    a[..., :3] += SHADOW * (1 - alpha[..., None])
    a[..., 3] = alpha * 255
    ys, xs = np.nonzero(a[..., 3] > 2)
    if not len(ys):
        continue
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    c = Image.fromarray(np.clip(a[y0:y1, x0:x1], 0, 255).astype(np.uint8), 'RGBA')
    crops.append((int(os.path.basename(f)[:4]), c, int(x0), int(y0)))

W, pad = 4096, 2
place, x, y, row = {}, 0, 0, 0
for i, c, *_ in sorted(crops, key=lambda t: -t[1].height):
    if x + c.width > W:
        x, y, row = 0, y + row + pad, 0
    place[i] = (x, y)
    x += c.width + pad
    row = max(row, c.height)
sheet = Image.new('RGBA', (W, y + row))
table = []
for i, c, sx, sy in crops:
    sheet.paste(c, place[i])
    table.append([*place[i], c.width, c.height, sx, sy])
print('sheet', sheet.size, 'frames', len(table), 'first/last', crops[0][0], crops[-1][0])
assert sheet.height <= 4096, 'sheet too tall for mobile GPUs: render the truck at a lower scale'
sheet.save(os.path.join(out, 'truck.webp'), quality=80, alpha_quality=85, method=4)
with open(os.path.join(root, 'src', 'data', 'footer-truck.json'), 'w') as fh:
    json.dump({'w': size[0], 'h': size[1], 'fps': 30, 'frames': table}, fh, separators=(',', ':'))
for f in os.listdir(out):
    print(f, os.path.getsize(os.path.join(out, f)) // 1024, 'KB')
