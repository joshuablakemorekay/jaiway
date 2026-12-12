"""Build the two-page photo collage for the back of the printed chanting book.

    python scripts/build_chanting_collage.py            # print quality, 300 dpi
    python scripts/build_chanting_collage.py --dpi 100  # a quick preview
    python scripts/build_chanting_print.py              # then rebuild the book

Josh asked for it on 2026-12-05: every photo from the Photos folder as a
blended collage across a facing pair of pages straight after the last chant,
with the monk holding the bowl, his white background removed, standing in the
bottom-right corner. It writes collage-left.jpg and collage-right.jpg (whole
A4 pages) into the Collage folder, which build_chanting_print.py picks up.

The photos and the pages are kept OUTSIDE the repository, in the chanting
book's OneDrive folder, like the Parivāsa photo: they are people's photos,
not Jaiway artwork.

How it lays the photos out ("justified rows"): every photo keeps its own
shape, the photos in a row share one height, and each row fills the page
width, so nobody is cut out (Josh's rule after the first preview cropped
people away). Rows are made a little taller to close the gaps between them,
which takes at most a thin strip from each photo's sides (printed as a
warning above MAX_SIDE); if they come out too tall, a little is taken from
the BOTTOM of every photo (robes and floor, never heads). Each lower row is
painted over the bottom of the row above, never over its own heads. Edges are
feathered, so the photos melt into each other and into the cream page.
"""
import argparse
import os
import random
import sys
from collections import deque

import numpy as np
from PIL import Image, ImageChops, ImageFilter, ImageOps

FOLDER = os.path.join(os.path.expanduser('~'), 'OneDrive', 'Documents', 'Documents',
                      'SMOALD', 'Jaiway', 'Digital Chanting Book')
PHOTOS = os.path.join(FOLDER, 'Photos')
CUTOUT = os.path.join(FOLDER, 'Collage', 'Monk with bowl.png')
# The main monk of all, cut out of his photo with rembg (isnet-general-use model)
# on 2026-12-05; the photo itself is left out of the rows.
MAIN_CUTOUT = os.path.join(FOLDER, 'Collage', 'Main monk cut-out.png')
MAIN_PHOTO = '68E77843-0923-436B-9897-9F1A1DF70679.jpg'
# Left out of the collage at Josh's request (2026-12-05), to give the others
# more room: two monks under the autumn trees, and the framed portrait with
# the fan (the main monk again). The files stay in the Photos folder.
LEFT_OUT = {'IMG_1808.jpg', 'IMG_1824.jpg',
            # Taken out on 2026-12-11 (Josh). They stay in Photos because
            # build_monk_portraits.py still crops IMG_1725, IMG_1759 and
            # IMG_1779 for the monks page.
            'IMG_1725.jpg',     # chanting beside the yellow 170 fan
            'IMG_1801.jpg',     # meditating in the shrine room
            'IMG_1759.JPG',     # by the window with the red fan (also a monks-page portrait)
            'IMG_1779.JPG',     # hands together, yellow fan (also a monks-page portrait)
            # Replaced by "IMG_1805 replacement (screenshot 2026-12-11).png",
            # Josh's choice, knowing it is only 223 x 276 pixels.
            'IMG_1805.jpg'}
# The backdrop behind the main monk: the top of this photo of the shrine,
# above the three monks seated in front of it.
BACKDROP, BACKDROP_TOP = 'IMG_1711.JPG', 0.55
# Photos whose people sit near their left edge: they must never start a row, where the soft edge, or a cut-out
# figure standing beside the row, would hide that person.
NOT_FIRST = {'81117F8C-7160-4FB5-99FA-F8A7A1030670.PNG',   # sofa: laughing monk
             'A4498E0E-CBD9-468B-A72A-23E1AAE4D5B1.PNG',   # laughing by the window
             '2349B47B-5146-4E3C-92C4-2D4286A5A15C.PNG'}   # hooded, under the trees
