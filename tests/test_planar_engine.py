from __future__ import annotations

from pathlib import Path
import random

import pytest

from core.dmp import dmp_planarity_test, is_planar_fast
from core.geometry import (
    count_edge_crossings,
    find_node_overlaps,
    segments_intersect,
)
from core.graph import SimpleGraph
from core.kuratowski import classify_kuratowski
from core.planar_engine import (
    analyze_planarity,
    check_euler_inequality,
    compute_degree_comparison,
    graph_from_json_dict,
    graph_to_json_dict,
    planarize_graph,
    select_edge_to_remove,
)
from core.planar_layout import compute_planar_layout
from core.presets import create_preset_graph, create_random_graph


def _make_complete_graph(n: int, prefix: str = "V") -> SimpleGraph:
    g = SimpleGraph()
    nodes = [f"{prefix}{i}" for i in range(n)]
    g.add_nodes_from(nodes)
    for i in range(n):
        for j in range(i + 1, n):
            g.add_edge(nodes[i], nodes[j])
    return g


def _make_cube_q3() -> SimpleGraph:
    g = SimpleGraph()
    for mask in range(8):
        for bit in range(3):
            nbr = mask ^ (1 << bit)
            g.add_edge(f"Q{mask}", f"Q{nbr}")
    return g


def _make_octahedron() -> SimpleGraph:
    g = SimpleGraph()
    opposite = {(0, 5), (1, 3), (2, 4)}
    for i in range(6):
        for j in range(i + 1, 6):
            if (i, j) not in opposite:
                g.add_edge(f"O{i}", f"O{j}")
    return g


def _make_balanced_tree(branching: int = 2, height: int = 3) -> SimpleGraph:
    g = SimpleGraph()
    next_id = 1
    current_level = ["T0"]
    g.add_node("T0")
    for _ in range(height):
        next_level: list[str] = []
        for parent in current_level:
            for _ in range(branching):
                child = f"T{next_id}"
                next_id += 1
                g.add_edge(parent, child)
                next_level.append(child)
        current_level = next_level
    return g


def _make_articulated_compound_planar() -> SimpleGraph:
    g = SimpleGraph()
    for i in range(4):
        for j in range(i + 1, 4):
            g.add_edge(f"A{i}", f"A{j}")
    g.add_edges_from([("A0", "B1"), ("B1", "B2"), ("B2", "B3"), ("B3", "A0")])
    g.add_edges_from([("B2", "C0"), ("C0", "C1"), ("C1", "C2"), ("C2", "C0")])
    g.add_edges_from([("C1", "L1"), ("L1", "L2"), ("A2", "L3")])
    return g


def test_planar_graphs_dmp_and_tutte_zero_crossings() -> None:
    cycle8 = SimpleGraph([(f"C{i}", f"C{(i + 1) % 8}") for i in range(8)])
    path5 = SimpleGraph([(f"P{i}", f"P{i + 1}") for i in range(5)])
    single_edge = SimpleGraph([("S0", "S1")])

    planar_cases = [
        ("K4", _make_complete_graph(4)),
        ("Küp Q3", _make_cube_q3()),
        ("Oktahedron", _make_octahedron()),
        ("Dengeli Ağaç", _make_balanced_tree(branching=2, height=3)),
        ("Döngü C8", cycle8),
        ("Yol P6", path5),
        ("Tek Kenar", single_edge),
        ("Eklem Noktalı Bileşik Graf", _make_articulated_compound_planar()),
    ]

    for name, graph in planar_cases:
        dmp_res = dmp_planarity_test(graph)
        assert dmp_res.is_planar, f"{name} DMP tarafından düzlemsel bulunmalıydı."

        analysis = analyze_planarity(graph)
        assert analysis.is_planar, f"{name} analizde düzlemsel bulunmalıydı."
        assert analysis.kuratowski_type is None

        result = planarize_graph(graph)
        assert result.is_planar
        assert len(result.steps) == 0, f"{name} için 0 kenar koparılmalıydı."
        assert len(result.removed_edges) == 0
        assert result.planar_graph.number_of_edges() == graph.number_of_edges()

        pos = compute_planar_layout(result.planar_graph)
        assert len(pos) == graph.number_of_nodes()
        assert count_edge_crossings(result.planar_graph, pos) == 0, (
            f"{name} Tutte yerleşiminde kesişim çıktı!"
        )
        assert len(find_node_overlaps(pos, min_distance=1.0)) == 0, (
            f"{name} Tutte yerleşiminde düğüm çakışması çıktı!"
        )


