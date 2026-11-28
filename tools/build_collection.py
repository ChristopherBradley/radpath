"""Build the web app's map collection (javascript_version/collection/) from a folder of Radpath maps.

Usage (from the repo root, in the radpath conda env):
    PYTHONPATH=src python tools/build_collection.py ~/Documents/Maps/radpath --report   # just show the pairing
    PYTHONPATH=src python tools/build_collection.py ~/Documents/Maps/radpath            # build the collection

The source folder holds edges .json files saved by the Python app, next to the basemap screenshots they
were drawn on. File names are inconsistent, so each edges file is matched to a basemap in the same folder
by content: the graph is overlaid on every candidate image (at the scales the Python app could have used)
and the pairing where the most of the graph lies on light-coloured roads and paths wins. Route screenshots
score lower because their coloured route lines cover the roads.

For each map it writes:
    maps/<id>.webp     the basemap, compressed (~10x smaller than the PNG screenshot)
    graphs/<id>.json   {"edges": [...]} in basemap pixel coordinates (what the web app stores)
    thumbs/<id>.webp   a small preview cropped to the graph, with the rainbow route drawn on it
    index.json         the list of maps the gallery shows
"""
import argparse
import difflib
import hashlib
import json
import math
import os
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from double_edges import choose_double_edges
from euler_path import euler_path

# Folders (or path fragments) to leave out: superseded versions and maps marked as bad
EXCLUDE = ['0. Archived', '(bad map)']

# Region shown in the gallery for each top-level folder (anything not listed uses the folder name
# without its number prefix)
REGIONS = {
    '口 Done': 'Inner North',
    '口 Done/Nature Reserves': 'Nature Reserves',
    'Queenbeyan': 'Queanbeyan',
}
REGION_ORDER = ['Nature Reserves', 'Inner North', 'Inner South', 'Woden', 'Weston Creek', 'Inner Belconnen',
                'Outer Belconnen', 'Gungahlin', 'Tuggeranong', 'Queanbeyan']

# Maps count as done (already run) if their edges are inside DONE_FOLDER, or a route image with the same
# name sits directly in DONE_FOLDER. The gallery shows them separately, "as of" this date.
DONE_FOLDER = '口 Done'
DONE_AS_OF = 'November 2026'

CREDIT = ('Most basemaps © OpenStreetMap contributors (openstreetmap.org/copyright), captured with GPSVisualizer. '
          'Civic, Campbell and Parkes use Google Maps; Black Mountain, Red Hill Nature Reserve, Mt Ainslie and Aranda Bushland use '
          'satellite imagery with a Strava heatmap; Arboretum, Stromlo, Botanic Gardens and ANU use their own site '
          'maps; Bruce Ridge uses a photo of the park\'s trail sign.')

