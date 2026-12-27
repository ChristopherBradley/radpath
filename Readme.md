# RadPath
This app aims to generate a nice route through every path on a map.

## Web version
Use it in your browser, no install needed: https://christopherbradley.github.io/radpath/

1. Click "Browse maps" to open one of 100+ ready-made maps of Canberra suburbs and nature reserves (each has a shareable link), or click "Upload map" and choose an image of a map
2. Click to add nodes, and drag between points to add edges (drag along an edge again to remove it; click a node with no edges to delete it). Zoom in for accuracy with the scroll wheel, a two-finger pinch on a phone, or the + / − / Fit buttons; right-drag (or drag with two fingers on a phone) to move around
3. Click "Generate route" to see the rainbow route and its length
4. Click "Save graph + map" to download one file you can reopen later with "Open saved graph", and "Download route image" for a picture of the route

Your map and graph are also remembered in the browser between visits. The web app lives in `javascript_version/` and is deployed automatically on every push to `main`.

## Desktop (Python) version

### Setup
Download miniconda: https://docs.conda.io/projects/miniconda/en/latest/  
Download homebrew: https://brew.sh/  
Clone the repo: `git clone https://github.com/ChristopherBradley/radpath.git`  
Navigate into the repo: `cd radpath`  
Create an environment: `conda create --name radpath`  
Activate environment:  `conda activate radpath`  
Install pip dependencies: `pip3 install numpy scipy pillow networkx matplotlib`   
Install brew dependences: `brew install ghostscript python-tk`  

### Usage
 
* Step 1: Start the program `python3 src/main.py`

* Step 2: Upload an image of a map with the "Upload Basemap" button

* Step 3: Click and drag on the map to draw (or remove) nodes and edges

* Step 4: Click "Generate Route" and wait for the algorithm to finish

* Step 5: Click "Download Route" (or take a screenshot) to save a copy

Happy running!

## Code structure

In the browser, `generateRoute` calls `chooseDoubleEdges` to pick the edges to repeat, then `eulerPath` to order the route and colour its loops. The desktop app and the offline map builder use the corresponding Python functions.

```mermaid
graph TD
    web["Browser<br/>javascript_version/index.html"] -->|calls| js["javascript_version/route.js<br/>generateRoute"]
    web -->|fetches| maps["javascript_version/collection/"]
    builder["Offline map builder<br/>tools/build_collection.py"] -->|writes| maps
    builder -->|calls| python["src/double_edges.py<br/>choose_double_edges"]
    desktop["Desktop<br/>src/main.py"] -->|calls| python
    python -->|edges to repeat| traversal["src/euler_path.py<br/>euler_path"]
```

The builder draws route thumbnails and calculates distances for "Browse maps". When you select a map, the browser fetches its image and graph and generates the route locally.
