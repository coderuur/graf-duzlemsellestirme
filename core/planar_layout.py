from __future__ import annotations

from collections import deque
import math
from typing import Any

from .dmp import dmp_planarity_test
from .geometry import Point2D, normalize_positions
from .graph import SimpleGraph, node_sort_key


class _DummyVertex:
    __slots__ = ("index",)

    def __init__(self, index: int) -> None:
        self.index = index

    def __hash__(self) -> int:
        return hash(("_dummy_v", self.index))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _DummyVertex) and self.index == other.index

    def __repr__(self) -> str:
        return f"Dummy({self.index})"


def _solve_linear_system_two_rhs(
    matrix: list[list[float]],
    rhs_x: list[float],
    rhs_y: list[float],
) -> tuple[list[float], list[float]]:
    n = len(matrix)
    if n == 0:
        return [], []

    aug = [row[:] + [rhs_x[i], rhs_y[i]] for i, row in enumerate(matrix)]

    for col in range(n):
        pivot_row = col
        max_val = abs(aug[col][col])
        for row in range(col + 1, n):
            val = abs(aug[row][col])
            if val > max_val:
                max_val = val
                pivot_row = row

        if max_val < 1e-15:
            raise ValueError("Tutte lineer denklem sistemi tekil (singular) çıktı.")

        if pivot_row != col:
            aug[col], aug[pivot_row] = aug[pivot_row], aug[col]

        pivot = aug[col][col]
        for row in range(col + 1, n):
            factor = aug[row][col] / pivot
            if abs(factor) < 1e-18:
                continue
            aug[row][col] = 0.0
            for j in range(col + 1, n + 2):
                aug[row][j] -= factor * aug[col][j]

    sol_x = [0.0] * n
    sol_y = [0.0] * n
    for i in range(n - 1, -1, -1):
        sum_x = aug[i][n]
        sum_y = aug[i][n + 1]
        row_i = aug[i]
        for j in range(i + 1, n):
            a_ij = row_i[j]
            if a_ij != 0.0:
                sum_x -= a_ij * sol_x[j]
                sum_y -= a_ij * sol_y[j]
        diag = row_i[i]
        sol_x[i] = sum_x / diag
        sol_y[i] = sum_y / diag

    return sol_x, sol_y


def _find_tree_center(tree: SimpleGraph) -> Any:
    remaining = tree.copy()
    while remaining.number_of_nodes() > 2:
        leaves = [n for n in remaining.nodes() if remaining.degree(n) <= 1]
        if not leaves:
            break
        remaining.remove_nodes_from(leaves)
    return remaining.nodes()[0]


def _layout_tree(tree: SimpleGraph) -> dict[Any, Point2D]:
    nodes = tree.nodes()
    n = len(nodes)
    if n == 0:
        return {}
    if n == 1:
        return {nodes[0]: (0.0, 0.0)}
    if n == 2:
        return {nodes[0]: (0.0, 0.0), nodes[1]: (1.0, 0.0)}

    root = _find_tree_center(tree)

    children: dict[Any, list[Any]] = {node: [] for node in nodes}
    depth: dict[Any, int] = {root: 0}
    order: list[Any] = [root]
    queue: deque[Any] = deque([root])
    visited: set[Any] = {root}

    while queue:
        u = queue.popleft()
        for v in tree.sorted_neighbors(u):
            if v not in visited:
                visited.add(v)
                depth[v] = depth[u] + 1
                children[u].append(v)
                order.append(v)
                queue.append(v)

    weight: dict[Any, float] = {}
    for u in reversed(order):
        if not children[u]:
            weight[u] = 1.0
        else:
            weight[u] = sum(weight[c] for c in children[u])

    positions: dict[Any, Point2D] = {}
    intervals: dict[Any, tuple[float, float]] = {root: (0.0, weight[root])}

    for u in order:
        left, right = intervals[u]
        positions[u] = ((left + right) / 2.0, float(depth[u]) * 1.15)
        cursor = left
        for c in children[u]:
            span = weight[c]
            intervals[c] = (cursor, cursor + span)
            cursor += span

    return positions


def _rotate_walk_to(walk: list[Any], vertex: Any) -> list[Any]:
    idx = walk.index(vertex)
    return walk[idx:] + walk[:idx]