# Per-map fixes, keyed by the edges file's path relative to the source folder. Besides name, region and widthKm
# (None hides the km), a map can set:
#   accept   keep the pairing even though it scores below MIN_SCORE (checked by eye)
#   basemap  the image to use (relative to the source folder), when it isn't in the edges file's folder
#   scale    the Python app's scale (screen px per basemap px), when the best-scoring scale is wrong
#   include  use this file even though it's inside an EXCLUDE folder
#   done     count it as run even though its route image isn't in DONE_FOLDER
OVERRIDES = {
    '1. Inner South/basemaps/Kinston - edges - 27km.json': {'name': 'Kingston'},
    '1. Inner South/basemaps/Forest - edges - 34km.json': {'name': 'Forrest'},
    '7. Tuggeranong/basemaps/Isabella edges.json': {'name': 'Isabella Plains'},
    '口 Done/口 Barton/Barton edges.json': {'region': 'Inner South', 'accept': True},
    '4. Outer Belconnen/basemaps/Weetangara edges.json': {'name': 'Weetangera'},
    '5. Gungahlin/basemaps/Moncreiff edges.json': {'name': 'Moncrieff'},
    '4. Outer Belconnen/basemaps/Fraser edges.json': {'widthKm': 5.8},  # basemap is named '5.8mk'
    '6. Weston Creek/basemaps/Waramange edges.json': {'name': 'Waramanga', 'accept': True},
    'Queenbeyan/Queenbeyan East edges.json': {'name': 'Queanbeyan East'},
    # Widths from the Python app's old ACTUAL_WIDTH settings, which match the route lengths in the file names
    '口 Done/Nature Reserves/口 Red hill/edges.json': {'name': 'Red Hill Nature Reserve', 'widthKm': 3.1},
    '口 Done/Nature Reserves/口 Black Mountain/edges.json': {'widthKm': 2.7},
    # Not OpenStreetMap (satellite + heatmap, site maps, a photo of a trail sign), so few points land on road
    # colours; each was checked by eye against its route screenshot
    '口 Done/Nature Reserves/口 Mt Ainslie/edges.json': {'accept': True, 'widthKm': 3.4},
    '口 Done/Nature Reserves/口 Botanic gardens/edges.json': {'name': 'Botanic Gardens', 'accept': True,
                                                               'widthKm': 0.7},
    '口 Done/Nature Reserves/口 Aranda Bushland/Aranda Bushland 3.25km - edges x6.json': {'accept': True, 'scale': 1.0},
    '口 Done/0. Archived/Bruce Ridge/Bruce Ridge - edges x14.json': {
        'include': True, 'region': 'Nature Reserves', 'accept': True, 'scale': 0.5,
        'basemap': '口 Done/0. Archived/Bruce Ridge/Bruce Ridge 1.8km.png',
        'widthKm': None},  # "1.8km" gives a 24 km route, but the route image says 35 km
    '口 Done/口 ANU/edges.json': {'accept': True, 'basemap': '口 Done/口 ANU/map.png', 'scale': 0.5455},
    'Nature Reserves/basemaps/4. Pinnacle/Pinnacle edges.json': {'name': 'The Pinnacle', 'accept': True, 'scale': 0.5,
                                                                 'widthKm': 5.6, 'done': True},
    # Run, but archived or filed elsewhere
    '口 Done/0. Archived/Inner North/Watson 5.8km - edges x10.json': {'include': True},
    '7. Tuggeranong/basemaps/Whitlam edges.json': {'basemap': '3. Inner Belconnen/basemaps/Whitlam basemap.png',
                                                    'region': 'Inner Belconnen', 'widthKm': 5.8},
    '4. Outer Belconnen/basemaps/Giralang edges.json': {
        'basemap': '3. Inner Belconnen/basemaps/Giralang basemap 5.8km.png', 'region': 'Inner Belconnen'},
    # Run (on Strava as "Exploring ..."), but the route images haven't been moved into DONE_FOLDER
    '4. Outer Belconnen/basemaps/Florey edges.json': {'done': True},
    '4. Outer Belconnen/basemaps/Higgins edges.json': {'done': True},
    '4. Outer Belconnen/basemaps/Holt edges.json': {'done': True},
    '4. Outer Belconnen/basemaps/Latham edges.json': {'done': True},
    '6. Weston Creek/basemaps/Duffy edges.json': {'done': True},
    # Checked by eye: these follow paths through parks and grassland (or a non-OpenStreetMap park map),
    # so fewer of their points land on road colours, but they line up with their basemaps
    '2. Woden/Basemaps/Isaacs edges 29km.json': {'accept': True},
    '2. Woden/Basemaps/Phillip edges 33km.json': {'accept': True},
    '3. Inner Belconnen/basemaps/Lawson edges.json': {'accept': True},
    '3. Inner Belconnen/basemaps/University of Canberra esges.json': {'name': 'University of Canberra', 'accept': True},
    '4. Outer Belconnen/basemaps/Scullin edges.json': {'accept': True},
    '5. Gungahlin/basemaps/Mitchell edges.json': {'accept': True},
    '6. Weston Creek/basemaps/Fisher edges.json': {'accept': True},
    '6. Weston Creek/basemaps/Stirling edges.json': {'accept': True},
    '7. Tuggeranong/basemaps/Oxley edges.json': {'accept': True},
    '7. Tuggeranong/basemaps/Theodore edges.json': {'accept': True},
    '口 Done/口 North Lyneham/North Lyneham 2.9km - edges x8.json': {'accept': True},
    'Nature Reserves/basemaps/4. Arboretum/Arboretum edges x15.json': {'accept': True},
    '5. Gungahlin/basemaps/Hall edges.json': {
        'accept': True, 'scale': 0.5, 'basemap': '5. Gungahlin/basemaps/Hall basemap 2.9km.png'},
    '7. Tuggeranong/basemaps/Kambah Mini edges.json': {
        'accept': True, 'scale': 0.5, 'basemap': '7. Tuggeranong/basemaps/Kambah mini basemap 2.9km.png'},
    '7. Tuggeranong/basemaps/Macarthur edges.json': {
        'accept': True, 'scale': 0.5, 'basemap': '7. Tuggeranong/basemaps/Macarthur basemap 5.8km.png',
        'widthKm': 2.9},  # named 5.8km, but it's at the 2.9km zoom (and the route image says 20 km)
    'Nature Reserves/basemaps/5. Mt Rogers/edges.json': {'accept': True, 'scale': 0.5, 'widthKm': 2.8},
    # These edges files were traced from the route screenshots (the original graphs weren't saved)
    '口 Done/口 Aranda/Aranda edges.json': {'region': 'Inner Belconnen', 'basemap': '口 Done/口 Aranda/Aranda - 1.9km.png'},
    '口 Done/口 Reid/Reid edges.json': {'basemap': '口 Done/口 Reid/Reid basemap 2.9km.png'},
    '口 Done/口 Campbell/Campbell edges.json': {'accept': True, 'basemap': '口 Done/口 Campbell/Campbell.png',
                                               'scale': 0.5, 'widthKm': 3.1},
    '口 Done/口 Parkes/Parkes edges.json': {
        'region': 'Inner South', 'accept': True, 'basemap': '口 Done/口 Parkes/Parkes basemap - 5km.png',
        'scale': 0.5, 'widthKm': None},  # "5km" gives a 28 km route, but the route image says 20 km
}

