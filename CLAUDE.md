# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Radpath generates a running route that covers every path on a map (a Chinese postman / route inspection problem). The user draws a graph of nodes and edges over a map image, and the app picks which edges to run twice, orders the traversal so it is easy to follow, and colours it as a sequence of loops.

There are two full implementations:
- **Web app** (`javascript_version/`) is the primary front-end. It is deployed to https://christopherbradley.github.io/radpath/.
- **Desktop app** (`src/main.py`, Tkinter) is the original Python version. Its algorithms are the reference that the web app was ported from.

## Environment and commands

**Python:** use a conda env with `numpy scipy pillow networkx matplotlib`, plus `brew install ghostscript python-tk`. Ghostscript is needed for "Download Route", which exports the canvas via PostScript. The README names the env `radpath`. On this machine it is `radpath2` (`~/miniconda3/envs/radpath2`), and pytest is not installed there.

```bash
python3 src/main.py                                     # Tkinter app (from repo root)
PYTHONPATH=src python3 -m unittest discover -s tests -v  # Python tests
PYTHONPATH=src python3 -m unittest tests.test_double_edges.Test_double_edges.test_kite  # one Python test
node --test tests/route.test.js                          # JS tests (on Node 16, `node tests/route.test.js` lists each test)
open javascript_version/index.html                       # web app; works from file:// too, there's no build step
python3 -m http.server 8000 -d javascript_version         # needed to try "Browse maps" locally (fetch() fails on file://)
PYTHONPATH=src python3 tools/build_collection.py ~/Documents/Maps/radpath --report  # rebuild the map collection (drop --report to write it)
```

Modules in `src/` import each other as top-level modules (`from double_edges import ...`), so `src/` must be on `sys.path`.

There is no linter or bundler.

**Deploy:** `.github/workflows/pages.yml` runs both test suites and publishes the `javascript_version/` folder to GitHub Pages on every push to `main`. Pages is configured with build type "GitHub Actions".

## Route algorithm (shared by both versions)

The pipeline runs in three steps. In Python they are `double_edges.py`, `euler_path.py`, and the drawing code in `main.py`'s `calculate_route`. In JS they are `javascript_version/route.js` and `drawRoute` in `index.html`.

1. **Choose double edges.** Find the odd-degree nodes and their pairwise Dijkstra distances, then take a **minimum-weight perfect matching**: max-weight matching on inverted weights with `maxcardinality=True`. Each matched pair is expanded into its shortest path, and those edges are run twice.
   - `maxcardinality=True` is essential. Without it the furthest pair has weight 0 and can be left unmatched, which produces a broken, non-contiguous route. That was a real bug, and it is covered by regression tests.
   - The JS version uses a port of van Rantwijk's blossom algorithm (`maxWeightMatching`), the same algorithm networkx is based on, with integer-scaled weights. Where two matched paths overlap, it keeps only the edges used an odd number of times; Python still asserts that this never happens.
2. **Order the route.** `euler_path` is a custom Hierholzer-style traversal, not `nx.eulerian_path`. At each node it prefers doubled edges, then the straightest continuation (scipy cosine distance; JS replicates its clipping and its NaN-picks-first behaviour). When stuck, it backtracks and splices new edges in at `insertion_index`. `separate_loops` gives each loop a colour index from 0 to 19.
3. **Draw it.** Each route edge is offset 3px sideways. The second pass over an edge goes on the other side. Colours are matplotlib `tab20` reordered into a rainbow; `ROUTE_COLOURS` in `route.js` holds the same hex values. Distance is shown in units of **map width**.

**JS/Python parity:** the JS port reproduces the Python route and colours exactly when given the same input. That depends on mirroring networkx `MultiGraph` adjacency insertion order and `remove_edge` semantics, so keep that in mind when changing either side. Changes to the algorithm should be made in both versions.

## Data model

- In both versions, a node is an `[x, y]` coordinate and node identity is exact coordinate equality. An edge is `[node, node]`. In Python, nodes must be tuples for hashing; `preload_edges` converts the lists that JSON produces.
- **Python** stores coordinates in screen pixels of the map as rescaled to the screen, so its `edges.json` only lines up at the same screen resolution. Its working state lives in `data/map.png` and `data/edges.json`, which the upload buttons overwrite. `data/` is gitignored, but `data/map.png` is tracked as a blank placeholder, so don't commit a user's real map over it.
- **Web** stores coordinates in **map-image pixels**, so the graph is independent of window size and zoom.
  - The view transform is `screen = mapPixel * view.fit * zoom + pan`. `view.fit` shows the whole map. `zoom` runs from 1 (fit, map centred) to 40. `pan` is the map's top-left corner in screen pixels.
  - `toScreen`/`toMap` convert between the two.
  - Node radius and snap distance are defined at full view and **scale with zoom**: nodes are part of the map, so they get bigger and easier to tap when zoomed in. The user asked for this explicitly.
  - Edge and route line widths and the route offset stay constant in screen pixels.
  - While zoomed, `resize()` keeps the map's on-screen size and position fixed when the drawing area changes size or moves (for example when the toolbar wraps).
  - The route image export renders at fit scale, so it ignores the current zoom.
  - **Save graph + map** writes a single JSON file: `{app: 'radpath', version: 1, mapName, mapWidth, mapHeight, map: <data URL>, nodes, edges}`.
  - **Open saved graph** accepts that file, or a bare-array Python `edges.json`. A Python file is converted using `screen.width`/`screen.height`, which is a best-effort guess at the Tk canvas scale.
  - State is autosaved to IndexedDB.
  - Uploading a new map clears the graph, after a confirmation.

