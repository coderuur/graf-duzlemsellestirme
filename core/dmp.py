from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional

from .graph import SimpleGraph, canonical_edge, node_sort_key


@dataclass
class DMPResult:
    is_planar: bool
    block_embeddings: list[tuple[SimpleGraph, list[list[Any]]]] = field(
        default_factory=list
    )
    nonplanar_block: Optional[SimpleGraph] = None


@dataclass
class _Fragment:
    attachments: set[Any]
    internal_nodes: set[Any]
    chord: Optional[tuple[Any, Any]] = None


def _find_fragments(block: SimpleGraph, embedded: SimpleGraph) -> list[_Fragment]:
    h_nodes = set(embedded.nodes())
    fragments: list[_Fragment] = []

    for u, v in block.edges():
        if u in h_nodes and v in h_nodes and not embedded.has_edge(u, v):
            fragments.append(
                _Fragment(attachments={u, v}, internal_nodes=set(), chord=(u, v))
            )

    outside_nodes = [n for n in block.nodes() if n not in h_nodes]
    outside_set = set(outside_nodes)
    visited: set[Any] = set()

    for start in outside_nodes:
        if start in visited:
            continue
        comp: set[Any] = set()
        attachments: set[Any] = set()
        queue: deque[Any] = deque([start])
        visited.add(start)

        while queue:
            curr = queue.popleft()
            comp.add(curr)
            for nbr in block.sorted_neighbors(curr):
                if nbr in h_nodes:
                    attachments.add(nbr)
                elif nbr in outside_set and nbr not in visited:
                    visited.add(nbr)
                    queue.append(nbr)

        fragments.append(_Fragment(attachments=attachments, internal_nodes=comp))

    return fragments


def _find_fragment_path(block: SimpleGraph, fragment: _Fragment) -> list[Any]:
    if fragment.chord is not None:
        return [fragment.chord[0], fragment.chord[1]]

    sorted_att = sorted(fragment.attachments, key=node_sort_key)
    if len(sorted_att) < 2:
        raise ValueError("2-bağlı bileşen parçasının en az 2 temas düğümü olmalıdır.")

    start = sorted_att[0]
    targets = set(sorted_att[1:])

    visited: set[Any] = {start}
    parent: dict[Any, Any] = {}
    queue: deque[Any] = deque([start])

    while queue:
        curr = queue.popleft()
        for nbr in block.sorted_neighbors(curr):
            if nbr in targets and curr != start:
                path = [nbr]
                node = curr
                while True:
                    path.append(node)
                    if node == start:
                        break
                    node = parent[node]
                path.reverse()
                return path

            if nbr in fragment.internal_nodes and nbr not in visited:
                visited.add(nbr)
                parent[nbr] = curr
                queue.append(nbr)

    raise RuntimeError("Parça içinde temas düğümleri arasında yol bulunamadı.")


def _split_face(face: list[Any], path: list[Any]) -> tuple[list[Any], list[Any]]:
    a = path[0]
    b = path[-1]
    idx_a = face.index(a)
    idx_b = face.index(b)
    n = len(face)

    arc_ab: list[Any] = []
    i = idx_a
    while True:
        arc_ab.append(face[i])
        if i == idx_b:
            break
        i = (i + 1) % n

    arc_ba: list[Any] = []
    i = idx_b
    while True:
        arc_ba.append(face[i])
        if i == idx_a:
            break
        i = (i + 1) % n

    new_face_1 = arc_ab[:-1] + list(reversed(path))[:-1]
    new_face_2 = arc_ba[:-1] + path[:-1]
    return new_face_1, new_face_2


def dmp_embed_biconnected(block: SimpleGraph) -> tuple[bool, list[list[Any]]]:
    v = block.number_of_nodes()
    e = block.number_of_edges()

    if v <= 1 or e == 0:
        return True, []

    if v == 2 and e == 1:
        u, w = block.edges()[0]
        return True, [[u, w]]

    if v >= 3 and e > 3 * v - 6:
        return False, []

    cycle = block.find_simple_cycle()
    if cycle is None:
        return True, []

    embedded = SimpleGraph()
    for i in range(len(cycle)):
        embedded.add_edge(cycle[i], cycle[(i + 1) % len(cycle)])

    faces: list[list[Any]] = [list(cycle), list(reversed(cycle))]

    while embedded.number_of_edges() < e:
        fragments = _find_fragments(block, embedded)
        if not fragments:
            break

        face_sets = [set(f) for f in faces]
        chosen_fragment: Optional[_Fragment] = None
        chosen_admissible: list[int] = []

        for frag in fragments:
            admissible = [
                idx
                for idx, fset in enumerate(face_sets)
                if frag.attachments.issubset(fset)
            ]
            if len(admissible) == 0:
                return False, []

            if len(admissible) == 1:
                chosen_fragment = frag
                chosen_admissible = admissible
                break

            if chosen_fragment is None or len(admissible) < len(chosen_admissible):
                chosen_fragment = frag
                chosen_admissible = admissible

        assert chosen_fragment is not None
        face_idx = chosen_admissible[0]
        path = _find_fragment_path(block, chosen_fragment)

        for i in range(len(path) - 1):
            embedded.add_edge(path[i], path[i + 1])

        f1, f2 = _split_face(faces[face_idx], path)
        faces[face_idx] = f1
        faces.append(f2)

    return True, faces


def is_planar_fast(graph: SimpleGraph) -> bool:
    v = graph.number_of_nodes()
    e = graph.number_of_edges()

    if v <= 4:
        return True
    if v >= 3 and e > 3 * v - 6:
        return False

    for block in graph.biconnected_components():
        bv = block.number_of_nodes()
        if bv <= 4:
            continue
        if block.number_of_edges() > 3 * bv - 6:
            return False
        ok, _ = dmp_embed_biconnected(block)
        if not ok:
            return False

    return True


def dmp_planarity_test(graph: SimpleGraph) -> DMPResult:
    blocks = graph.biconnected_components()
    blocks.sort(
        key=lambda b: (
            node_sort_key(b.nodes()[0]) if b.number_of_nodes() > 0 else (9,),
            b.number_of_nodes(),
        )
    )

    block_embeddings: list[tuple[SimpleGraph, list[list[Any]]]] = []

    for block in blocks:
        bv = block.number_of_nodes()
        be = block.number_of_edges()
        if bv >= 5 and be > 3 * bv - 6:
            return DMPResult(
                is_planar=False,
                block_embeddings=[],
                nonplanar_block=block,
            )

        ok, faces = dmp_embed_biconnected(block)
        if not ok:
            return DMPResult(
                is_planar=False,
                block_embeddings=[],
                nonplanar_block=block,
            )
        block_embeddings.append((block, faces))

    return DMPResult(
        is_planar=True,
        block_embeddings=block_embeddings,
        nonplanar_block=None,
    )