# Strava activities for the maps that have been run, as (activity id, km actually run). The gallery shows this
# distance, linked to Strava, instead of the planned route's length. Several entries = a route run in parts.
RUNS = {
    'Black Mountain': [(9716518018, 50.0)],  # Exploring Black Mountain 2023-08-25
    'Red Hill Nature Reserve': [(9760165818, 51.1)],  # Exploring Red Hill 2023-09-01
    'Mt Ainslie': [(10383016671, 73.1)],  # Exploring Mount Ainslie 2023-12-15
    'Botanic Gardens': [(10242876000, 25.3)],  # Exploring the Botanic Gardens 2023-11-19
    'Aranda Bushland': [(2430076055, 18.9)],  # Every path challenge - Aranda bushland 2019-06-07
    'Bruce Ridge': [(13638755180, 31.5)],  # Exploring Bruce Ridge 2025-02-16
    'The Pinnacle': [(15097113118, 23.0)],  # Exploring The Pinnacle 2025-07-13
    'Ainslie': [(11772586929, 46.8)],  # Exploring Ainslie 2024-06-30
    'ANU': [(10310021677, 55.4)],  # Exploring ANU 2023-12-01
    'Braddon': [(10345626242, 22.8)],  # Exploring Braddon w/ Guyver 2023-12-08
    'Campbell': [(9834114882, 39.7)],  # Exploring Campbell 2023-09-12
    'Civic': [(9453214774, 31.7)],  # Exploring Civic 2023-07-15
    'Dickson': [(12795632065, 32.2)],  # Exploring Dickson 2024-11-01
    'Downer': [(12910863186, 30.8)],  # Exploring Downer 2024-11-16
    'Hackett': [(12787971008, 27.2)],  # Exploring Hackett 2024-10-31
    'North Lyneham': [(13020687052, 32.3)],  # Exploring North Lyneham 2024-12-01
    'Reid': [(10484714411, 16.4)],  # Exploring Reid 2024-01-03
    'Watson': [(13110771246, 31.1), (13691881388, 22.7), (13140281534, 3.2)],  # Exploring Watson - Parts 1, 2 and 3
    'Barton': [(10598708809, 30.4)],  # Exploring Barton 2024-01-21
    'Kingston': [(13721466075, 25.4)],  # Exploring Kingston 2025-02-25
    'Deakin': [(17066135130, 36.0)],  # Exploring Deakin 2026-01-16
    'Yarralumla': [(14504980541, 44.4)],  # Exploring Yarralumla 2025-05-17
    'Duffy': [(16175618175, 25.4)],  # Exploring Duffy 2025-10-18
    'Aranda': [(12000369958, 23.8)],  # Exploring Aranda 2024-07-28
    'Cook': [(13658926194, 29.4)],  # Exploring Cook 2025-02-18
    'Macquarie': [(14360707964, 27.7)],  # Exploring Macquarie 2025-05-03
    'Whitlam': [(14288378590, 32.5)],  # Exploring Whitlam 2025-04-26
    'Florey': [(14432304640, 39.0)],  # Exploring Florey 2025-05-10
    'Higgins': [(15294928341, 25.5)],  # Exploring Higgins 2025-07-31
    'Holt': [(15012093538, 33.0)],  # Exploring Holt 2025-07-05
    'Latham': [(15565564152, 30.0)],  # Exploring Latham 2025-08-24
    'Page': [(15804507670, 27.1)],  # Exploring Page 2025-09-14
    'Weetangera': [(14371396461, 26.3)],  # Exploring Weetangara 2025-05-04
}

