// Tests for the web app's route algorithms (javascript_version/route.js).
// Run with: node --test tests/route.test.js
const test = require('node:test');
const assert = require('node:assert');
const R = require('../javascript_version/route.js');

const undirected = (edges) => edges.map(([a, b]) => [String(a), String(b)].sort().join('|')).sort();

function degrees(edges) {
  const d = new Map();
  for (const [a, b] of edges) for (const n of [a, b]) d.set(String(n), (d.get(String(n)) || 0) + 1);
  return d;
}

// Small deterministic PRNG so failures are reproducible
function rng(seed) {
  return () => ((seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296);
}

function randomConnectedGraph(rand, n) {
  const pts = [];
  const seen = new Set();
  while (pts.length < n) {
    const p = [Math.floor(rand() * 1000), Math.floor(rand() * 1000)];
    if (!seen.has(String(p))) { seen.add(String(p)); pts.push(p); }
  }
  const edges = [];
  const used = new Set();
  const add = (a, b) => {
    const k = [String(a), String(b)].sort().join('|');
    if (a !== b && !used.has(k)) { used.add(k); edges.push([a, b]); }
  };
  for (let i = 1; i < n; i++) add(pts[Math.floor(rand() * i)], pts[i]);
  for (let i = 0; i < n / 2; i++) add(pts[Math.floor(rand() * n)], pts[Math.floor(rand() * n)]);
  return edges;
}

test('kite: chooses the same double edges as the Python version', () => {
  const edges = [[[244, 313], [309, 421]], [[309, 421], [420, 359]], [[420, 359], [244, 313]],
    [[244, 313], [350, 237]], [[350, 237], [420, 359]], [[350, 237], [557, 134]]];
  assert.deepStrictEqual(undirected(R.chooseDoubleEdges(edges)),
    undirected([[[244, 313], [420, 359]], [[350, 237], [557, 134]]]));
});

test('every odd node is matched (regression for the furthest pair being skipped)', () => {
  const edges = [[[885, 992], [217, 989]], [[560, 811], [651, 137]], [[885, 992], [411, 669]], [[560, 811], [885, 992]]];
  const doubled = R.chooseDoubleEdges(edges);
  assert.strictEqual(doubled.length, edges.length);
  for (const d of degrees(edges.concat(doubled)).values()) assert.strictEqual(d % 2, 0);
});

test('euler path backtracks to cover every edge (same as Python test_backtrack)', () => {
  const { path, colours } = R.eulerPath([[[0, 1], [0, 2]], [[0, 0], [0, 1]]], [[[0, 0], [0, 1]]]);
  assert.deepStrictEqual(path, [[[0, 1], [0, 0]], [[0, 0], [0, 1]], [[0, 1], [0, 2]]]);
  assert.strictEqual(colours.length, path.length);
});

test('euler path goes straight where it can (same as Python test_direction)', () => {
  const edges = [[[0, 0], [0, 1]], [[0, 1], [0, 10]], [[0, 1], [1, 1]]];
  const { path } = R.eulerPath(edges, edges);
  assert.deepStrictEqual(path, [[[0, 0], [0, 1]], [[0, 1], [0, 10]], [[0, 10], [0, 1]],
    [[0, 1], [1, 1]], [[1, 1], [0, 1]], [[0, 1], [0, 0]]]);
});

test('disjoint and empty graphs are reported as errors', () => {
  assert.match(R.generateRoute([[[0, 0], [0, 1]], [[5, 5], [5, 6]]]).error, /disjoint/);
  assert.match(R.generateRoute([]).error, /empty/);
});

test('matching is optimal (brute force on small graphs)', () => {
  const rand = rng(7);
  function best(n, w, used = 0) {
    let i = 0;
    while (i < n && (used >> i) & 1) i++;
    if (i === n) return 0;
    let b = -Infinity;
    for (let j = i + 1; j < n; j++) if (!((used >> j) & 1)) b = Math.max(b, w[i][j] + best(n, w, used | (1 << i) | (1 << j)));
    return b;
  }
  for (let t = 0; t < 200; t++) {
    const n = 2 * (1 + Math.floor(rand() * 5));
    const w = Array.from({ length: n }, () => new Array(n).fill(0));
    const edges = [];
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      w[i][j] = w[j][i] = 1 + Math.floor(rand() * 20);
      edges.push([i, j, w[i][j]]);
    }
    const mate = R.maxWeightMatching(edges, true);
    let total = 0;
    for (let v = 0; v < n; v++) {
      assert.ok(mate[v] >= 0, 'perfect matching');
      if (mate[v] > v) total += w[v][mate[v]];
    }
    assert.strictEqual(total, best(n, w));
  }
});

test('random graphs give a closed route that covers every edge once or twice', () => {
  const rand = rng(42);
  for (let t = 0; t < 150; t++) {
    const edges = randomConnectedGraph(rand, 2 + Math.floor(rand() * 40));
    const { path, colours, error } = R.generateRoute(edges);
    assert.strictEqual(error, undefined);
    assert.strictEqual(colours.length, path.length);
    for (let i = 0; i < path.length; i++) {
      assert.deepStrictEqual(path[i][1], path[(i + 1) % path.length][0], 'route is contiguous and closed');
    }
    const counts = new Map();
    for (const k of undirected(path)) counts.set(k, (counts.get(k) || 0) + 1);
    for (const k of undirected(edges)) assert.ok(counts.get(k) === 1 || counts.get(k) === 2, `edge ${k} covered`);
    assert.strictEqual(counts.size, edges.length, 'no edges outside the graph');
  }
});
