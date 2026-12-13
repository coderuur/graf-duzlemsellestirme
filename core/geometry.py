from __future__ import annotations

import math
from typing import Any

from .graph import SimpleGraph, canonical_edge, node_sort_key

Point2D = tuple[float, float]


def orientation(p: Point2D, q: Point2D, r: Point2D, eps: float = 1e-9) -> int:
    cross = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if cross > eps:
        return 1
    if cross < -eps:
        return -1
    return 0


def on_segment(p: Point2D, q: Point2D, r: Point2D, eps: float = 1e-9) -> bool:
    return (
        min(p[0], r[0]) - eps <= q[0] <= max(p[0], r[0]) + eps
        and min(p[1], r[1]) - eps <= q[1] <= max(p[1], r[1]) + eps
    )


def segments_intersect(
    p1: Point2D,
    q1: Point2D,
    p2: Point2D,
    q2: Point2D,
    eps: float = 1e-9,
) -> bool:
    o1 = orientation(p1, q1, p2, eps)
    o2 = orientation(p1, q1, q2, eps)
    o3 = orientation(p2, q2, p1, eps)
    o4 = orientation(p2, q2, q1, eps)

    if o1 != o2 and o3 != o4:
        return True

    if o1 == 0 and on_segment(p1, p2, q1, eps):
        return True
    if o2 == 0 and on_segment(p1, q2, q1, eps):
        return True
    if o3 == 0 and on_segment(p2, p1, q2, eps):
        return True
    if o4 == 0 and on_segment(p2, q1, q2, eps):
        return True

    return False


def find_edge_crossings(
    graph: SimpleGraph,
    positions: dict[Any, Point2D],
    eps: float = 1e-9,
) -> list[tuple[tuple[Any, Any], tuple[Any, Any]]]:
    edges = [canonical_edge(u, v) for u, v in graph.edges() if u != v]
    crossings: list[tuple[tuple[Any, Any], tuple[Any, Any]]] = []
    num_edges = len(edges)

    for i in range(num_edges):
        u1, v1 = edges[i]
        if u1 not in positions or v1 not in positions:
            continue
        p1, q1 = positions[u1], positions[v1]
        for j in range(i + 1, num_edges):
            u2, v2 = edges[j]
            if u1 == u2 or u1 == v2 or v1 == u2 or v1 == v2:
                continue
            if u2 not in positions or v2 not in positions:
                continue
            p2, q2 = positions[u2], positions[v2]
            if segments_intersect(p1, q1, p2, q2, eps=eps):
                crossings.append(((u1, v1), (u2, v2)))

    return crossings


def count_edge_crossings(
    graph: SimpleGraph,
    positions: dict[Any, Point2D],
    eps: float = 1e-9,
) -> int:
    return len(find_edge_crossings(graph, positions, eps=eps))


def find_node_overlaps(
    positions: dict[Any, Point2D],
    min_distance: float = 1.0,
) -> list[tuple[Any, Any, float]]:
    nodes = sorted(positions.keys(), key=node_sort_key)
    overlaps: list[tuple[Any, Any, float]] = []
    for i in range(len(nodes)):
        n1 = nodes[i]
        x1, y1 = positions[n1]
        for j in range(i + 1, len(nodes)):
            n2 = nodes[j]
            x2, y2 = positions[n2]
            dist = math.hypot(x2 - x1, y2 - y1)
            if dist < min_distance:
                overlaps.append((n1, n2, dist))
    return overlaps


def normalize_positions(
    positions: dict[Any, Point2D],
    width: float = 640.0,
    height: float = 480.0,
    padding: float = 65.0,
) -> dict[Any, Point2D]:
    if not positions:
        return {}

    if len(positions) == 1:
        only_node = next(iter(positions))
        return {only_node: (width / 2.0, height / 2.0)}

    xs = [float(p[0]) for p in positions.values()]
    ys = [float(p[1]) for p in positions.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    span_x = max_x - min_x
    span_y = max_y - min_y

    usable_w = max(10.0, width - 2.0 * padding)
    usable_h = max(10.0, height - 2.0 * padding)

    if span_x < 1e-12 and span_y < 1e-12:
        ordered = sorted(positions.keys(), key=node_sort_key)
        radius = min(usable_w, usable_h) * 0.35
        cx, cy = width / 2.0, height / 2.0
        result: dict[Any, Point2D] = {}
        for idx, node in enumerate(ordered):
            angle = 2.0 * math.pi * idx / len(ordered)
            result[node] = (cx + radius * math.cos(angle), cy + radius * math.sin(angle))
        return result

    scale_x = usable_w / span_x if span_x > 1e-12 else float("inf")
    scale_y = usable_h / span_y if span_y > 1e-12 else float("inf")
    scale = min(scale_x, scale_y)

    scaled_w = span_x * scale
    scaled_h = span_y * scale
    offset_x = (width - scaled_w) / 2.0
    offset_y = (height - scaled_h) / 2.0

    normalized: dict[Any, Point2D] = {}
    for node, (x, y) in positions.items():
        nx_coord = offset_x + (float(x) - min_x) * scale
        ny_coord = offset_y + (float(y) - min_y) * scale
        normalized[node] = (nx_coord, ny_coord)

    return normalized
