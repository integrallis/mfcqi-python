"""Directed dependency graph with cycle detection and propagation cost."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class GraphSummary:
    """Measurements of one dependency graph.

    Attributes:
        count: Number of nodes (modules or packages).
        dependencies: Number of distinct directed dependencies between them.
        cycles: Groups of nodes that all depend on each other, directly or
            indirectly (strongly connected components of two or more), largest first.
        propagation_cost: Average fraction of nodes reachable from a node, counting
            itself: the share of the system a change can touch (0.0 for fewer than
            two nodes).
    """

    count: int
    dependencies: int
    cycles: list[list[str]]
    propagation_cost: float

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable form."""
        return {
            "count": self.count,
            "dependencies": self.dependencies,
            "cycles": self.cycles,
            "propagation_cost": round(self.propagation_cost, 4),
        }


class DependencyGraph:
    """A directed graph of named nodes. Self-dependencies are ignored."""

    def __init__(self, nodes: Iterable[str] = ()) -> None:
        """Create a graph containing the given nodes."""
        self._edges: dict[str, set[str]] = {node: set() for node in nodes}

    def add_dependency(self, source: str, target: str) -> None:
        """Record that source depends on target, adding either node if new."""
        self._edges.setdefault(source, set())
        self._edges.setdefault(target, set())
        if source != target:
            self._edges[source].add(target)

    def summarize(self) -> GraphSummary:
        """Measure the graph."""
        components = self._strongly_connected_components()
        cycles = [sorted(component) for component in components if len(component) > 1]
        count = len(self._edges)
        return GraphSummary(
            count=count,
            dependencies=sum(len(targets) for targets in self._edges.values()),
            cycles=sorted(cycles, key=lambda cycle: (-len(cycle), cycle)),
            propagation_cost=(
                self._reachable_pairs(components) / (count * count) if count > 1 else 0.0
            ),
        )

    def _reachable_pairs(self, components: list[list[str]]) -> int:
        """Count (source, target) pairs connected by a path, each node reaching itself.

        Relies on components being ordered dependencies-first, so what a component
        reaches is known by the time anything depending on it is processed.
        """
        bit = {node: 1 << index for index, node in enumerate(self._edges)}
        reachable: dict[str, int] = {}
        pairs = 0
        for component in components:
            members = 0
            for node in component:
                members |= bit[node]
                for target in self._edges[node]:
                    members |= reachable.get(target, 0)
            for node in component:
                reachable[node] = members
            pairs += len(component) * bin(members).count("1")
        return pairs

    def _strongly_connected_components(self) -> list[list[str]]:
        """Tarjan's algorithm, iterative so long dependency chains cannot overflow."""
        index: dict[str, int] = {}
        low: dict[str, int] = {}
        stack: list[str] = []
        on_stack: set[str] = set()
        components: list[list[str]] = []

        for root in self._edges:
            if root in index:
                continue
            work = [(root, iter(self._edges[root]))]
            index[root] = low[root] = len(index)
            stack.append(root)
            on_stack.add(root)
            while work:
                node, targets = work[-1]
                unvisited = None
                for target in targets:
                    if target not in index:
                        unvisited = target
                        break
                    if target in on_stack:
                        low[node] = min(low[node], index[target])
                if unvisited is not None:
                    index[unvisited] = low[unvisited] = len(index)
                    stack.append(unvisited)
                    on_stack.add(unvisited)
                    work.append((unvisited, iter(self._edges[unvisited])))
                    continue
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[node])
                if low[node] == index[node]:
                    start = stack.index(node)
                    component = stack[start:]
                    del stack[start:]
                    on_stack.difference_update(component)
                    components.append(component)
        return components
