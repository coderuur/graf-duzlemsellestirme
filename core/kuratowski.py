from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .dmp import dmp_planarity_test, is_planar_fast
from .graph import SimpleGraph, canonical_edge, node_sort_key


@dataclass
class KuratowskiAnalysis:
    is_planar: bool
    kuratowski_type: Optional[str] = None
    subgraph_nodes: list[Any] = field(default_factory=list)
    subgraph_edges: list[tuple[Any, Any]] = field(default_factory=list)
    core_nodes: list[Any] = field(default_factory=list)
    subgraph: Optional[SimpleGraph] = None


def _prune_low_degree_nodes(graph: SimpleGraph) -> None:
    changed = True
    while changed:
        changed = False
        to_remove = [n for n in graph.nodes() if graph.degree(n) < 2]
        if to_remove:
            graph.remove_nodes_from(to_remove)
            changed = True


def classify_kuratowski(subgraph: SimpleGraph) -> tuple[str, list[Any]]:
    reduced = subgraph.copy()
    _prune_low_degree_nodes(reduced)

    changed = True
    while changed:
        changed = False
        deg2_nodes = [n for n in reduced.nodes() if reduced.degree(n) == 2]
        for node in deg2_nodes:
            if not reduced.has_node(node) or reduced.degree(node) != 2:
                continue
            nbrs = reduced.sorted_neighbors(node)
            if len(nbrs) != 2:
                continue
            u, v = nbrs[0], nbrs[1]
            if u != v and not reduced.has_edge(u, v):
                reduced.add_edge(u, v)
            reduced.remove_node(node)
            changed = True
            break

    core_nodes = reduced.nodes()
    num_nodes = reduced.number_of_nodes()
    degrees = [reduced.degree(n) for n in core_nodes]

    if num_nodes == 5 and all(d == 4 for d in degrees):
        return "F5 (K5)", core_nodes
    if num_nodes == 6 and all(d == 3 for d in degrees):
        return "K3,3", core_nodes

    raise ValueError(
        f"Beklenmeyen Kuratowski çekirdek grafı: |V|={num_nodes}, dereceler={sorted(degrees)}"
    )


def extract_kuratowski_from_block(nonplanar_block: SimpleGraph) -> SimpleGraph:
    candidate = nonplanar_block.copy()
    _prune_low_degree_nodes(candidate)

    for u, v in list(candidate.edges()):
        if not candidate.has_edge(u, v):
            continue
        trial = candidate.copy()
        trial.remove_edge(u, v)
        _prune_low_degree_nodes(trial)
        if not is_planar_fast(trial):
            candidate = trial

    _prune_low_degree_nodes(candidate)
    return candidate


def extract_kuratowski_subgraph(graph: SimpleGraph) -> KuratowskiAnalysis:
    dmp_res = dmp_planarity_test(graph)
    if dmp_res.is_planar or dmp_res.nonplanar_block is None:
        return KuratowskiAnalysis(is_planar=True)

    k_sub = extract_kuratowski_from_block(dmp_res.nonplanar_block)
    k_type, core_nodes = classify_kuratowski(k_sub)

    sub_nodes = k_sub.nodes()
    sub_edges = [canonical_edge(u, v) for u, v in k_sub.edges()]
    sub_edges.sort(key=lambda e: (node_sort_key(e[0]), node_sort_key(e[1])))

    return KuratowskiAnalysis(
        is_planar=False,
        kuratowski_type=k_type,
        subgraph_nodes=sub_nodes,
        subgraph_edges=sub_edges,
        core_nodes=core_nodes,
        subgraph=k_sub,
    )