## Map collection ("Browse maps")

`javascript_version/collection/` is **generated**, so don't edit it by hand. `tools/build_collection.py` builds it from the user's local folder of Python-app maps (`~/Documents/Maps/radpath`, not in the repo). It holds:
- `index.json`: regions, plus a list of maps with `{id, name, region, done, image, graph, thumb, edgeCount, widthKm, routeWidths, routeKm}`, and `runs: [{id, km}]` (Strava activities) on maps that have been run.
- `maps/*.webp`: the basemaps.
- `graphs/*.json`: `{edges}` in basemap pixels.
- `thumbs/*.webp`: thumbnails, cropped to the graph, with the rainbow route drawn on them.

How the builder works:
- **Pairing by content.** Filenames are inconsistent, so each edges `.json` is paired with an image in the same folder by score. The graph is overlaid at each plausible Tk screen scale (the `SCREENS` list, plus 1.0), and the score is the fraction of points sampled along the edges that land on OSM road or path colours. Route screenshots score low because the route lines cover the roads.
- **Overrides.** `OVERRIDES` fixes names, regions, and `widthKm` (`None` hides the km). Setting `accept: True` keeps a pairing that was checked by eye but scored below `MIN_SCORE`. `basemap` and `scale` pin the image and scale when the best-scoring ones are wrong. `include` takes a file from inside an `EXCLUDE` folder; `EXCLUDE` skips the archived folder and maps marked "(bad map)".
- **Check new maps by eye.** When adding maps, run `--report`, then view overlays of anything flagged or skipped before trusting or dropping it.
  - A low score usually means the basemap isn't OpenStreetMap (satellite with a Strava heatmap, a park map, a photo of a sign), or that many edges run through grass. It rarely means the graph is misaligned.
  - Most basemaps are 2880x1800 retina screenshots drawn on a 1440x900 screen, so try scale 0.5 first.
  - To check a graph against its route screenshot, draw the edges on it at 2x: route screenshots of the full canvas are retina.
- **Done vs not done.** A map counts as `done` (already run) if its edges are inside `DONE_FOLDER` ("口 Done"), a same-named route image sits directly in that folder, or its override sets `done: True`. The user titles these runs "Exploring <map>" on Strava, so that list is a cross-check. `RUNS` maps each run map's name to its Strava activities and the distance actually run (several entries for a route run in parts). Gallery cards show that distance, linked to Strava, instead of the planned route's length. The Strava export is in `~/repos/Other/strava_kudos/data` (`activities_list.json`, plus `export/activities.csv` for runs before 2020). The gallery shows "Done (as of `DONE_AS_OF`)" and "Not done yet" as separate sections, each grouped by region in `REGION_ORDER` (Nature Reserves first). Update `DONE_AS_OF` when rebuilding.
- **Incremental rebuilds.** Builds keep committed images byte-for-byte identical:
  - Basemaps are named by a hash of the source screenshot and only encoded when missing (`--reencode` forces it).
  - Map ids are assigned independently of display order.
  - Unused files are removed.
  - Changing order, names, regions or done status therefore only rewrites `index.json`. A full build takes about 8 minutes, mostly basemap matching.
- **Traced graphs.** The Aranda, Reid, Campbell and Parkes edges files in the source folder were traced from their route screenshots because the originals weren't saved. Each traced graph reproduces the route length on its screenshot.
- **Credit line.** `CREDIT` names the few basemaps that aren't OpenStreetMap, so keep it accurate when adding maps.
- **Map width in km.** `widthKm` comes from the "5.8km"-style suffix in a basemap's filename (the real width of the screenshot). The app shows "≈ N km" next to map widths when it's known, and saves it as `mapWidthKm` in saved files.

How the app uses it:
- The gallery loads with `fetch()`, so it only works over http (GitHub Pages, or a local `http.server`).
- Opening a map sets `map.source = id` and the URL to `#map=<id>`, which is a shareable link. On startup or `hashchange` the app opens that map, unless the restored autosave is already that map. That way, reloading doesn't discard edits.
- Uploading your own map, opening a file, or Reset clears the link.

## Editing interaction rules (shared by all front-ends)

Press and release on the canvas works like this:
- **New node:** pressing on empty space creates a node.
- **Delete a node:** pressing and releasing on the same *existing* node deletes it, but only if no edge is attached to it.
- **Toggle an edge:** releasing on a different node toggles the edge between the two nodes. A release on empty space creates a new node first.
- **Snapping:** "on a node" means within 10 screen pixels.
- **Editing clears the route:** in Python, any press clears the route drawing. In the web app, the route only clears when a release actually changes the graph, so zooming, panning and no-op clicks keep it.

Web-only navigation:
- **Zooming:** the mouse wheel and trackpad pinch (ctrl+wheel) zoom around the cursor. The + / − / Fit buttons and the + / − / 0 keys also zoom.
- **Panning:** right- or middle-drag pans.
- **Touch:** one finger draws. A second finger turns the gesture into a pinch that zooms and pans, and the half-drawn press is discarded. That is why a new node is only added to `nodes` on release (`release()` commits `press.node`).

## Other files

- **Notebook editor:** `src/rainbow_route.py` is a jupytext percent-format notebook that reimplements the editor in matplotlib/ipympl. Run it from `src/`.
- **Old web prototypes:** `javascript_version/main.html` and `app.js` are an older prototype, superseded by `index.html`.
- **Untracked experiments:** `javascript_version/double_edges.html` and `plotly_javascript.html` are early experiments and are not used.