def _merge_block_embeddings(
    block_embeddings: list[tuple[SimpleGraph, list[list[Any]]]],
) -> list[list[Any]]:
    if not block_embeddings:
        return []

    ordered = sorted(
        block_embeddings,
        key=lambda item: (-item[0].number_of_nodes(), -item[0].number_of_edges()),
    )

    base_block, base_faces = ordered[0]
    merged_faces: list[list[Any]] = [list(f) for f in base_faces]
    merged_nodes: set[Any] = set(base_block.nodes())
    remaining = list(ordered[1:])

    while remaining:
        attached_idx = None
        shared_vertex = None

        for idx, (blk, _faces) in enumerate(remaining):
            common = merged_nodes.intersection(blk.nodes())
            if common:
                attached_idx = idx
                shared_vertex = sorted(common, key=node_sort_key)[0]
                break

        if attached_idx is None or shared_vertex is None:
            raise RuntimeError("Bağlı bileşende blok-eklem ağacı birleştirilemedi.")

        blk, blk_faces = remaining.pop(attached_idx)

        host_candidates = [
            i for i, f in enumerate(merged_faces) if shared_vertex in f
        ]
        host_idx = max(host_candidates, key=lambda i: len(merged_faces[i]))

        guest_candidates = [
            i for i, f in enumerate(blk_faces) if shared_vertex in f
        ]
        guest_idx = max(guest_candidates, key=lambda i: len(blk_faces[i]))

        host_rot = _rotate_walk_to(merged_faces[host_idx], shared_vertex)
        guest_rot = _rotate_walk_to(blk_faces[guest_idx], shared_vertex)

        merged_faces[host_idx] = host_rot + guest_rot
        for i, f in enumerate(blk_faces):
            if i != guest_idx:
                merged_faces.append(list(f))

        merged_nodes.update(blk.nodes())

    return merged_faces


def _build_simple_triangulation(
    comp: SimpleGraph,
    faces: list[list[Any]],
) -> tuple[SimpleGraph, list[tuple[list[Any], int]]]:
    tri_graph = comp.copy()
    tri_faces: list[tuple[list[Any], int]] = []
    dummy_counter = 0

    def next_dummy() -> _DummyVertex:
        nonlocal dummy_counter
        v = _DummyVertex(dummy_counter)
        dummy_counter += 1
        return v

    for raw_face in faces:
        face = list(raw_face)
        if len(face) < 3:
            continue

        while len(set(face)) < len(face):
            counts: dict[Any, int] = {}
            for v in face:
                counts[v] = counts.get(v, 0) + 1

            L = len(face)
            clipped = False
            for idx, v in enumerate(face):
                if counts[v] > 1:
                    prev_v = face[(idx - 1) % L]
                    next_v = face[(idx + 1) % L]
                    if prev_v != next_v:
                        m = next_dummy()
                        tri_graph.add_node(m)
                        tri_graph.add_edge(m, prev_v)
                        tri_graph.add_edge(m, v)
                        tri_graph.add_edge(m, next_v)
                        tri_faces.append(([prev_v, v, m], 3))
                        tri_faces.append(([v, next_v, m], 3))
                        face[idx] = m
                        clipped = True
                        break
            if not clipped:
                break

        length = len(face)
        if length == 3:
            tri_faces.append((list(face), 3))
        else:
            center = next_dummy()
            tri_graph.add_node(center)
            for i in range(length):
                u = face[i]
                v = face[(i + 1) % length]
                tri_graph.add_edge(center, u)
                tri_faces.append(([u, v, center], length))

    return tri_graph, tri_faces


def _min_normalized_node_distance(
    positions: dict[Any, Point2D],
    nodes: list[Any],
) -> float:
    if len(nodes) < 2:
        return 1.0
    xs = [positions[n][0] for n in nodes]
    ys = [positions[n][1] for n in nodes]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    if span < 1e-12:
        return 0.0

    min_d = float("inf")
    for i in range(len(nodes)):
        x1, y1 = positions[nodes[i]]
        for j in range(i + 1, len(nodes)):
            x2, y2 = positions[nodes[j]]
            d = math.hypot(x2 - x1, y2 - y1)
            if d < min_d:
                min_d = d
    return min_d / span


def _select_candidate_outer_triangles(
    tri_faces: list[tuple[list[Any], int]],
    original_nodes: set[Any],
    max_candidates: int = 8,
) -> list[list[Any]]:
    scored: list[tuple[tuple[int, int, int], list[Any]]] = []
    for idx, (face, source_face_len) in enumerate(tri_faces):
        orig_count = sum(1 for v in face if v in original_nodes)
        scored.append(((orig_count, source_face_len, -idx), face))

    by_orig = sorted(scored, key=lambda item: item[0], reverse=True)
    by_face_len = sorted(
        scored,
        key=lambda item: (item[0][1], item[0][0], item[0][2]),
        reverse=True,
    )

    candidates: list[list[Any]] = []
    seen_keys: set[tuple[Any, ...]] = set()
    for pool in (by_orig[:max_candidates], by_face_len[:max_candidates]):
        for _, face in pool:
            key = tuple(face)
            if key not in seen_keys:
                seen_keys.add(key)
                candidates.append(face)
            if len(candidates) >= max_candidates:
                break
        if len(candidates) >= max_candidates:
            break

    return candidates


