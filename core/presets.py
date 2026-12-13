from __future__ import annotations

import math
import random
from typing import Optional

from .geometry import Point2D, normalize_positions
from .graph import SimpleGraph

PRESET_NAMES: list[str] = [
    "K5 (F5)",
    "K3,3",
    "Petersen Grafı",
    "K6",
    "K4,4",
    "K5 + K3,3 Birleşik",
    "Rastgele Graf",
]


def _regular_polygon_positions(
    nodes: list[str],
    cx: float = 0.0,
    cy: float = 0.0,
    radius: float = 1.0,
    start_angle_deg: float = -90.0,
) -> dict[str, Point2D]:
    n = len(nodes)
    pos: dict[str, Point2D] = {}
    start_rad = math.radians(start_angle_deg)
    for i, node in enumerate(nodes):
        angle = start_rad + 2.0 * math.pi * i / n
        pos[node] = (cx + radius * math.cos(angle), cy + radius * math.sin(angle))
    return pos


def _bipartite_positions(
    top_nodes: list[str],
    bottom_nodes: list[str],
    cx: float = 0.0,
    cy: float = 0.0,
    width: float = 2.0,
    height: float = 1.3,
) -> dict[str, Point2D]:
    pos: dict[str, Point2D] = {}

    def place_row(row_nodes: list[str], y: float) -> None:
        count = len(row_nodes)
        if count == 1:
            pos[row_nodes[0]] = (cx, y)
            return
        step = width / (count - 1)
        left = cx - width / 2.0
        for idx, node in enumerate(row_nodes):
            pos[node] = (left + idx * step, y)

    place_row(top_nodes, cy - height / 2.0)
    place_row(bottom_nodes, cy + height / 2.0)
    return pos


def create_random_graph(
    num_nodes: int = 9,
    edge_density: float = 0.55,
    seed: Optional[int] = None,
    width: float = 640.0,
    height: float = 480.0,
    padding: float = 65.0,
) -> tuple[SimpleGraph, dict[str, Point2D]]:
    n = max(3, min(30, int(num_nodes)))
    p = max(0.0, min(1.0, float(edge_density)))
    rng = random.Random(seed)

    graph = SimpleGraph()
    nodes = [f"V{i}" for i in range(n)]
    graph.add_nodes_from(nodes)

    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < p:
                graph.add_edge(nodes[i], nodes[j])

    raw_pos = _regular_polygon_positions(nodes, radius=1.0)
    positions = normalize_positions(raw_pos, width=width, height=height, padding=padding)
    return graph, positions


def create_preset_graph(
    preset_name: str,
    width: float = 640.0,
    height: float = 480.0,
    padding: float = 65.0,
    random_nodes: int = 9,
    random_density: float = 0.55,
    seed: Optional[int] = None,
) -> tuple[SimpleGraph, dict[str, Point2D]]:
    graph = SimpleGraph()

    if preset_name == "K5 (F5)":
        nodes = [f"V{i}" for i in range(5)]
        graph.add_nodes_from(nodes)
        for i in range(5):
            for j in range(i + 1, 5):
                graph.add_edge(nodes[i], nodes[j])
        raw_pos = _regular_polygon_positions(nodes, radius=1.0)

    elif preset_name == "K3,3":
        top = [f"V{i}" for i in range(3)]
        bottom = [f"V{i}" for i in range(3, 6)]
        graph.add_nodes_from(top + bottom)
        for u in top:
            for v in bottom:
                graph.add_edge(u, v)
        raw_pos = _bipartite_positions(top, bottom, width=2.2, height=1.4)

    elif preset_name == "Petersen Grafı":
        outer = [f"V{i}" for i in range(5)]
        inner = [f"V{i}" for i in range(5, 10)]
        graph.add_nodes_from(outer + inner)
        for i in range(5):
            graph.add_edge(outer[i], outer[(i + 1) % 5])
            graph.add_edge(outer[i], inner[i])
            graph.add_edge(inner[i], inner[(i + 2) % 5])
        raw_pos = _regular_polygon_positions(outer, radius=1.0)
        raw_pos.update(_regular_polygon_positions(inner, radius=0.48))

    elif preset_name == "K6":
        nodes = [f"V{i}" for i in range(6)]
        graph.add_nodes_from(nodes)
        for i in range(6):
            for j in range(i + 1, 6):
                graph.add_edge(nodes[i], nodes[j])
        raw_pos = _regular_polygon_positions(nodes, radius=1.0)

    elif preset_name == "K4,4":
        top = [f"V{i}" for i in range(4)]
        bottom = [f"V{i}" for i in range(4, 8)]
        graph.add_nodes_from(top + bottom)
        for u in top:
            for v in bottom:
                graph.add_edge(u, v)
        raw_pos = _bipartite_positions(top, bottom, width=2.6, height=1.4)

    elif preset_name == "K5 + K3,3 Birleşik":
        k5_nodes = [f"V{i}" for i in range(5)]
        k33_top = [f"V{i}" for i in range(5, 8)]
        k33_bot = [f"V{i}" for i in range(8, 11)]
        graph.add_nodes_from(k5_nodes + k33_top + k33_bot)
        for i in range(5):
            for j in range(i + 1, 5):
                graph.add_edge(k5_nodes[i], k5_nodes[j])
        for u in k33_top:
            for v in k33_bot:
                graph.add_edge(u, v)

        raw_pos = _regular_polygon_positions(k5_nodes, cx=-1.55, cy=0.0, radius=0.95)
        raw_pos.update(
            _bipartite_positions(k33_top, k33_bot, cx=1.55, cy=0.0, width=1.8, height=1.35)
        )

    elif preset_name == "Rastgele Graf":
        return create_random_graph(
            num_nodes=random_nodes,
            edge_density=random_density,
            seed=seed,
            width=width,
            height=height,
            padding=padding,
        )

    else:
        raise ValueError(f"Bilinmeyen hazır graf adı: {preset_name}")

    positions = normalize_positions(raw_pos, width=width, height=height, padding=padding)
    return graph, positions
