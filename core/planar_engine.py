from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from .dmp import dmp_planarity_test, is_planar_fast
from .graph import SimpleGraph, canonical_edge, node_sort_key
from .kuratowski import (
    KuratowskiAnalysis,
    classify_kuratowski,
    extract_kuratowski_subgraph,
)


def sanitize_simple_graph(graph: SimpleGraph) -> SimpleGraph:
    return graph.copy()


@dataclass
class PlanarizationStep:
    step_number: int
    kuratowski_type: str
    subgraph_nodes: list[Any]
    subgraph_edges: list[tuple[Any, Any]]
    core_nodes: list[Any]
    removed_edge: tuple[Any, Any]
    endpoint_degrees: tuple[int, int]
    endpoint_degree_sum: int
    was_bridge: bool


@dataclass
class PlanarizationResult:
    original_graph: SimpleGraph
    planar_graph: SimpleGraph
    steps: list[PlanarizationStep]
    removed_edges: list[tuple[Any, Any]]
    is_planar: bool


@dataclass
class DegreeComparisonRow:
    node: Any
    original_degree: int
    planar_degree: int
    delta: int


@dataclass
class EulerCheckResult:
    num_nodes: int
    num_edges: int
    max_planar_edges: Optional[int]
    satisfied: bool
    formula_text: str


def analyze_planarity(graph: SimpleGraph) -> KuratowskiAnalysis:
    return extract_kuratowski_subgraph(graph)


def select_edge_to_remove(
    graph: SimpleGraph,
    kuratowski_subgraph: SimpleGraph,
) -> tuple[tuple[Any, Any], bool]:
    candidates = sorted(
        {canonical_edge(u, v) for u, v in kuratowski_subgraph.edges()},
        key=lambda e: (node_sort_key(e[0]), node_sort_key(e[1])),
    )
    if not candidates:
        raise ValueError("Kuratowski alt grafında koparılacak aday kenar bulunamadı.")

    bridge_set = set(graph.find_bridges())
    non_bridge_candidates = [edge for edge in candidates if edge not in bridge_set]
    pool = non_bridge_candidates if non_bridge_candidates else candidates

    chosen = min(
        pool,
        key=lambda edge: (
            -(graph.degree(edge[0]) + graph.degree(edge[1])),
            node_sort_key(edge[0]),
            node_sort_key(edge[1]),
        ),
    )
    return chosen, (chosen in bridge_set)


def planarization_step(
    graph: SimpleGraph,
    step_number: int = 1,
) -> tuple[SimpleGraph, Optional[PlanarizationStep]]:
    current = graph.copy()
    analysis = analyze_planarity(current)
    if analysis.is_planar or analysis.subgraph is None:
        return current, None

    edge, was_bridge = select_edge_to_remove(current, analysis.subgraph)
    u, v = edge
    deg_u = current.degree(u)
    deg_v = current.degree(v)

    current.remove_edge(u, v)

    step = PlanarizationStep(
        step_number=step_number,
        kuratowski_type=analysis.kuratowski_type or "Bilinmeyen",
        subgraph_nodes=analysis.subgraph_nodes,
        subgraph_edges=analysis.subgraph_edges,
        core_nodes=analysis.core_nodes,
        removed_edge=edge,
        endpoint_degrees=(deg_u, deg_v),
        endpoint_degree_sum=deg_u + deg_v,
        was_bridge=was_bridge,
    )
    return current, step


def planarize_graph(graph: SimpleGraph) -> PlanarizationResult:
    original = graph.copy()
    current = original.copy()
    steps: list[PlanarizationStep] = []
    removed_edges: list[tuple[Any, Any]] = []

    step_idx = 1
    while True:
        next_graph, step = planarization_step(current, step_number=step_idx)
        if step is None:
            break
        current = next_graph
        steps.append(step)
        removed_edges.append(step.removed_edge)
        step_idx += 1

    is_planar_final = is_planar_fast(current)
    return PlanarizationResult(
        original_graph=original,
        planar_graph=current,
        steps=steps,
        removed_edges=removed_edges,
        is_planar=is_planar_final,
    )