def _tutte_barycentric_embed(
    tri_graph: SimpleGraph,
    outer_triangle: list[Any],
) -> dict[Any, Point2D]:
    a, b, c = outer_triangle[0], outer_triangle[1], outer_triangle[2]
    outer_pos: dict[Any, Point2D] = {
        a: (0.0, 0.0),
        b: (1.0, 0.0),
        c: (0.5, math.sqrt(3.0) / 2.0),
    }
    outer_set = {a, b, c}

    interior_nodes = [n for n in tri_graph.nodes() if n not in outer_set]
    m = len(interior_nodes)
    if m == 0:
        return outer_pos

    index_of = {node: i for i, node in enumerate(interior_nodes)}

    matrix: list[list[float]] = [[0.0] * m for _ in range(m)]
    rhs_x: list[float] = [0.0] * m
    rhs_y: list[float] = [0.0] * m

    for i, v in enumerate(interior_nodes):
        nbrs = tri_graph.neighbors(v)
        matrix[i][i] = float(len(nbrs))
        for u in nbrs:
            if u in outer_set:
                ox, oy = outer_pos[u]
                rhs_x[i] += ox
                rhs_y[i] += oy
            else:
                j = index_of[u]
                matrix[i][j] = -1.0

    sol_x, sol_y = _solve_linear_system_two_rhs(matrix, rhs_x, rhs_y)

    positions: dict[Any, Point2D] = dict(outer_pos)
    for i, node in enumerate(interior_nodes):
        positions[node] = (sol_x[i], sol_y[i])
    return positions


def _layout_connected_planar_component(comp: SimpleGraph) -> dict[Any, Point2D]:
    nodes = comp.nodes()
    v = len(nodes)
    e = comp.number_of_edges()

    if v == 0:
        return {}
    if v == 1:
        return {nodes[0]: (0.0, 0.0)}
    if v == 2:
        return {nodes[0]: (0.0, 0.0), nodes[1]: (1.0, 0.0)}
    if v == 3:
        if e == 3:
            return {
                nodes[0]: (0.0, 0.0),
                nodes[1]: (1.0, 0.0),
                nodes[2]: (0.5, -math.sqrt(3.0) / 2.0),
            }
        return _layout_tree(comp)

    if e == v - 1:
        return _layout_tree(comp)

    dmp_res = dmp_planarity_test(comp)
    if not dmp_res.is_planar:
        raise ValueError("Tutte düzlemsel yerleşimi yalnızca düzlemsel graflara uygulanabilir.")

    merged_faces = _merge_block_embeddings(dmp_res.block_embeddings)
    tri_graph, tri_faces = _build_simple_triangulation(comp, merged_faces)

    max_cands = 8 if tri_graph.number_of_nodes() <= 45 else 3
    candidates = _select_candidate_outer_triangles(
        tri_faces, set(nodes), max_candidates=max_cands
    )

    best_pos: dict[Any, Point2D] = {}
    best_min_dist = -1.0
    for outer_tri in candidates:
        full_pos = _tutte_barycentric_embed(tri_graph, outer_tri)
        orig_pos = {node: (full_pos[node][0], -full_pos[node][1]) for node in nodes}
        min_dist = _min_normalized_node_distance(orig_pos, nodes)
        if min_dist > best_min_dist:
            best_min_dist = min_dist
            best_pos = orig_pos

    return best_pos


def compute_planar_layout(
    graph: SimpleGraph,
    width: float = 820.0,
    height: float = 560.0,
    padding: float = 65.0,
) -> dict[Any, Point2D]:
    if graph.number_of_nodes() == 0:
        return {}

    dmp_res = dmp_planarity_test(graph)
    if not dmp_res.is_planar:
        raise ValueError("Düzlemsel yerleşim yalnızca planar graflar için hesaplanabilir.")

    components = graph.connected_components()
    components.sort(
        key=lambda comp: (-len(comp), node_sort_key(min(comp, key=node_sort_key)))
    )

    if len(components) == 1:
        local_pos = _layout_connected_planar_component(graph)
        return normalize_positions(local_pos, width=width, height=height, padding=padding)

    combined: dict[Any, Point2D] = {}
    cursor_x = 0.0
    component_gap = 0.65

    for comp_nodes in components:
        sub = graph.subgraph(comp_nodes)
        local_pos = _layout_connected_planar_component(sub)

        xs = [p[0] for p in local_pos.values()]
        ys = [p[1] for p in local_pos.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span_x = max_x - min_x
        span_y = max_y - min_y
        max_span = max(span_x, span_y)

        target_extent = max(0.7, math.sqrt(len(comp_nodes)))
        scale = (target_extent / max_span) if max_span > 1e-12 else 1.0

        comp_w = span_x * scale if max_span > 1e-12 else 0.4
        center_y = (min_y + max_y) / 2.0

        for node, (x, y) in local_pos.items():
            placed_x = cursor_x + (x - min_x) * scale
            placed_y = (y - center_y) * scale
            combined[node] = (placed_x, placed_y)

        cursor_x += comp_w + component_gap

    return normalize_positions(combined, width=width, height=height, padding=padding)