def test_k5_detection_and_planarization() -> None:
    graph, _ = create_preset_graph("K5 (F5)")

    assert not dmp_planarity_test(graph).is_planar
    analysis = analyze_planarity(graph)
    assert not analysis.is_planar
    assert analysis.kuratowski_type == "F5 (K5)"
    assert len(analysis.core_nodes) == 5

    result = planarize_graph(graph)
    assert result.is_planar
    assert len(result.steps) == 1
    assert len(result.removed_edges) == 1
    assert result.steps[0].kuratowski_type == "F5 (K5)"
    assert result.planar_graph.number_of_edges() == 9
    assert is_planar_fast(result.planar_graph)

    pos = compute_planar_layout(result.planar_graph)
    assert count_edge_crossings(result.planar_graph, pos) == 0
    assert len(find_node_overlaps(pos, min_distance=5.0)) == 0


def test_k33_detection_and_planarization() -> None:
    graph, _ = create_preset_graph("K3,3")

    assert not dmp_planarity_test(graph).is_planar
    analysis = analyze_planarity(graph)
    assert not analysis.is_planar
    assert analysis.kuratowski_type == "K3,3"
    assert len(analysis.core_nodes) == 6

    result = planarize_graph(graph)
    assert result.is_planar
    assert len(result.steps) == 1
    assert len(result.removed_edges) == 1
    assert result.steps[0].kuratowski_type == "K3,3"
    assert result.planar_graph.number_of_edges() == 8
    assert is_planar_fast(result.planar_graph)

    pos = compute_planar_layout(result.planar_graph)
    assert count_edge_crossings(result.planar_graph, pos) == 0
    assert len(find_node_overlaps(pos, min_distance=5.0)) == 0


@pytest.mark.parametrize(
    "preset_name",
    ["Petersen Grafı", "K6", "K4,4", "K5 + K3,3 Birleşik"],
)
def test_classic_nonplanar_presets_pure_python(preset_name: str) -> None:
    graph, _ = create_preset_graph(preset_name)
    assert not dmp_planarity_test(graph).is_planar

    result = planarize_graph(graph)
    assert result.is_planar
    assert len(result.removed_edges) >= 1
    assert dmp_planarity_test(result.planar_graph).is_planar

    if preset_name == "K5 + K3,3 Birleşik":
        assert len(result.removed_edges) == 2
        assert {s.kuratowski_type for s in result.steps} == {"F5 (K5)", "K3,3"}

    pos = compute_planar_layout(result.planar_graph)
    assert count_edge_crossings(result.planar_graph, pos) == 0
    assert len(find_node_overlaps(pos, min_distance=1.0)) == 0

    rows = compute_degree_comparison(result.original_graph, result.planar_graph)
    assert sum(r.delta for r in rows) == -2 * len(result.removed_edges)


