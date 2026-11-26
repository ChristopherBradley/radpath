/*
 * Radpath route algorithms: a JavaScript port of src/double_edges.py and src/euler_path.py.
 *
 * Works as a classic <script> in the browser (exposes window.RadpathRoute, so index.html
 * also works when opened from file://) and as a CommonJS module in Node (for the tests).
 *
 * A node is an [x, y] array; an edge is [nodeA, nodeB]. Node identity is coordinate equality.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.RadpathRoute = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // matplotlib tab20, reordered into a rainbow exactly as in src/main.py
  const ROUTE_COLOURS = [
    '#d62728', '#ff9896', '#ff7f0e', '#ffbb78', '#2ca02c', '#98df8a', '#1f77b4', '#aec7e8',
    '#9467bd', '#c5b0d5', '#8c564b', '#c49c94', '#e377c2', '#f7b6d2', '#7f7f7f', '#c7c7c7',
    '#bcbd22', '#dbdb8d', '#17becf', '#9edae5',
  ];
  const LOOP_LENIENCE = 5; // matches `lenience` in euler_path.separate_loops

  const nodeKey = (n) => n[0] + ',' + n[1];
  const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const at = (arr, i) => arr[i < 0 ? i + arr.length : i]; // Python-style negative indexing

  /** Simple weighted graph (like nx.Graph): key -> {node, nbrs: Map(key -> length)} */
  function createGraph(edges) {
    const graph = new Map();
    const addNode = (n) => {
      const k = nodeKey(n);
      if (!graph.has(k)) graph.set(k, { node: n, nbrs: new Map() });
      return k;
    };
    for (const [a, b] of edges) {
      const ka = addNode(a);
      const kb = addNode(b);
      if (ka === kb) continue;
      const d = distance(a, b);
      graph.get(ka).nbrs.set(kb, d);
      graph.get(kb).nbrs.set(ka, d);
    }
    return graph;
  }

  function isConnected(edges) {
    const graph = createGraph(edges);
    if (graph.size === 0) return true;
    const start = graph.keys().next().value;
    const seen = new Set([start]);
    const stack = [start];
    while (stack.length) {
      for (const v of graph.get(stack.pop()).nbrs.keys()) {
        if (!seen.has(v)) { seen.add(v); stack.push(v); }
      }
    }
    return seen.size === graph.size;
  }

  class MinHeap {
    constructor() { this.items = []; }
    get size() { return this.items.length; }
    push(priority, value) {
      const a = this.items;
      a.push([priority, value]);
      let i = a.length - 1;
      while (i > 0) {
        const parent = (i - 1) >> 1;
        if (a[parent][0] <= a[i][0]) break;
        [a[parent], a[i]] = [a[i], a[parent]];
        i = parent;
      }
    }
    pop() {
      const a = this.items;
      const top = a[0];
      const last = a.pop();
      if (a.length) {
        a[0] = last;
        let i = 0;
        for (;;) {
          const l = 2 * i + 1, r = l + 1;
          let m = i;
          if (l < a.length && a[l][0] < a[m][0]) m = l;
          if (r < a.length && a[r][0] < a[m][0]) m = r;
          if (m === i) break;
          [a[m], a[i]] = [a[i], a[m]];
          i = m;
        }
      }
      return top;
    }
  }

  function dijkstra(graph, source) {
    const dist = new Map([[source, 0]]);
    const prev = new Map();
    const done = new Set();
    const heap = new MinHeap();
    heap.push(0, source);
    while (heap.size) {
      const [d, u] = heap.pop();
      if (done.has(u)) continue;
      done.add(u);
      for (const [v, w] of graph.get(u).nbrs) {
        const nd = d + w;
        if (!dist.has(v) || nd < dist.get(v)) {
          dist.set(v, nd);
          prev.set(v, u);
          heap.push(nd, v);
        }
      }
    }
    return { dist, prev };
  }

  /**
   * Edmonds' blossom algorithm for maximum weight matching, O(n^3).
   * Port of Joris van Rantwijk's public-domain mwmatching.py (the basis of networkx's
   * max_weight_matching). edges: [[i, j, weight], ...] with integer weights.
   * Returns mate: mate[v] is the vertex matched to v, or -1.
   */
  function maxWeightMatching(edges, maxcardinality = false) {
    if (!edges.length) return [];
    const nedge = edges.length;
    let nvertex = 0;
    let maxweight = 0;
    for (const [i, j, w] of edges) {
      if (i >= nvertex) nvertex = i + 1;
      if (j >= nvertex) nvertex = j + 1;
      if (w > maxweight) maxweight = w;
    }
    const endpoint = new Array(2 * nedge);
    for (let p = 0; p < 2 * nedge; p++) endpoint[p] = edges[p >> 1][p & 1];
    const neighbend = Array.from({ length: nvertex }, () => []);
    for (let k = 0; k < nedge; k++) {
      const [i, j] = edges[k];
      neighbend[i].push(2 * k + 1);
      neighbend[j].push(2 * k);
    }
    const mate = new Array(nvertex).fill(-1);
    const label = new Array(2 * nvertex).fill(0);
    const labelend = new Array(2 * nvertex).fill(-1);
    const inblossom = Array.from({ length: nvertex }, (_, i) => i);
    const blossomparent = new Array(2 * nvertex).fill(-1);
    const blossomchilds = new Array(2 * nvertex).fill(null);
    const blossombase = Array.from({ length: 2 * nvertex }, (_, i) => (i < nvertex ? i : -1));
    const blossomendps = new Array(2 * nvertex).fill(null);
    const bestedge = new Array(2 * nvertex).fill(-1);
    const blossombestedges = new Array(2 * nvertex).fill(null);
    const unusedblossoms = [];
    for (let b = nvertex; b < 2 * nvertex; b++) unusedblossoms.push(b);
    const dualvar = Array.from({ length: 2 * nvertex }, (_, i) => (i < nvertex ? maxweight : 0));
    const allowedge = new Array(nedge).fill(false);
    let queue = [];

    const slack = (k) => dualvar[edges[k][0]] + dualvar[edges[k][1]] - 2 * edges[k][2];

    function blossomLeaves(b, out = []) {
      if (b < nvertex) out.push(b);
      else for (const t of blossomchilds[b]) {
        if (t < nvertex) out.push(t);
        else blossomLeaves(t, out);
      }
      return out;
    }

    function assignLabel(w, t, p) {
      const b = inblossom[w];
      label[w] = label[b] = t;
      labelend[w] = labelend[b] = p;
      bestedge[w] = bestedge[b] = -1;
      if (t === 1) {
        for (const v of blossomLeaves(b)) queue.push(v);
      } else if (t === 2) {
        const base = blossombase[b];
        assignLabel(endpoint[mate[base]], 1, mate[base] ^ 1);
      }
    }

    function scanBlossom(v, w) {
      const path = [];
      let base = -1;
      while (v !== -1 || w !== -1) {
        let b = inblossom[v];
        if (label[b] & 4) { base = blossombase[b]; break; }
        path.push(b);
        label[b] = 5;
        if (labelend[b] === -1) {
          v = -1;
        } else {
          v = endpoint[labelend[b]];
          b = inblossom[v];
          v = endpoint[labelend[b]];
        }
        if (w !== -1) { const tmp = v; v = w; w = tmp; }
      }
      for (const b of path) label[b] = 1;
      return base;
    }

    function addBlossom(base, k) {
      let [v, w] = edges[k];
      const bb = inblossom[base];
      let bv = inblossom[v];
      let bw = inblossom[w];
      const b = unusedblossoms.pop();
      blossombase[b] = base;
      blossomparent[b] = -1;
      blossomparent[bb] = b;
      const path = (blossomchilds[b] = []);
      const endps = (blossomendps[b] = []);
      while (bv !== bb) {
        blossomparent[bv] = b;
        path.push(bv);
        endps.push(labelend[bv]);
        v = endpoint[labelend[bv]];
        bv = inblossom[v];
      }
      path.push(bb);
      path.reverse();
      endps.reverse();
      endps.push(2 * k);
      while (bw !== bb) {
        blossomparent[bw] = b;
        path.push(bw);
        endps.push(labelend[bw] ^ 1);
        w = endpoint[labelend[bw]];
        bw = inblossom[w];
      }
      label[b] = 1;
      labelend[b] = labelend[bb];
      dualvar[b] = 0;
      for (const leaf of blossomLeaves(b)) {
        if (label[inblossom[leaf]] === 2) queue.push(leaf);
        inblossom[leaf] = b;
      }
      const bestedgeto = new Array(2 * nvertex).fill(-1);
      for (const sub of path) {
        const nblists = blossombestedges[sub] === null
          ? blossomLeaves(sub).map((leaf) => neighbend[leaf].map((p) => p >> 1))
          : [blossombestedges[sub]];
        for (const nblist of nblists) {
          for (const kk of nblist) {
            let [i, j] = edges[kk];
            if (inblossom[j] === b) { const tmp = i; i = j; j = tmp; }
            const bj = inblossom[j];
            if (bj !== b && label[bj] === 1 &&
                (bestedgeto[bj] === -1 || slack(kk) < slack(bestedgeto[bj]))) {
              bestedgeto[bj] = kk;
            }
          }
        }
        blossombestedges[sub] = null;
        bestedge[sub] = -1;
      }
      blossombestedges[b] = bestedgeto.filter((kk) => kk !== -1);
      bestedge[b] = -1;
      for (const kk of blossombestedges[b]) {
        if (bestedge[b] === -1 || slack(kk) < slack(bestedge[b])) bestedge[b] = kk;
      }
    }

    function expandBlossom(b, endstage) {
      for (const s of blossomchilds[b]) {
        blossomparent[s] = -1;
        if (s < nvertex) inblossom[s] = s;
        else if (endstage && dualvar[s] === 0) expandBlossom(s, endstage);
        else for (const leaf of blossomLeaves(s)) inblossom[leaf] = s;
      }
      if (!endstage && label[b] === 2) {
        const childs = blossomchilds[b];
        const endps = blossomendps[b];
        const entrychild = inblossom[endpoint[labelend[b] ^ 1]];
        let j = childs.indexOf(entrychild);
        let jstep, endptrick;
        if (j & 1) { j -= childs.length; jstep = 1; endptrick = 0; }
        else { jstep = -1; endptrick = 1; }
        let p = labelend[b];
        while (j !== 0) {
          label[endpoint[p ^ 1]] = 0;
          label[endpoint[at(endps, j - endptrick) ^ endptrick ^ 1]] = 0;
          assignLabel(endpoint[p ^ 1], 2, p);
          allowedge[at(endps, j - endptrick) >> 1] = true;
          j += jstep;
          p = at(endps, j - endptrick) ^ endptrick;
          allowedge[p >> 1] = true;
          j += jstep;
        }
        let bv = at(childs, j);
        label[endpoint[p ^ 1]] = label[bv] = 2;
        labelend[endpoint[p ^ 1]] = labelend[bv] = p;
        bestedge[bv] = -1;
        j += jstep;
        while (at(childs, j) !== entrychild) {
          bv = at(childs, j);
          if (label[bv] === 1) { j += jstep; continue; }
          const v = blossomLeaves(bv).find((leaf) => label[leaf] !== 0);
          if (v !== undefined) {
            label[v] = 0;
            label[endpoint[mate[blossombase[bv]]]] = 0;
            assignLabel(v, 2, labelend[v]);
          }
          j += jstep;
        }
      }
      label[b] = labelend[b] = -1;
      blossomchilds[b] = blossomendps[b] = null;
      blossombase[b] = -1;
      blossombestedges[b] = null;
      bestedge[b] = -1;
      unusedblossoms.push(b);
    }

    function augmentBlossom(b, v) {
      let t = v;
      while (blossomparent[t] !== b) t = blossomparent[t];
      if (t >= nvertex) augmentBlossom(t, v);
      const i = blossomchilds[b].indexOf(t);
      let j = i;
      let jstep, endptrick;
      if (i & 1) { j -= blossomchilds[b].length; jstep = 1; endptrick = 0; }
      else { jstep = -1; endptrick = 1; }
      while (j !== 0) {
        j += jstep;
        t = at(blossomchilds[b], j);
        const p = at(blossomendps[b], j - endptrick) ^ endptrick;
        if (t >= nvertex) augmentBlossom(t, endpoint[p]);
        j += jstep;
        t = at(blossomchilds[b], j);
        if (t >= nvertex) augmentBlossom(t, endpoint[p ^ 1]);
        mate[endpoint[p]] = p ^ 1;
        mate[endpoint[p ^ 1]] = p;
      }
      blossomchilds[b] = blossomchilds[b].slice(i).concat(blossomchilds[b].slice(0, i));
      blossomendps[b] = blossomendps[b].slice(i).concat(blossomendps[b].slice(0, i));
      blossombase[b] = blossombase[blossomchilds[b][0]];
    }

    function augmentMatching(k) {
      const [v, w] = edges[k];
      for (let [s, p] of [[v, 2 * k + 1], [w, 2 * k]]) {
        for (;;) {
          const bs = inblossom[s];
          if (bs >= nvertex) augmentBlossom(bs, s);
          mate[s] = p;
          if (labelend[bs] === -1) break;
          const t = endpoint[labelend[bs]];
          const bt = inblossom[t];
          s = endpoint[labelend[bt]];
          const j = endpoint[labelend[bt] ^ 1];
          if (bt >= nvertex) augmentBlossom(bt, j);
          mate[j] = labelend[bt];
          p = labelend[bt] ^ 1;
        }
      }
    }

    const minVertexDual = () => {
      let m = Infinity;
      for (let v = 0; v < nvertex; v++) if (dualvar[v] < m) m = dualvar[v];
      return m;
    };

    for (let stage = 0; stage < nvertex; stage++) {
      label.fill(0);
      bestedge.fill(-1);
      for (let b = nvertex; b < 2 * nvertex; b++) blossombestedges[b] = null;
      allowedge.fill(false);
      queue = [];
      for (let v = 0; v < nvertex; v++) {
        if (mate[v] === -1 && label[inblossom[v]] === 0) assignLabel(v, 1, -1);
      }
      let augmented = false;
      for (;;) {
        while (queue.length && !augmented) {
          const v = queue.pop();
          for (const p of neighbend[v]) {
            const k = p >> 1;
            const w = endpoint[p];
            if (inblossom[v] === inblossom[w]) continue;
            let kslack;
            if (!allowedge[k]) {
              kslack = slack(k);
              if (kslack <= 0) allowedge[k] = true;
            }
            if (allowedge[k]) {
              if (label[inblossom[w]] === 0) {
                assignLabel(w, 2, p ^ 1);
              } else if (label[inblossom[w]] === 1) {
                const base = scanBlossom(v, w);
                if (base >= 0) addBlossom(base, k);
                else { augmentMatching(k); augmented = true; break; }
              } else if (label[w] === 0) {
                label[w] = 2;
                labelend[w] = p ^ 1;
              }
            } else if (label[inblossom[w]] === 1) {
              const b = inblossom[v];
              if (bestedge[b] === -1 || kslack < slack(bestedge[b])) bestedge[b] = k;
            } else if (label[w] === 0) {
              if (bestedge[w] === -1 || kslack < slack(bestedge[w])) bestedge[w] = k;
            }
          }
        }
        if (augmented) break;

        let deltatype = -1;
        let delta = 0, deltaedge = -1, deltablossom = -1;
        if (!maxcardinality) { deltatype = 1; delta = minVertexDual(); }
        for (let v = 0; v < nvertex; v++) {
          if (label[inblossom[v]] === 0 && bestedge[v] !== -1) {
            const d = slack(bestedge[v]);
            if (deltatype === -1 || d < delta) { delta = d; deltatype = 2; deltaedge = bestedge[v]; }
          }
        }
        for (let b = 0; b < 2 * nvertex; b++) {
          if (blossomparent[b] === -1 && label[b] === 1 && bestedge[b] !== -1) {
            const d = slack(bestedge[b]) / 2;
            if (deltatype === -1 || d < delta) { delta = d; deltatype = 3; deltaedge = bestedge[b]; }
          }
        }
        for (let b = nvertex; b < 2 * nvertex; b++) {
          if (blossombase[b] >= 0 && blossomparent[b] === -1 && label[b] === 2 &&
              (deltatype === -1 || dualvar[b] < delta)) {
            delta = dualvar[b]; deltatype = 4; deltablossom = b;
          }
        }
        if (deltatype === -1) { deltatype = 1; delta = Math.max(0, minVertexDual()); }

        for (let v = 0; v < nvertex; v++) {
          if (label[inblossom[v]] === 1) dualvar[v] -= delta;
          else if (label[inblossom[v]] === 2) dualvar[v] += delta;
        }
        for (let b = nvertex; b < 2 * nvertex; b++) {
          if (blossombase[b] >= 0 && blossomparent[b] === -1) {
            if (label[b] === 1) dualvar[b] += delta;
            else if (label[b] === 2) dualvar[b] -= delta;
          }
        }

        if (deltatype === 1) break;
        if (deltatype === 2) {
          allowedge[deltaedge] = true;
          let [i, j] = edges[deltaedge];
          if (label[inblossom[i]] === 0) i = j;
          queue.push(i);
        } else if (deltatype === 3) {
          allowedge[deltaedge] = true;
          queue.push(edges[deltaedge][0]);
        } else if (deltatype === 4) {
          expandBlossom(deltablossom, false);
        }
      }
      if (!augmented) break;
      for (let b = nvertex; b < 2 * nvertex; b++) {
        if (blossomparent[b] === -1 && blossombase[b] >= 0 && label[b] === 1 && dualvar[b] === 0) {
          expandBlossom(b, true);
        }
      }
    }
    for (let v = 0; v < nvertex; v++) if (mate[v] >= 0) mate[v] = endpoint[mate[v]];
    return mate;
  }

  /**
   * Port of double_edges.choose_double_edges: the edges that must be run twice so every node
   * has even degree, chosen by a minimum-total-distance perfect matching of the odd-degree
   * nodes (route inspection / Chinese postman). Returns [] for a disconnected graph.
   */
  function chooseDoubleEdges(edges) {
    const graph = createGraph(edges);
    const odd = [...graph.keys()].filter((k) => graph.get(k).nbrs.size % 2 === 1);
    if (odd.length === 0) return [];

    const paths = odd.map((k) => dijkstra(graph, k));
    const pairs = [];
    let maxDistance = 0;
    for (let i = 0; i < odd.length; i++) {
      for (let j = i + 1; j < odd.length; j++) {
        const d = paths[i].dist.get(odd[j]);
        if (d === undefined) return []; // disconnected
        pairs.push([i, j, d]);
        if (d > maxDistance) maxDistance = d;
      }
    }
    // Maximise (maxDistance + 1 - d) over perfect matchings == minimise total distance.
    // Integer weights keep the blossom algorithm exact.
    const scale = 1e9 / (maxDistance + 1);
    const weighted = pairs.map(([i, j, d]) => [i, j, Math.round((maxDistance + 1 - d) * scale)]);
    const mate = maxWeightMatching(weighted, true);

    const doubled = [];
    for (let i = 0; i < odd.length; i++) {
      const j = mate[i];
      if (j <= i) continue;
      let v = odd[j];
      while (v !== odd[i]) {
        const u = paths[i].prev.get(v);
        doubled.push([u, v]);
        v = u;
      }
    }

    // If two matched paths share an edge, keep it only when it is used an odd number of times
    // (resolves the TODO/assert in double_edges.expand_edges; parity is all that matters).
    const counts = new Map();
    for (const [u, v] of doubled) {
      const k = u < v ? u + '|' + v : v + '|' + u;
      counts.set(k, (counts.get(k) || 0) + 1);
    }
    const result = [];
    for (const [u, v] of doubled) {
      const k = u < v ? u + '|' + v : v + '|' + u;
      if (counts.get(k) % 2 === 1) result.push([graph.get(u).node, graph.get(v).node]);
      counts.set(k, 0);
    }
    return result;
  }

  /** Cosine distance as computed by scipy.spatial.distance.cosine (including its clipping). */
  function cosineDistance(u, v) {
    const uv = u[0] * v[0] + u[1] * v[1];
    const uu = u[0] * u[0] + u[1] * u[1];
    const vv = v[0] * v[0] + v[1] * v[1];
    const d = 1.0 - uv / Math.sqrt(uu * vv);
    return Number.isNaN(d) ? d : Math.min(2, Math.max(0, d));
  }

  /**
   * Port of euler_path.euler_path. Builds a route over edges + doubleEdges that prefers
   * doubled edges and then the straightest continuation, backtracking to splice in loops.
   * Returns {path: [[nodeA, nodeB], ...], colours: [loopIndex, ...]} or null if disjoint.
   */
  function eulerPath(edges, doubleEdges) {
    if (!edges.length) return null;
    // Multigraph with insertion-ordered adjacency, mirroring nx.MultiGraph
    const adj = new Map();
    const nodeOf = new Map();
    let edgeCount = 0;
    const addEdge = (a, b) => {
      const ka = nodeKey(a), kb = nodeKey(b);
      if (!adj.has(ka)) { adj.set(ka, new Map()); nodeOf.set(ka, a); }
      if (!adj.has(kb)) { adj.set(kb, new Map()); nodeOf.set(kb, b); }
      adj.get(ka).set(kb, (adj.get(ka).get(kb) || 0) + 1);
      if (ka !== kb) adj.get(kb).set(ka, (adj.get(kb).get(ka) || 0) + 1);
      edgeCount++;
    };
    const removeEdge = (ka, kb) => {
      const c = adj.get(ka).get(kb);
      if (c > 1) {
        adj.get(ka).set(kb, c - 1);
        adj.get(kb).set(ka, c - 1);
      } else {
        adj.get(ka).delete(kb);
        adj.get(kb).delete(ka);
      }
      edgeCount--;
    };
    for (const [a, b] of edges) addEdge(a, b);
    for (const [a, b] of doubleEdges) addEdge(a, b);

    const first = adj.keys().next().value;
    let lastEdge = [first, adj.get(first).keys().next().value];
    const ordered = [lastEdge];
    removeEdge(lastEdge[0], lastEdge[1]);
    let insertionIndex = 1;

    while (edgeCount > 0) {
      let options = adj.get(lastEdge[1]);
      if (options.size === 0) {
        [insertionIndex, lastEdge] = backtrack(insertionIndex, ordered, adj);
        options = adj.get(lastEdge[1]);
      }
      let candidates = [...options.keys()];
      const doubled = candidates.filter((k) => options.get(k) > 1);
      if (doubled.length) candidates = doubled;
      if (!candidates.length) return null; // the graph is disjoint
      const next = chooseNextNode(lastEdge, candidates, nodeOf);
      removeEdge(lastEdge[1], next);
      lastEdge = [lastEdge[1], next];
      ordered.splice(insertionIndex, 0, lastEdge);
      insertionIndex++;
    }

    return {
      path: ordered.map(([a, b]) => [nodeOf.get(a), nodeOf.get(b)]),
      colours: separateLoops(ordered),
    };
  }

  function backtrack(insertionIndex, ordered, adj) {
    let lastEdge = ordered[insertionIndex - 1];
    while (insertionIndex > 0) {
      insertionIndex--;
      lastEdge = ordered[insertionIndex];
      if (adj.get(lastEdge[0]).size > 0) break;
    }
    lastEdge = insertionIndex === 0 ? [lastEdge[0], lastEdge[0]] : ordered[insertionIndex - 1];
    return [insertionIndex, lastEdge];
  }

  function chooseNextNode(lastEdge, candidates, nodeOf) {
    const a = nodeOf.get(lastEdge[0]);
    const b = nodeOf.get(lastEdge[1]);
    const current = [a[0] - b[0], a[1] - b[1]];
    let best = 0;
    let bestScore = Infinity;
    for (let i = 0; i < candidates.length; i++) {
      const c = nodeOf.get(candidates[i]);
      const score = cosineDistance(current, [b[0] - c[0], b[1] - c[1]]);
      if (Number.isNaN(score)) return candidates[i]; // np.argmin returns the first NaN
      if (score < bestScore) { bestScore = score; best = i; }
    }
    return candidates[best];
  }

  /** Port of euler_path.separate_loops: a colour index (0-19) for each edge of the route. */
  function separateLoops(ordered) {
    const nodes = ordered.map((e) => e[0]);
    const colourDict = new Map([[0, new Set()]]);
    let currentLoop = [];
    const colours = [];
    let loopNumber = 0;
    for (const node of nodes) {
      if (colourDict.get(loopNumber).has(node) && !currentLoop.slice(-LOOP_LENIENCE).includes(node)) {
        loopNumber = (loopNumber + 1) % ROUTE_COLOURS.length;
        currentLoop = [];
      }
      colours.push(loopNumber);
      currentLoop.push(node);
      if (!colourDict.has(loopNumber)) colourDict.set(loopNumber, new Set());
      colourDict.get(loopNumber).add(node);
    }
    // Make each loop end one short to avoid colours running into each other
    colours.push(loopNumber);
    return colours.slice(1);
  }

  function totalLength(path) {
    let total = 0;
    for (const [a, b] of path) total += distance(a, b);
    return total;
  }

  /** The whole pipeline used by the app's "Generate route" button. */
  function generateRoute(edges) {
    if (!edges.length) return { error: 'Cannot calculate a route for an empty network' };
    if (!isConnected(edges)) return { error: 'Error: disjoint graph. Make sure every edge is connected.' };
    const doubleEdges = chooseDoubleEdges(edges);
    const result = eulerPath(edges, doubleEdges);
    if (!result) return { error: 'Error: disjoint graph. Make sure every edge is connected.' };
    return { path: result.path, colours: result.colours, doubleEdges, length: totalLength(result.path) };
  }

  return {
    ROUTE_COLOURS,
    chooseDoubleEdges,
    eulerPath,
    separateLoops,
    maxWeightMatching,
    totalLength,
    isConnected,
    generateRoute,
  };
});