ROUTE_COLOURS = ['#d62728', '#ff9896', '#ff7f0e', '#ffbb78', '#2ca02c', '#98df8a', '#1f77b4', '#aec7e8',
                 '#9467bd', '#c5b0d5', '#8c564b', '#c49c94', '#e377c2', '#f7b6d2', '#7f7f7f', '#c7c7c7',
                 '#bcbd22', '#dbdb8d', '#17becf', '#9edae5']
IMAGE_RE = re.compile(r'\.(png|jpe?g|webp)$', re.I)
# The Python app scaled each map to fit the screen it ran on, so try the (logical) sizes of common
# laptop and external screens, plus no scaling
SCREENS = [(1440, 900), (1280, 800), (1512, 982), (1680, 1050), (1728, 1117), (1920, 1080), (1920, 1200),
           (2560, 1440), (1366, 768), (1536, 864)]
MIN_SCORE = 0.55            # below this fraction of the graph on roads/paths, the pairing is rejected
THUMB = (480, 300)


def is_excluded(rel):
    return any(part in rel for part in EXCLUDE)


@lru_cache(maxsize=64)
def road_mask(path):
    """Pixels that look like OpenStreetMap roads or paths (white, yellow/orange, salmon or brown), widened a little."""
    a = np.asarray(Image.open(path).convert('RGB')).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    white = (r >= 244) & (g >= 244) & (b >= 244)
    yellow_orange = (r >= 240) & (g >= 195) & (b <= 215) & (r - b >= 30)
    salmon = (r >= 225) & (g >= 95) & (g <= 150) & (b >= 85) & (b <= 145)
    brown = (r >= 120) & (r <= 185) & (g >= 75) & (g <= 125) & (b <= 70)
    return ndimage.binary_dilation(white | yellow_orange | salmon | brown, iterations=4)


