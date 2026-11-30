"""Berechnet eine sinnvolle Reihenfolge, in der die Passivpunkte eines Builds
gesetzt werden.

Path of Building speichert nur *welche* Knoten am Ende verteilt sind, nicht
in welcher Reihenfolge. Der Planer geht deshalb wie ein Spieler beim Leveln vor:
Vom bereits verteilten Bereich aus nimmt er immer den kürzesten Weg zum
nächstgelegenen wichtigen Knoten (Notable, Keystone, Juwelsockel) und setzt
die Punkte auf diesem Weg der Reihe nach. Gibt es keine wichtigen Knoten mehr,
werden die restlichen Kleinknoten nach Nähe aufgefüllt.

Hat der Build mehrere Bäume (z. B. "Level 30", "Level 60"), werden sie
nacheinander abgearbeitet. Knoten, die im späteren Baum fehlen, erscheinen als
Respec-Hinweis.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .pob import PobBuild, TreeSpec
from .tree import PassiveTree


@dataclass(frozen=True)
class PlanEntry:
    node: int
    spec_title: str
    refund: bool = False  # True = Punkt zurücknehmen (Respec)


def order_nodes(tree: PassiveTree, targets: set[int], allocated: set[int]) -> list[int]:
    """Reihenfolge für ``targets`` ausgehend von den bereits ``allocated`` Knoten."""
    allocated = set(allocated)
    remaining = {n for n in targets if n in tree.nodes} - allocated
    order: list[int] = []

    while remaining:
        # Breitensuche vom verteilten Bereich aus, nur über Build-Knoten.
        parent: dict[int, int | None] = {}
        dist: dict[int, int] = {}
        queue: deque[int] = deque()
        for a in allocated:
            for nb in tree.adjacency.get(a, ()):
                if nb in remaining and nb not in dist:
                    dist[nb] = 1
                    parent[nb] = None
                    queue.append(nb)
        while queue:
            cur = queue.popleft()
            for nb in sorted(tree.adjacency.get(cur, ())):
                if nb in remaining and nb not in dist:
                    dist[nb] = dist[cur] + 1
                    parent[nb] = cur
                    queue.append(nb)

        if not dist:
            # Nicht verbundene Reste (sollte bei gültigen Builds nicht vorkommen).
            order.extend(sorted(remaining))
            break

        important = [n for n in dist if tree.nodes[n].is_important]
        if important:
            target = min(important, key=lambda n: (dist[n], n))
        else:
            target = min(dist, key=lambda n: (dist[n], n))

        path: list[int] = []
        cur: int | None = target
        while cur is not None:
            path.append(cur)
            cur = parent[cur]
        path.reverse()

        for n in path:
            order.append(n)
            allocated.add(n)
            remaining.discard(n)

    return order


def _sorted_specs(build: PobBuild) -> list[TreeSpec]:
    specs = list(build.specs)
    if len(specs) > 1 and all(s.level_hint is not None for s in specs):
        specs.sort(key=lambda s: s.level_hint)
    return specs


def ascendancy_name(tree: PassiveTree, spec: TreeSpec, build: PobBuild) -> str | None:
    if spec.ascendancy_internal_id:
        for c in tree.classes:
            for a in c.get("ascendancies", []):
                if a.get("internalId") == spec.ascendancy_internal_id:
                    return a.get("id") or a.get("name")
    return build.ascendancy_name


def plan_build(tree: PassiveTree, build: PobBuild, use_all_specs: bool = True) -> tuple[list[PlanEntry], list[int], int | None]:
    """Erstellt den Plan.

    Rückgabe: (Plan für den Hauptbaum, Reihenfolge der Aszendenzknoten, Startknoten)
    """
    specs = _sorted_specs(build) if use_all_specs else [build.specs[build.active_spec]]
    final = specs[-1]

    class_name = tree.class_name_for(final.class_internal_id, build.class_name)
    start = tree.start_node_for(class_name, set(final.nodes))

    plan: list[PlanEntry] = []
    allocated: set[int] = {start} if start is not None else set()

    for spec in specs:
        main_nodes = {
            n for n in spec.nodes
            if n in tree.nodes and tree.nodes[n].ascendancy is None and not tree.nodes[n].class_start
        }
        to_refund = (allocated - main_nodes) - ({start} if start is not None else set())
        for n in sorted(to_refund):
            plan.append(PlanEntry(n, spec.title, refund=True))
            allocated.discard(n)
        for n in order_nodes(tree, main_nodes, allocated):
            plan.append(PlanEntry(n, spec.title))
            allocated.add(n)

    asc_order: list[int] = []
    asc = ascendancy_name(tree, final, build)
    asc_start = tree.ascendancy_start_for(asc)
    if asc_start is not None:
        asc_nodes = {n for n in final.nodes if n in tree.nodes and tree.nodes[n].ascendancy == asc}
        asc_nodes.discard(asc_start)
        asc_order = order_nodes(tree, asc_nodes, {asc_start})

    return plan, asc_order, start


def position_in_plan(plan: list[PlanEntry], points_spent: int) -> int:
    """Index des nächsten Plan-Eintrags, wenn ``points_spent`` Punkte gesetzt sind.

    Respec-Einträge geben einen Punkt zurück. Sie werden erst angezeigt, wenn
    der vorherige Baum vollständig ist und ein neuer Punkt ansteht.
    """
    spent = 0
    for i, entry in enumerate(plan):
        if spent >= points_spent:
            # Alle bisherigen Punkte sind verteilt: hier geht es weiter. Steht
            # hier ein Respec-Block, wird er zusammen mit dem nächsten Punkt gezeigt.
            return i
        spent += -1 if entry.refund else 1
    return len(plan)
