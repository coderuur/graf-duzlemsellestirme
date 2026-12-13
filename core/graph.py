from __future__ import annotations

from collections import deque
import re
from typing import Any, Iterable, Iterator, Optional

_NODE_NUM_RE = re.compile(r"^([A-Za-z_]*)(\d+)$")


def node_sort_key(node: Any) -> tuple:
    if isinstance(node, (int, float)):
        return (0, "", int(node), str(node))
    text = str(node)
    match = _NODE_NUM_RE.match(text)
    if match:
        prefix, digits = match.groups()
        return (1, prefix.lower(), int(digits), text)
    return (2, text.lower(), 0, text)


def canonical_edge(u: Any, v: Any) -> tuple[Any, Any]:
    if node_sort_key(u) <= node_sort_key(v):
        return (u, v)
    return (v, u)


class SimpleGraph:
    def __init__(self, edges: Optional[Iterable[tuple[Any, Any]]] = None) -> None:
        self._adj: dict[Any, set[Any]] = {}
        if edges is not None:
            self.add_edges_from(edges)

    def add_node(self, node: Any) -> None:
        if node not in self._adj:
            self._adj[node] = set()

    def add_nodes_from(self, nodes: Iterable[Any]) -> None:
        for node in nodes:
            self.add_node(node)

    def add_edge(self, u: Any, v: Any) -> bool:
        if u == v:
            return False
        self.add_node(u)
        self.add_node(v)
        if v in self._adj[u]:
            return False
        self._adj[u].add(v)
        self._adj[v].add(u)
        return True

    def add_edges_from(self, edges: Iterable[tuple[Any, Any]]) -> None:
        for u, v in edges:
            self.add_edge(u, v)

    def remove_node(self, node: Any) -> None:
        if node not in self._adj:
            return
        for nbr in list(self._adj[node]):
            self._adj[nbr].discard(node)
        del self._adj[node]

    def remove_nodes_from(self, nodes: Iterable[Any]) -> None:
        for node in list(nodes):
            self.remove_node(node)

    def remove_edge(self, u: Any, v: Any) -> None:
        if u in self._adj and v in self._adj[u]:
            self._adj[u].discard(v)
            self._adj[v].discard(u)

    def has_node(self, node: Any) -> bool:
        return node in self._adj

    def has_edge(self, u: Any, v: Any) -> bool:
        return u in self._adj and v in self._adj[u]

    def __contains__(self, node: Any) -> bool:
        return node in self._adj

    def __len__(self) -> int:
        return len(self._adj)

    def __iter__(self) -> Iterator[Any]:
        return iter(self._adj)

    def nodes(self) -> list[Any]:
        return sorted(self._adj.keys(), key=node_sort_key)

    def neighbors(self, node: Any) -> set[Any]:
        return set(self._adj.get(node, set()))

    def sorted_neighbors(self, node: Any) -> list[Any]:
        return sorted(self._adj.get(node, set()), key=node_sort_key)

    def edges(self) -> list[tuple[Any, Any]]:
        seen: set[tuple[Any, Any]] = set()
        for u, nbrs in self._adj.items():
            for v in nbrs:
                if u != v:
                    seen.add(canonical_edge(u, v))
        return sorted(seen, key=lambda e: (node_sort_key(e[0]), node_sort_key(e[1])))

    def degree(self, node: Any) -> int:
        return len(self._adj.get(node, ()))

    def degrees(self) -> dict[Any, int]:
        return {node: len(nbrs) for node, nbrs in self._adj.items()}

    def number_of_nodes(self) -> int:
        return len(self._adj)

    def number_of_edges(self) -> int:
        return sum(len(nbrs) for nbrs in self._adj.values()) // 2

    def copy(self) -> SimpleGraph:
        cloned = SimpleGraph()
        for node, nbrs in self._adj.items():
            cloned._adj[node] = set(nbrs)
        return cloned

    def subgraph(self, nodes: Iterable[Any]) -> SimpleGraph:
        node_set = {n for n in nodes if n in self._adj}
        sub = SimpleGraph()
        for n in node_set:
            sub.add_node(n)
        for u in node_set:
            for v in self._adj[u]:
                if v in node_set and u != v:
                    sub.add_edge(u, v)
        return sub

    def edge_subgraph(self, edges: Iterable[tuple[Any, Any]]) -> SimpleGraph:
        sub = SimpleGraph()
        for u, v in edges:
            if self.has_edge(u, v):
                sub.add_edge(u, v)
        return sub


    def connected_components(self) -> list[set[Any]]:
        visited: set[Any] = set()
        components: list[set[Any]] = []

        for start in self.nodes():
            if start in visited:
                continue
            comp: set[Any] = set()
            queue: deque[Any] = deque([start])
            visited.add(start)
            while queue:
                curr = queue.popleft()
                comp.add(curr)
                for nbr in self.sorted_neighbors(curr):
                    if nbr not in visited:
                        visited.add(nbr)
                        queue.append(nbr)
            components.append(comp)

        return components

    def is_connected(self) -> bool:
        if not self._adj:
            return True
        return len(self.connected_components()) == 1


    def tarjan_analysis(
        self,
    ) -> tuple[list[tuple[Any, Any]], set[Any], list[SimpleGraph]]:
        disc: dict[Any, int] = {}
        low: dict[Any, int] = {}
        parent: dict[Any, Optional[Any]] = {}
        timer = 0

        bridges: list[tuple[Any, Any]] = []
        articulation_points: set[Any] = set()
        blocks: list[SimpleGraph] = []
        edge_stack: list[tuple[Any, Any]] = []

        for root in self.nodes():
            if root in disc:
                continue

            disc[root] = low[root] = timer
            timer += 1
            parent[root] = None
            root_children = 0

            dfs_stack: list[tuple[Any, list[Any], int]] = [
                (root, self.sorted_neighbors(root), 0)
            ]

            while dfs_stack:
                u, nbrs, idx = dfs_stack[-1]
                if idx < len(nbrs):
                    dfs_stack[-1] = (u, nbrs, idx + 1)
                    v = nbrs[idx]

                    if v not in disc:
                        parent[v] = u
                        if u == root:
                            root_children += 1
                        disc[v] = low[v] = timer
                        timer += 1
                        edge_stack.append((u, v))
                        dfs_stack.append((v, self.sorted_neighbors(v), 0))
                    elif v != parent[u] and disc[v] < disc[u]:
                        edge_stack.append((u, v))
                        if disc[v] < low[u]:
                            low[u] = disc[v]
                else:
                    dfs_stack.pop()
                    p = parent[u]
                    if p is not None:
                        if low[u] < low[p]:
                            low[p] = low[u]

                        if low[u] > disc[p]:
                            bridges.append(canonical_edge(p, u))

                        if parent[p] is not None and low[u] >= disc[p]:
                            articulation_points.add(p)

                        if low[u] >= disc[p]:
                            block = SimpleGraph()
                            while edge_stack:
                                e_u, e_v = edge_stack.pop()
                                block.add_edge(e_u, e_v)
                                if (e_u == p and e_v == u) or (e_u == u and e_v == p):
                                    break
                            if block.number_of_edges() > 0:
                                blocks.append(block)

            if root_children > 1:
                articulation_points.add(root)

        bridges.sort(key=lambda e: (node_sort_key(e[0]), node_sort_key(e[1])))
        return bridges, articulation_points, blocks

    def find_bridges(self) -> list[tuple[Any, Any]]:
        bridges, _, _ = self.tarjan_analysis()
        return bridges

    def articulation_points(self) -> set[Any]:
        _, art_points, _ = self.tarjan_analysis()
        return art_points

    def biconnected_components(self) -> list[SimpleGraph]:
        _, _, blocks = self.tarjan_analysis()
        return blocks


    def shortest_path(
        self,
        start: Any,
        target: Any,
        allowed_internal: Optional[set[Any]] = None,
    ) -> Optional[list[Any]]:
        if start not in self._adj or target not in self._adj:
            return None
        if start == target:
            return [start]

        visited: set[Any] = {start}
        parent: dict[Any, Any] = {}
        queue: deque[Any] = deque([start])

        while queue:
            curr = queue.popleft()
            for nbr in self.sorted_neighbors(curr):
                if nbr == target:
                    path = [target]
                    node = curr
                    while True:
                        path.append(node)
                        if node == start:
                            break
                        node = parent[node]
                    path.reverse()
                    return path

                if nbr in visited:
                    continue
                if allowed_internal is not None and nbr not in allowed_internal:
                    continue
                visited.add(nbr)
                parent[nbr] = curr
                queue.append(nbr)

        return None

    def find_simple_cycle(self) -> Optional[list[Any]]:
        visited: set[Any] = set()
        parent: dict[Any, Optional[Any]] = {}
        depth: dict[Any, int] = {}

        for start in self.nodes():
            if start in visited:
                continue

            visited.add(start)
            parent[start] = None
            depth[start] = 0
            stack: list[tuple[Any, list[Any], int]] = [
                (start, self.sorted_neighbors(start), 0)
            ]

            while stack:
                u, nbrs, idx = stack[-1]
                if idx < len(nbrs):
                    stack[-1] = (u, nbrs, idx + 1)
                    v = nbrs[idx]
                    if v not in visited:
                        visited.add(v)
                        parent[v] = u
                        depth[v] = depth[u] + 1
                        stack.append((v, self.sorted_neighbors(v), 0))
                    elif v != parent[u] and depth[v] < depth[u]:
                        cycle = [u]
                        curr = parent[u]
                        while curr is not None and curr != v:
                            cycle.append(curr)
                            curr = parent[curr]
                        cycle.append(v)
                        cycle.reverse()
                        if len(cycle) >= 3:
                            return cycle
                else:
                    stack.pop()

        return None