@pytest.mark.parametrize("seed", [1, 3, 7, 11, 19, 29, 42, 55, 73, 99, 123, 202])
def test_random_dense_and_disconnected_graphs(seed: int) -> None:
    rng = random.Random(seed)
    n = rng.randint(8, 12)
    density = rng.uniform(0.55, 0.85)
    graph, _ = create_random_graph(num_nodes=n, edge_density=density, seed=seed)

    if seed % 2 == 0:
        for i in range(5):
            for j in range(i + 1, 5):
                graph.add_edge(f"ExtraK5_{i}", f"ExtraK5_{j}")
        graph.add_node("Isolated_X")
        graph.add_edge("Bridge_A", "Bridge_B")

    result = planarize_graph(graph)
    assert result.is_planar
    assert dmp_planarity_test(result.planar_graph).is_planar

    pos = compute_planar_layout(result.planar_graph, width=900.0, height=600.0, padding=50.0)
    assert len(pos) == result.planar_graph.number_of_nodes()
    assert count_edge_crossings(result.planar_graph, pos) == 0
    assert len(find_node_overlaps(pos, min_distance=0.5)) == 0


def test_tarjan_bridges_articulations_and_biconnected_blocks() -> None:
    g = _make_articulated_compound_planar()
    bridges, art_points, blocks = g.tarjan_analysis()

    assert ("B2", "C0") in bridges
    assert ("C1", "L1") in bridges
    assert ("L1", "L2") in bridges
    assert ("A2", "L3") in bridges
    assert len(bridges) == 4

    for expected_art in ("A0", "A2", "B2", "C0", "C1", "L1"):
        assert expected_art in art_points

    assert sum(b.number_of_edges() for b in blocks) == g.number_of_edges()
    assert len(blocks) == 7


def test_homeomorphic_subdivision_and_smart_edge_selection() -> None:
    k5_sub = _make_complete_graph(5)
    k5_sub.remove_edge("V0", "V1")
    k5_sub.add_edges_from([("V0", "S1"), ("S1", "S2"), ("S2", "V1")])
    k_type, core = classify_kuratowski(k5_sub)
    assert k_type == "F5 (K5)"
    assert len(core) == 5

    g = _make_complete_graph(5)
    for k in range(5, 8):
        g.add_edge("V0", f"V{k}")
    analysis = analyze_planarity(g)
    assert not analysis.is_planar and analysis.subgraph is not None
    chosen, was_bridge = select_edge_to_remove(g, analysis.subgraph)
    assert not was_bridge
    assert chosen == ("V0", "V1")


def test_geometry_euler_json_and_simple_graph_invariants() -> None:
    assert segments_intersect((0.0, 0.0), (4.0, 4.0), (0.0, 4.0), (4.0, 0.0))
    assert not segments_intersect((0.0, 0.0), (4.0, 0.0), (0.0, 2.0), (4.0, 2.0))
    assert segments_intersect((0.0, 0.0), (4.0, 0.0), (2.0, 0.0), (6.0, 0.0))
    assert not segments_intersect((0.0, 0.0), (2.0, 0.0), (3.0, 0.0), (5.0, 0.0))
    assert segments_intersect((0.0, 0.0), (4.0, 0.0), (2.0, 0.0), (2.0, 3.0))

    g = _make_complete_graph(5)
    assert not g.add_edge("V0", "V0")
    assert not g.add_edge("V0", "V1")
    assert not check_euler_inequality(g).satisfied

    res = planarize_graph(g)
    assert check_euler_inequality(res.planar_graph).satisfied

    pos = {f"V{i}": (float(i * 10), float(i * 20)) for i in range(5)}
    loaded_g, loaded_pos = graph_from_json_dict(graph_to_json_dict(g, pos))
    assert loaded_g.nodes() == g.nodes()
    assert loaded_g.edges() == g.edges()
    assert loaded_pos["V3"] == (30.0, 60.0)


def test_no_networkx_imports_anywhere_in_project() -> None:
    project_root = Path(__file__).resolve().parent.parent
    checked_files: list[Path] = []
    for pattern in ("*.py", "requirements.txt"):
        for path in project_root.rglob(pattern):
            if ".pytest_cache" in path.parts or "__pycache__" in path.parts:
                continue
            if path == Path(__file__).resolve():
                continue
            checked_files.append(path)
            content = path.read_text(encoding="utf-8")
            assert "networkx" not in content.lower(), (
                f"Yasaklı networkx referansı bulundu: {path}"
            )
    assert len(checked_files) >= 10