def score(mask, edges):
    """Fraction of points sampled along the edges that fall on the road mask (edges in image pixels)."""
    h, w = mask.shape
    samples = []
    for (x0, y0), (x1, y1) in edges:
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 4))
        t = np.linspace(0.1, 0.9, n)  # skip the ends, where hand-placed nodes are least precise
        samples.append(np.stack([x0 + (x1 - x0) * t, y0 + (y1 - y0) * t], axis=1))
    if not samples:
        return 0
    p = np.concatenate(samples).astype(int)
    inside = (p[:, 0] >= 0) & (p[:, 0] < w) & (p[:, 1] >= 0) & (p[:, 1] < h)
    return mask[p[inside, 1], p[inside, 0]].sum() / len(p)


def scaled(edges, s):
    return [[(round(a[0] / s, 2), round(a[1] / s, 2)), (round(b[0] / s, 2), round(b[1] / s, 2))] for a, b in edges]


def fits(edges, w, h):
    return all(0 <= p[0] <= w and 0 <= p[1] <= h for e in edges for p in e)


@lru_cache(maxsize=None)
def file_hash(path):
    return hashlib.md5(open(path, 'rb').read()).hexdigest()


def pick_basemap(folder, edges, name, basemap=None, scale=None):
    """Best (score, image path, scale, edges in image pixels) over the images in the folder (or just `basemap`, at
    just `scale`, if given), plus the best score on a *different* image (identical copies of the same screenshot
    don't count as competitors)."""
    results = []
    images = [basemap] if basemap else [os.path.join(folder, f) for f in sorted(os.listdir(folder))
                                        if IMAGE_RE.search(f) and 'route' not in f.lower()]
    for path in images:
        w, h = Image.open(path).size
        best = None
        for s in [scale] if scale else sorted({round(min(sw / w, sh / h), 4) for sw, sh in SCREENS} | {1.0}):
            e = scaled(edges, s)
            if fits(e, w, h):
                sc = score(road_mask(path), e)
                if not best or sc > best[0] + 1e-9:
                    best = (sc, path, s, e)
        if best:
            results.append(best)
    if not results:
        return None, 0
    # Highest score first; between identical copies, prefer the one named like the graph
    similarity = lambda r: difflib.SequenceMatcher(None, name.lower(), clean_name(os.path.basename(r[1])).lower()).ratio()
    results.sort(key=lambda r: (-round(r[0], 6), -similarity(r)))
    others = [r[0] for r in results[1:] if file_hash(r[1]) != file_hash(results[0][1])]
    return results[0], (others[0] if others else 0)


def clean_name(text):
    text = IMAGE_RE.sub('', re.sub(r'\.json$', '', text, flags=re.I))
    text = re.sub(r'\b(edges|esges|basemap|map|route)\b', ' ', text, flags=re.I)
    text = re.sub(r'\bx\d+(\.\d+)?\b|\d+(\.\d+)?\s*km\b|\b\d{4}\b|\s-\s|^\d+\.\s*|口', ' ', text)
    return ' '.join(text.replace(' - ', ' ').strip(' -').split())


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def region_for(rel_folder):
    parts = rel_folder.split(os.sep)
    for depth in (2, 1):
        key = '/'.join(parts[:depth])
        if key in REGIONS:
            return REGIONS[key]
    return re.sub(r'^\d+\.\s*', '', parts[0])


def width_km(basemap_path):
    m = re.search(r'(\d+(?:\.\d+)?)\s*km', os.path.basename(basemap_path), re.I)
    return float(m.group(1)) if m else None


def route_for(edges):
    """Route and colours from the same algorithm the apps use; (None, None) if the graph is disjoint."""
    tuples = [[tuple(a), tuple(b)] for a, b in edges]
    try:
        return euler_path(tuples, choose_double_edges(tuples))
    except AssertionError:
        return None, None