# ...and the same for a row's end, where the page's soft outer edge would fade
# someone sitting at the photo's right edge. These are also painted last in
# their row, so the next photo along does not lie over that person.
NOT_LAST = {'IMG_1719.jpg'}                                # reading by the window
# Photos that must sit in the top row of the right page (Josh, 2026-12-05).
TOP_ROW = {'IMG_1829.JPG'}                                 # the temple steps and the fan
# Photos to print bigger: the layout puts them in the tallest row of their
# part of the page (Josh, 2026-12-11).
BIG = {'IMG_1719.jpg',                                     # reading by the window
       'IMG_1711.JPG'}                                     # three monks at the shrine
# BIG photos that also move to the right page, where the rows are taller.
RIGHT_PAGE = {'IMG_1719.jpg'}
# Pairs of photos that swap places in the running order, which decides the
# part of the page each lands in (Josh, 2026-12-11: the shrine photo takes the
# big place of the monk in yellow, who moves up among the small rows).
SWAPS = [('IMG_1711.JPG', 'IMG_1762.JPG')]
# Pairs of photos that swap their finished places on the page, after the
# layout is worked out (Josh, 2026-12-11: the monk reading by the window and
# the two monks with the woman behind, in the bottom row of the right page).
PLACE_SWAPS = [('IMG_1719.jpg', 'IMG_1931.jpg')]
# Photos with someone at their LEFT edge who must not be cut or faded (Josh,
# 2026-12-11): never first in a row, painted over their left neighbour, and
# any side trim comes off the right only.
KEEP_LEFT = {'IMG_1931.jpg',                               # the woman behind, top left
             '079A17D9-EC54-414B-AE80-C8446207CE85.PNG'}   # the monk by the temple sign
# Photos with a head right at their TOP edge: a narrow fade along the top, so
# the photo above does not show through the face (Josh, 2026-12-11).
KEEP_TOP = {'IMG_1762.JPG'}                                # the monk in yellow, centre
# The main monk is drawn a little smaller than the space the layout keeps for
# him (Josh, 2026-12-11), so every photo stays exactly where it was.
MAIN_LAYOUT_W, MAIN_DRAWN_W = 0.62, 0.57    # shares of the page width
# Photos redrawn on top once the rows are done (Josh, 2026-12-11).
REDRAW = {'IMG_1717.PNG': dict(grow_down=9, keep_top=True)}                # on the temple steps: show the sandals
# Moved from the left page to the right one (Josh, 2026-12-11). It keeps its
# place in the left page's layout, so nothing else there moves, but is not
# drawn there: the shrine backdrop shows in its spot instead.
HIDE = {'6E431919-17A8-44F5-BA1B-5C0989B8D7FC.PNG'}            # praying monk
# On the right page, inside the place of the photo with the certificate
# (Josh, 2026-12-11): that photo drawn a bit smaller at the right of its
# place, the praying monk (whole) in the room on its left, and a soft blur
# of the certificate photo filling the place underneath so there are no
# gaps. Boxes are (left, top, width, height) in mm on the page.
SHRINK_PLACE = 'IMG_1785.jpg'
PLACE_ON_RIGHT = [('IMG_1785.jpg', (90, 64.5, 73, 50)),
                  ('6E431919-17A8-44F5-BA1B-5C0989B8D7FC.PNG', (62, 62.5, 30.4, 54))]
# Below this many mm from the top of the page the shrine backdrop behind the
# main monk is a soft blurred mirror of itself, so the strip under his hem
# (with the top of a seated monk's head in it) is gone (Josh, 2026-12-11).
BACKDROP_END_MM = 126
# A different photo drawn in a photo's place, the layout left exactly as it
# was (Josh, 2026-12-12, the row of three in the middle of the right page):
# the 170-fan screenshot moves into the place of the monk praying in the
# shrine room, the Wat Mahathat house fills the fan's old place, and the
# golden Buddha by the temple sign takes the place of the monk meditating in
# the shrine room. Each new photo is cropped to fill its place.
SUBSTITUTE = {'IMG_1802.jpg': 'IMG_1805 replacement (screenshot 2026-12-11).png',
              'IMG_1805 replacement (screenshot 2026-12-11).png': 'IMG_1514.jpeg',
              'IMG_1803.jpg': 'IMG_1958.JPG'}