def compute_degree_comparison(
    original_graph: SimpleGraph,
    planar_graph: SimpleGraph,
) -> list[DegreeComparisonRow]:
    all_nodes = sorted(
        set(original_graph.nodes()) | set(planar_graph.nodes()),
        key=node_sort_key,
    )
    rows: list[DegreeComparisonRow] = []
    for node in all_nodes:
        orig_deg = original_graph.degree(node) if node in original_graph else 0
        plan_deg = planar_graph.degree(node) if node in planar_graph else 0
        rows.append(
            DegreeComparisonRow(
                node=node,
                original_degree=orig_deg,
                planar_degree=plan_deg,
                delta=plan_deg - orig_deg,
            )
        )
    return rows


def check_euler_inequality(graph: SimpleGraph) -> EulerCheckResult:
    v = graph.number_of_nodes()
    e = graph.number_of_edges()

    if v < 3:
        return EulerCheckResult(
            num_nodes=v,
            num_edges=e,
            max_planar_edges=None,
            satisfied=True,
            formula_text=f"|V| = {v} < 3 (Daima düzlemsel)",
        )

    limit = 3 * v - 6
    satisfied = e <= limit
    if satisfied:
        text = f"E = {e} <= 3({v}) - 6 = {limit} (Sağlandı)"
    else:
        text = f"E = {e} > 3({v}) - 6 = {limit} (İhlal — Kesinlikle düzlemsel değil)"

    return EulerCheckResult(
        num_nodes=v,
        num_edges=e,
        max_planar_edges=limit,
        satisfied=satisfied,
        formula_text=text,
    )


def graph_to_json_dict(
    graph: SimpleGraph,
    positions: Optional[dict[Any, tuple[float, float]]] = None,
) -> dict[str, Any]:
    pos = positions or {}
    nodes_data = []
    for node in graph.nodes():
        x, y = pos.get(node, (0.0, 0.0))
        nodes_data.append({"id": str(node), "x": float(x), "y": float(y)})

    edges_data = [[str(u), str(v)] for u, v in graph.edges()]
    return {
        "format": "graf_duzlemsellestirme_v1",
        "nodes": nodes_data,
        "edges": edges_data,
    }


def graph_from_json_dict(
    data: dict[str, Any],
) -> tuple[SimpleGraph, dict[str, tuple[float, float]]]:
    if not isinstance(data, dict) or "nodes" not in data or "edges" not in data:
        raise ValueError(
            "Geçersiz JSON graf formatı: 'nodes' ve 'edges' alanları gerekli."
        )

    graph = SimpleGraph()
    positions: dict[str, tuple[float, float]] = {}

    for item in data["nodes"]:
        if isinstance(item, dict):
            node_id = str(item["id"])
            x = float(item.get("x", 0.0))
            y = float(item.get("y", 0.0))
        else:
            node_id = str(item)
            x, y = 0.0, 0.0
        graph.add_node(node_id)
        positions[node_id] = (x, y)

    for edge in data["edges"]:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2:
            continue
        u, v = str(edge[0]), str(edge[1])
        if u == v:
            continue
        if u not in graph:
            graph.add_node(u)
            positions[u] = (0.0, 0.0)
        if v not in graph:
            graph.add_node(v)
            positions[v] = (0.0, 0.0)
        graph.add_edge(u, v)

    return graph, positions


__all__ = [
    "DegreeComparisonRow",
    "EulerCheckResult",
    "KuratowskiAnalysis",
    "PlanarizationResult",
    "PlanarizationStep",
    "analyze_planarity",
    "canonical_edge",
    "check_euler_inequality",
    "classify_kuratowski",
    "compute_degree_comparison",
    "dmp_planarity_test",
    "graph_from_json_dict",
    "graph_to_json_dict",
    "node_sort_key",
    "planarization_step",
    "planarize_graph",
    "sanitize_simple_graph",
    "select_edge_to_remove",
]