def thumbnail(image, edges, path, colours):
    """A THUMB-sized preview cropped around the graph, with the route (or just the edges) drawn on it."""
    xs = [p[0] for e in edges for p in e]
    ys = [p[1] for e in edges for p in e]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w = max(max(xs) - min(xs), (max(ys) - min(ys)) * THUMB[0] / THUMB[1]) * 1.15
    w = min(w, image.width, image.height * THUMB[0] / THUMB[1])
    h = w * THUMB[1] / THUMB[0]
    left = min(max(cx - w / 2, 0), image.width - w)
    top = min(max(cy - h / 2, 0), image.height - h)
    crop = image.crop((round(left), round(top), round(left + w), round(top + h))).resize(THUMB, Image.LANCZOS)
    k = THUMB[0] / w
    to_thumb = lambda p: ((p[0] - left) * k, (p[1] - top) * k)
    draw = ImageDraw.Draw(crop)
    if path:
        used = set()
        for i, (a, b) in enumerate(path):
            p, q = to_thumb(a), to_thumb(b)
            length = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
            ux, uy = (q[0] - p[0]) / length, (q[1] - p[1]) / length
            side = -1 if (a, b) in used else 1
            off = 1.3 * side
            draw.line([(p[0] + off * uy, p[1] - off * ux), (q[0] + off * uy, q[1] - off * ux)],
                      fill=ROUTE_COLOURS[colours[i]], width=2)
            used.add((a, b))
    else:
        for a, b in edges:
            draw.line([to_thumb(a), to_thumb(b)], fill='black', width=1)
    return crop


def done_names(source):
    """Lower-case names of route images kept directly in DONE_FOLDER (routes that have been run)."""
    folder = os.path.join(source, DONE_FOLDER)
    if not os.path.isdir(folder):
        return set()
    return {clean_name(f).lower() for f in os.listdir(folder) if IMAGE_RE.search(f)}