# Photos only ever drawn in another photo's place, never laid out themselves.
ONLY_SUBSTITUTE = {'IMG_1514.jpeg', 'IMG_1958.JPG'}
# The left edge of a photo's place moved this many mm to the right, and its
# left neighbour made that much wider (Josh, 2026-12-12: the tree and the red
# sign come off the left of the golden Buddha, and more of the house shows).
# The photo keeps its size and the rest of it stays where it was.
MOVE_LEFT_EDGE = {'IMG_1803.jpg': 20}


class Aspect(float):
    """A photo's width / height, carrying the photo's file name along."""
    def __new__(cls, value, name):
        a = super().__new__(cls, value)
        a.name = name
        return a
OUT_DIR = os.path.join(FOLDER, 'Collage')

_args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
_args.add_argument('--dpi', type=int, default=300)
DPI = _args.parse_args().dpi

MM = DPI / 25.4
PAGE_W, PAGE_H = round(210 * MM), round(297 * MM)
# Nearly full pages: small margins, a wider one at the spine so nothing
# disappears into the binding.
TOP, OUTER, BOTTOM, INNER = 9 * MM, 8 * MM, 9 * MM, 15 * MM
BG = (250, 244, 232)
OVERLAP = 5.0 * MM          # how far each photo spills into its neighbours
FEATHER = 5.0 * MM          # width of the soft edge
MAX_SIDE = 0.07             # most we will trim from EACH side to close a gap
MAX_BOTTOM = 0.12           # most we will ever trim from a photo's bottom
SEED_TRIES = 150

random.seed(7)


def load(path):
    return ImageOps.exif_transpose(Image.open(path)).convert('RGB')


def feather_mask(w, h, f):
    f = max(1, min(round(f), w // 4, h // 4))
    m = Image.new('L', (w, h), 0)
    m.paste(255, (f, f, w - f, h - f))
    return m.filter(ImageFilter.GaussianBlur(f / 1.5))


def pad_mirror(im, top, left):
    """Grow a photo by `top` and `left` pixels, filling the new strips with a
    blurred mirror of the photo's own edge."""
    out = Image.new('RGB', (im.width + left, im.height + top))
    out.paste(im, (left, top))
    if top:
        band = im.crop((0, 0, im.width, top)).transpose(Image.FLIP_TOP_BOTTOM)
        out.paste(band, (left, 0))
    if left:
        band = out.crop((left, 0, left + left, out.height)).transpose(Image.FLIP_LEFT_RIGHT)
        out.paste(band, (0, 0))
    blurred = out.filter(ImageFilter.GaussianBlur(max(top, left) / 3))
    keep = Image.new('L', out.size, 0)
    keep.paste(255, (left, top, out.width, out.height))
    keep = keep.filter(ImageFilter.GaussianBlur(max(top, left) / 6))
    return Image.composite(out, blurred, keep)


def partition(aspects, k):
    """Split a sequence into k consecutive rows with sums as even as possible."""
    n = len(aspects)
    pre = [0]
    for a in aspects:
        pre.append(pre[-1] + a)
    target = pre[-1] / k
    INF = float('inf')
    dp = [[INF] * (n + 1) for _ in range(k + 1)]
    cut = [[0] * (n + 1) for _ in range(k + 1)]
    dp[0][0] = 0
    for r in range(1, k + 1):
        for j in range(r, n + 1):
            for i in range(r - 1, j):
                if dp[r - 1][i] == INF:
                    continue
                c = dp[r - 1][i] + (pre[j] - pre[i] - target) ** 2
                if c < dp[r][j]:
                    dp[r][j], cut[r][j] = c, i
    rows, j = [], n
    for r in range(k, 0, -1):
        i = cut[r][j]
        rows.append(list(range(i, j)))
        j = i
    return rows[::-1]


def plan(aspects, W, H, k=None):
    """Best (order, rows, natural height) for a region, trying many orders.
    k, if given, is the number of rows to use."""
    idx = list(range(len(aspects)))
    best = None
    for t in range(SEED_TRIES):
        order = idx[:] if t == 0 else random.sample(idx, len(idx))
        a = [aspects[i] for i in order]
        for kk in ([k] if k else range(2, len(a) // 2 + 1)):
            rows = partition(a, kk)
            if any(len(r) < 2 or len(r) > 6 for r in rows):
                continue
            if any(getattr(a[r[0]], 'name', '') in NOT_FIRST or
                   getattr(a[r[-1]], 'name', '') in NOT_LAST or
                   getattr(a[r[0]], 'name', '') in KEEP_LEFT for r in rows):
                continue
            if any(getattr(a[i], 'name', '') in TOP_ROW for r in rows[1:] for i in r):
                continue
            heights = [W / sum(a[i] for i in r) for r in rows]
            if max(heights) / min(heights) > 1.6:
                continue
            T = sum(heights)
            # Prefer just-too-tall (tiny bottom trim) over leaving gaps.
            if T >= H:
                trim = 1 - H / T
                if trim > MAX_BOTTOM:
                    continue
                score = trim
            else:
                score = (1 - T / H) * 3   # gaps cost side trims, so weigh them heavily
            # A BIG photo in anything shorter than the tallest row costs a lot.
            score += 0.15 * sum(1 - heights[n] / max(heights) for n, r in enumerate(rows)
                         for i in r if getattr(a[i], 'name', '') in BIG)
            if best is None or score < best[0]:
                best = (score, [[order[i] for i in r] for r in rows], heights, T)
    return best


def render(page, files, aspects, x0, y0, W, H, k=None, cover=None):
    score, rows, heights, T = plan(aspects, W, H, k)
    names = lambda i: os.path.basename(files[i])
    for a, b in PLACE_SWAPS:
        at = {names(i): (r, c) for r, row in enumerate(rows) for c, i in enumerate(row)}
        if a in at and b in at:
            (ra, ca), (rb, cb) = at[a], at[b]
            rows[ra][ca], rows[rb][cb] = rows[rb][cb], rows[ra][ca]
    heights = [W / sum(aspects[i] for i in r) for r in rows]
    T = sum(heights)
    s = min(1.0, H / T)                    # share of each photo's height kept
    # Any spare height is shared out by making every row a little taller
    # (photos grow and lose a sliver from each side), instead of leaving gaps.
    spare = max(0.0, H - T)
    pitches = [h * s for h in heights]
    if spare:
        pitches = [p + spare * p / sum(pitches) for p in pitches]
    tiles, y = [], y0
    for rn, (r, h, p) in enumerate(zip(rows, heights, pitches)):
        x = x0
        for cn, i in enumerate(r):
            w = aspects[i] * h
            tiles.append((rn, cn, i, x, y, w, h * s, p))
            x += w
        y += p
    cut = {}   # tile index -> pixels taken off its left by MOVE_LEFT_EDGE
    for n, t in enumerate(tiles):
        d = MOVE_LEFT_EDGE.get(os.path.basename(files[t[2]]), 0) * MM
        if d and t[1] > 0:
            cut[t[2]] = round(d)
            tiles[n] = t[:3] + (t[3] + d, t[4], t[5] - d) + t[6:]
            m = n - 1   # its left neighbour, the tile just before it
            tiles[m] = tiles[m][:5] + (tiles[m][5] + d,) + tiles[m][6:]
    for r, h in zip(rows, heights):
        print('   ', round(h / MM), 'mm:', ', '.join(os.path.basename(files[i])[:12] for i in r))
    print(f'  rows={[len(r) for r in rows]} bottom-trim={100 * (1 - s):.1f}% spare={spare / MM:.1f}mm')
    worst = 0
    # Paint top row first, so each lower row lies over the robes at the bottom
    # of the row above, never over the heads at the top of its own photos.
    for rn, cn, i, x, y, w, ch, p in sorted(tiles, key=lambda t: (t[0], os.path.basename(files[t[2]]) in NOT_LAST | KEEP_LEFT, t[1] % 2)):
        name = os.path.basename(files[i])
        im = load(os.path.join(PHOTOS, SUBSTITUTE[name]) if name in SUBSTITUTE else files[i])
        im = im.crop((0, 0, im.width, round(im.height * s)))      # bottom trim only
        dw, dh = round(w + 2 * OVERLAP), round(p + 2 * OVERLAP)
        c = cut.get(i, 0)
        sc = max((dw + c) / im.width, dh / im.height)   # its size before the cut
        im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
        side = (im.width - dw - c) / 2 / im.width
        worst = max(worst, side)
        if side > MAX_SIDE:
            print(f'    ! {os.path.basename(files[i])} loses {100 * side:.1f}% each side')
        name = os.path.basename(files[i])
        # A face right at the top (or left) edge would sit in the soft fade.
        # So the photo is drawn a fade's width further in, and the strip it
        # leaves is filled with a blurred mirror of its own edge: the normal
        # soft fade then falls on that strip, never on the face, and there is
        # no hard line anywhere (Josh, 2026-12-11).
        pt = round(FEATHER * 1.2) if name in KEEP_TOP | KEEP_LEFT else 0
        pl = round(FEATHER * 1.2) if name in KEEP_LEFT else 0
        ox = 0 if name in KEEP_LEFT else (im.width - dw - c) // 2 + c
        im = im.crop((ox, 0, ox + dw - pl, dh - pt))               # keep the top
        if pt or pl:
            im = pad_mirror(im, pt, pl)
        mask = feather_mask(dw, dh, FEATHER)
        if name == SHRINK_PLACE:
            im = im.filter(ImageFilter.GaussianBlur(FEATHER))
        if name not in HIDE:
            at = (round(x - OVERLAP), round(y - OVERLAP))
            page.paste(im, at, mask)
            if cover is not None:   # how much of each spot the photos cover
                box = (*at, at[0] + dw, at[1] + dh)
                cover.paste(ImageChops.lighter(cover.crop(box), mask), box)
        PLACES[name] = (files[i], x, y, w, p)
    print(f'  most trimmed from one side of any photo: {100 * worst:.1f}%')
    return rows


PLACES = {}   # photo name -> (file, x, y, width, height) where render() put it


def mirror_below(im, h):
    """Make a photo h pixels tall by mirroring its own bottom edge, blurred,
    into the extra strip, so a soft fade there never shows a hard line."""
    if im.height >= h:
        return im
    band = im.crop((0, 2 * im.height - h, im.width, im.height)).transpose(Image.FLIP_TOP_BOTTOM)
    tall = Image.new('RGB', (im.width, h))
    tall.paste(im, (0, 0))
    tall.paste(band.filter(ImageFilter.GaussianBlur(FEATHER / 4)), (0, im.height))
    return tall


def soft_extend(im, n, down):
    """Grow a picture n pixels downwards (or to the right) with a blurred
    mirror of its own edge, joined by a soft seam."""
    w, h = im.size
    if down:
        n = min(n, h)
        band = im.crop((0, h - n, w, h)).transpose(Image.FLIP_TOP_BOTTOM)
        out = Image.new('RGB', (w, h + n)); out.paste(im, (0, 0)); out.paste(band, (0, h))
        seam = Image.new('L', out.size, 0); seam.paste(255, (0, h, w, h + n))
    else:
        n = min(n, w)
        band = im.crop((w - n, 0, w, h)).transpose(Image.FLIP_LEFT_RIGHT)
        out = Image.new('RGB', (w + n, h)); out.paste(im, (0, 0)); out.paste(band, (w, 0))
        seam = Image.new('L', out.size, 0); seam.paste(255, (w, 0, w + n, h))
    seam = seam.filter(ImageFilter.GaussianBlur(FEATHER / 2))
    return Image.composite(out.filter(ImageFilter.GaussianBlur(FEATHER)), out, seam)


def place(page, f, x, y, w, h):
    """Draw a whole photo, sharpened a touch, with its soft edge, so that it
    fills the box (x, y, w, h) in pixels plus the usual overlap round it."""
    im = load(f)
    dw, dh = round(w + 2 * OVERLAP), round(h + 2 * OVERLAP)
    sc = max(dw / im.width, dh / im.height)
    im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
    ox, oy = (im.width - dw) // 2, (im.height - dh) // 2
    im = im.crop((ox, oy, ox + dw, oy + dh))
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    page.paste(im, (round(x - OVERLAP), round(y - OVERLAP)), feather_mask(dw, dh, FEATHER))


def redraw(page, name, grow_down=0, keep_top=False):
    """Draw a photo again over its own place, now that the rows are done,
    its place made grow_down mm taller to show more of its bottom. With
    keep_top the top half is left as first drawn (the scale is the same, so
    it lines up) and only the bottom changes."""
    f, x, y, w, p = PLACES[name]
    im = load(f)
    dh = round(p + grow_down * MM + 2 * OVERLAP)
    dw = round(w + 2 * OVERLAP)
    sc = dw / im.width if keep_top else max(dw / im.width, dh / im.height)
    im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
    im = mirror_below(im, dh)
    ox = (im.width - dw) // 2
    im = im.crop((ox, 0, ox + dw, dh))
    mask = feather_mask(dw, dh, FEATHER)
    if keep_top:
        ramp = np.clip((np.arange(dh) / dh - 0.4) / 0.2, 0, 1)
        mask = Image.fromarray((np.asarray(mask) * ramp[:, None]).astype(np.uint8))
    page.paste(im, (round(x - OVERLAP), round(y - OVERLAP)), mask)


def remove_white(im, thresh=232):
    a = np.asarray(im.convert('RGB')).astype(np.int16)
    h, w, _ = a.shape
    white = a.min(axis=2) >= thresh
    bg = np.zeros((h, w), bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if white[y, x] and not bg[y, x]:
                bg[y, x] = True; q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if white[y, x] and not bg[y, x]:
                bg[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < h and 0 <= nx < w and white[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True; q.append((ny, nx))
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8))
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.5))
    out = im.convert('RGBA')
    out.putalpha(alpha)
    return out.crop(out.getbbox())


def sized(fig, width=None, height=None):
    """A cut-out scaled to a width or a height, keeping its shape."""
    sc = (width / fig.width) if width else (height / fig.height)
    return fig.resize((round(fig.width * sc), round(fig.height * sc)), Image.LANCZOS)


def best_split(aspects, first, second, counts, ks=(None, None)):
    """How many photos go in the first region (the rest in the second) so
    that both lay out best. Regions are (width, height)."""
    best = None
    for n in counts:
        p1, p2 = plan(aspects[:n], *first, ks[0]), plan(aspects[n:], *second, ks[1])
        if p1 and p2 and (best is None or p1[0] + p2[0] < best[0]):
            best = (p1[0] + p2[0], n)
    return best


def pin_first(items):
    """Move the TOP_ROW photos to the front, so they fall in the top region."""
    name = lambda x: os.path.basename(x) if isinstance(x, str) else getattr(x, 'name', '')
    return [x for x in items if name(x) in TOP_ROW] + [x for x in items if name(x) not in TOP_ROW]


def soft_hem(fig, share=0.14):
    """Fade the bottom of a cut-out away gently, so it has no hard lower edge."""
    a = np.asarray(fig.getchannel('A')).astype(np.float32)
    h = a.shape[0]
    n = round(h * share)
    ramp = np.ones(h, np.float32)
    ramp[h - n:] = np.linspace(1, 0, n) ** 1.5
    fig = fig.copy()
    fig.putalpha(Image.fromarray((a * ramp[:, None]).astype(np.uint8)))
    return fig


def stand(page, fig, fx, fy, reach_mm=7):
    """Stand a cut-out figure on the page in front of the photos. A soft
    cream glow round his outline (swollen and blurred, worked out at an
    eighth of the size because a blur this wide is slow) fades the photos
    away just behind him."""
    k = 8
    sil = Image.new('L', (page.width // k, page.height // k), 0)
    small = fig.getchannel('A').resize((max(1, fig.width // k), max(1, fig.height // k)))
    sil.paste(small, (fx // k, fy // k))
    reach = reach_mm * MM / k
    sil = sil.filter(ImageFilter.GaussianBlur(reach)).point(lambda v: min(255, v * 5))
    sil = sil.filter(ImageFilter.GaussianBlur(reach * 1.2))
    glow = sil.resize(page.size, Image.BILINEAR).point(lambda v: round(v * 0.92))
    page.paste(Image.new('RGB', page.size, BG), (0, 0), glow)
    page.paste(fig, (fx, fy), fig)


def main():
    files = sorted(os.path.join(PHOTOS, f) for f in os.listdir(PHOTOS)
                   if f.lower().endswith(('.jpg', '.jpeg', '.png')))
    sizes = [ImageOps.exif_transpose(Image.open(f)).size for f in files]
    aspects = [Aspect(w / h, os.path.basename(f)) for (w, h), f in zip(sizes, files)]

    W = PAGE_W - OUTER - INNER
    H = PAGE_H - TOP - BOTTOM

    # The main monk's photo is not in the rows (he stands cut out at the top
    # left), and nor are the two left out.
    keep = [n for n, f in enumerate(files)
            if os.path.basename(f) != MAIN_PHOTO and os.path.basename(f) not in LEFT_OUT | ONLY_SUBSTITUTE]
    files, aspects = [files[n] for n in keep], [aspects[n] for n in keep]
    # RIGHT_PAGE photos go last, so they fall on the right page (Josh, 2026-12-11).
    last = [n for n, f in enumerate(files) if os.path.basename(f) in RIGHT_PAGE]
    order = [n for n in range(len(files)) if n not in last] + last
    names = [os.path.basename(files[n]) for n in order]
    for a, b in SWAPS:
        i, j = names.index(a), names.index(b)
        order[i], order[j] = order[j], order[i]
        names[i], names[j] = names[j], names[i]
    files, aspects = [files[n] for n in order], [aspects[n] for n in order]

    # Left page: the main monk of all and his title fan, cut out of their
    # background, standing large in the top-left corner IN FRONT of the photos
    # (Josh, 2026-12-05), to match the monk with the bowl at the bottom right
    # of the next page. 23 photos run on beside and below him.
    left = Image.new('RGB', (PAGE_W, PAGE_H), BG)
    main_cut = Image.open(MAIN_CUTOUT).convert('RGBA')
    layout_fig = sized(main_cut, width=W * MAIN_LAYOUT_W)
    main_fig = soft_hem(sized(main_cut, width=W * MAIN_DRAWN_W))
    side_h = round(layout_fig.height * 1.0)  # rows beside him; the rows below start under his hem, not behind it
    side_x = round(layout_fig.width * 0.93)  # only the very edge of his robe stands over these photos
    # A soft hem like the main monk's, so his robe has no straight cut-off
    # line at the bottom (Josh, 2026-12-11: no hard lines anywhere).
    fig = soft_hem(sized(remove_white(load(CUTOUT)), height=H * 0.45), share=0.08)
    top_h = H - round(fig.height * 0.88)     # only the top of the bowl monk's head rises over these rows
    side_w = W - round(fig.width * 0.80)     # and only the edge of his robe over these

    # How many photos go on each page: whichever split fills both best.
    best = None
    for n_left in range(len(files) // 2 - 4, len(files) // 2 + 5):
        a, b = aspects[:n_left], aspects[n_left:]
        l = best_split(a, (W - side_x, side_h), (W, H - side_h), range(3, 11))
        b = pin_first(b)
        # Three rows across the top and two beside him, so the rows on the
        # page are all about the same height rather than crowded at the
        # bottom (Josh, 2026-12-05).
        r = best_split(b, (W, top_h), (side_w, H - top_h), range(5, 14), ks=(3, 2))
        if l and r and (best is None or l[0] + r[0] < best[0]):
            best = (l[0] + r[0], n_left, l[1], r[1])
    _, n_left, n_side, n_top = best
    print(f'{n_left} photos on the left page, {len(files) - n_left} on the right')
    lf, la = files[:n_left], aspects[:n_left]
    print('left page, beside the main monk')
    cover = Image.new('L', (PAGE_W, PAGE_H), 0)
    render(left, lf[:n_side], la[:n_side], OUTER + side_x, TOP, W - side_x, side_h, cover=cover)
    print('left page, below')
    render(left, lf[n_side:], la[n_side:], OUTER, TOP + side_h, W, H - side_h, cover=cover)
    # Behind him and the fan: the shrine at Wat Mahathat, taken from the top of
    # one of the photos (above the monks seated in it), so he stands IN FRONT
    # of the collage like the bowl monk, without covering anyone (Josh,
    # 2026-12-05). The same photo appears whole in the rows.
    shrine = load(os.path.join(PHOTOS, BACKDROP))
    shrine = shrine.crop((0, 0, shrine.width, round(shrine.height * BACKDROP_TOP)))
    bw, bh = round(side_x + 2 * OVERLAP), round(side_h + 2 * OVERLAP)
    sc = max(bw / shrine.width, bh / shrine.height)
    shrine = shrine.resize((round(shrine.width * sc), round(shrine.height * sc)), Image.LANCZOS)
    ox = (shrine.width - bw) // 2
    shrine = shrine.crop((ox, 0, ox + bw, bh))
    # Same scale and place as before, but from BACKDROP_END_MM down (where
    # the top of a seated monk's head was) it is a soft blurred mirror of
    # the shrine just above, and it carries on the same way under the photos
    # beside and below, so its own soft edge fades out UNDER them instead of
    # leaving a pale band (Josh, 2026-12-11).
    cut = min(bh, round(BACKDROP_END_MM * MM - (TOP - OVERLAP)))
    reach = round(FEATHER * 4)
    shrine = shrine.crop((0, 0, bw, cut))
    shrine = soft_extend(soft_extend(shrine, bh + reach - cut, down=True), reach, down=False)
    bw, bh = shrine.size
    # Painted under the photos beside and below, so they keep their edges.
    under = left.copy()
    left.paste(BG, (0, 0, PAGE_W, PAGE_H))
    left.paste(shrine, (round(OUTER - OVERLAP), round(TOP - OVERLAP)), feather_mask(bw, bh, FEATHER * 4))
    # The photos' soft edges fade into the backdrop, not into a cream band
    # (Josh, 2026-12-11): take the cream back out of each edge pixel, then
    # lay the photos over the backdrop by how much they cover.
    a = np.asarray(cover).astype(np.float32)[:, :, None] / 255
    u = np.asarray(under).astype(np.float32)
    photo = (u - (1 - a) * np.array(BG, np.float32)) / np.maximum(a, 1e-3)
    photo = Image.fromarray(np.clip(photo, 0, 255).astype(np.uint8))
    left.paste(photo, (0, 0), cover)
    for name, args in REDRAW.items():
        redraw(left, name, **args)
    # A tighter glow than the bowl monk's: photos sit close beside him.
    stand(left, main_fig, round(OUTER * 0.5), round(TOP * 0.5), reach_mm=4)

    # Right page: 16 photos, and the monk with the bowl standing in the
    # bottom-right corner IN FRONT of them, so he stands out (Josh,
    # 2026-12-05; made a little smaller the same day so he covers less).
    right = Image.new('RGB', (PAGE_W, PAGE_H), BG)
    rf, ra = pin_first(files[n_left:]), pin_first(aspects[n_left:])
    print('right page, top')
    render(right, rf[:n_top], ra[:n_top], INNER, TOP, W, top_h, 3)
    print('right page, beside the figure')
    render(right, rf[n_top:], ra[n_top:], INNER, TOP + top_h, side_w, H - top_h, 2)
    for name, (bx, by, bw_, bh_) in PLACE_ON_RIGHT:
        place(right, os.path.join(PHOTOS, name), bx * MM, by * MM, bw_ * MM, bh_ * MM)
    stand(right, fig, round(PAGE_W - OUTER * 0.5 - fig.width), round(PAGE_H - BOTTOM * 0.5 - fig.height),
          reach_mm=4)

    os.makedirs(OUT_DIR, exist_ok=True)
    for name, page in (('collage-left.jpg', left), ('collage-right.jpg', right)):
        page.save(os.path.join(OUT_DIR, name), quality=92, dpi=(DPI, DPI))
    # A small side-by-side picture of the two pages, for checking by eye.
    spread = Image.new('RGB', (PAGE_W * 2 + 6, PAGE_H), (120, 120, 120))
    spread.paste(left, (0, 0)); spread.paste(right, (PAGE_W + 6, 0))
    spread.thumbnail((1660, 1169))
    spread.save(os.path.join(OUT_DIR, 'collage-spread-preview.png'))
    print(f'Done: two A4 pages at {DPI} dpi -> {OUT_DIR}')


if __name__ == '__main__':
    main()