def find_maps(source):
    maps, problems = [], []
    done = done_names(source)
    for folder, dirs, files in os.walk(source):
        dirs.sort()
        rel_folder = os.path.relpath(folder, source)
        for f in sorted(files):
            if not f.lower().endswith('.json'):
                continue
            rel = os.path.normpath(os.path.join(rel_folder, f))
            override = OVERRIDES.get(rel, {})
            if is_excluded(rel_folder) and not override.get('include'):
                continue
            try:
                edges = json.load(open(os.path.join(folder, f)))
                assert isinstance(edges, list) and edges and all(len(e) == 2 for e in edges)
            except Exception:
                problems.append((rel, 'not an edges file'))
                continue
            name = override.get('name') or clean_name(f)
            if not name or name.lower() in ('', 'edges', 'map'):
                name = clean_name(os.path.basename(folder))
            basemap = os.path.join(source, override['basemap']) if 'basemap' in override else None
            best, runner_up = pick_basemap(folder, edges, name, basemap, override.get('scale'))
            if not best or (best[0] < MIN_SCORE and not override.get('accept')):
                problems.append((rel, f'no matching basemap (best {best[0]:.2f}: {os.path.basename(best[1])} '
                                      f'at scale {best[2]:.3f}; next image {runner_up:.2f})' if best else 'no basemap'))
                continue
            maps.append({
                'rel': rel, 'name': name, 'region': override.get('region') or region_for(rel_folder),
                'done': bool(override.get('done') or rel.startswith(DONE_FOLDER) or name.lower() in done
                             or clean_name(f).lower() in done),
                'widthKm': override['widthKm'] if 'widthKm' in override else width_km(best[1]),
                'basemap': best[1], 'scale': best[2], 'edges': best[3],
                'score': best[0], 'runner_up': runner_up,
            })
    return maps, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('source', help='folder of maps (basemap screenshots + edges .json from the Python app)')
    parser.add_argument('--out', default=os.path.join(os.path.dirname(__file__), '..', 'javascript_version', 'collection'))
    parser.add_argument('--report', action='store_true', help='only print how files were paired')
    parser.add_argument('--reencode', action='store_true',
                        help='re-encode basemaps that already exist (normally they are left untouched)')
    args = parser.parse_args()

    maps, problems = find_maps(os.path.expanduser(args.source))
    for name in RUNS:
        found = [m for m in maps if m['name'] == name]
        if not found or not found[0]['done']:
            print(f'WARNING: {name} has Strava runs in RUNS but ' + ('is not done' if found else "isn't a map"))
    for m in maps:
        flag = '  <-- CHECK' if m['score'] - m['runner_up'] < 0.1 and m['runner_up'] else ''
        print(f"{m['region'][:15]:15} {m['name'][:24]:24} {os.path.relpath(m['basemap'], args.source)[-48:]:48} "
              f"scale {m['scale']:.3f} score {m['score']:.2f} (next {m['runner_up']:.2f}){flag}")
    for rel, why in problems:
        print(f'SKIPPED {rel}: {why}')
    print(f'{len(maps)} maps, {len(problems)} skipped')
    if args.report:
        return

    # Rebuilds are incremental so the committed images stay byte-for-byte the same: basemaps are named by a
    # hash of the source screenshot and only encoded when missing, ids don't depend on the display order, and
    # changing the order, names, regions or done status only rewrites index.json.
    out = os.path.abspath(args.out)
    for sub in ('maps', 'graphs', 'thumbs'):
        os.makedirs(os.path.join(out, sub), exist_ok=True)
    ids = set()
    for m in sorted(maps, key=lambda m: m['rel']):
        mid = slug(m['name'])
        while mid in ids:
            mid += '-2'
        ids.add(mid)
        m['id'] = mid
    index, written = [], set()
    for m in sorted(maps, key=lambda m: (REGION_ORDER.index(m['region']) if m['region'] in REGION_ORDER else 99, m['name'])):
        mid = m['id']
        image = Image.open(m['basemap']).convert('RGB')
        # Basemaps shared by several graphs (or identical copies of one screenshot) are stored once
        image_file = f'maps/{file_hash(m["basemap"])[:12]}.webp'
        if args.reencode or not os.path.exists(os.path.join(out, image_file)):
            image.save(os.path.join(out, image_file), 'WEBP', quality=80, method=6)
        written.update([image_file, f'thumbs/{mid}.webp', f'graphs/{mid}.json'])
        path, colours = route_for(m['edges'])
        thumbnail(image, m['edges'], path, colours).save(os.path.join(out, f'thumbs/{mid}.webp'), 'WEBP', quality=78)
        with open(os.path.join(out, f'graphs/{mid}.json'), 'w') as f:
            json.dump({'edges': m['edges']}, f, separators=(',', ':'))
        km = m['widthKm']
        widths = sum(math.dist(a, b) for a, b in path) / image.width if path else None
        index.append({
            'id': mid, 'name': m['name'], 'region': m['region'], 'done': m['done'],
            'image': image_file, 'graph': f'graphs/{mid}.json', 'thumb': f'thumbs/{mid}.webp',
            'edgeCount': len(m['edges']), 'widthKm': km,
            'routeWidths': round(widths, 1) if widths else None,
            'routeKm': round(widths * km) if widths and km else None,
            **({'runs': [{'id': str(i), 'km': d} for i, d in RUNS[m['name']]]} if m['name'] in RUNS else {}),
        })
    regions = [r for r in REGION_ORDER if any(m['region'] == r for m in index)]
    regions += sorted({m['region'] for m in index} - set(regions))
    with open(os.path.join(out, 'index.json'), 'w') as f:
        json.dump({'credit': CREDIT, 'doneAsOf': DONE_AS_OF, 'regions': regions, 'maps': index},
                  f, indent=1, ensure_ascii=False)
    # Remove files from maps that are no longer in the collection
    for sub in ('maps', 'graphs', 'thumbs'):
        for f in os.listdir(os.path.join(out, sub)):
            if f'{sub}/{f}' not in written:
                os.remove(os.path.join(out, sub, f))
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    images = len({m['image'] for m in index})
    print(f'Wrote {len(index)} maps ({images} basemap images) to {out}: {size / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
