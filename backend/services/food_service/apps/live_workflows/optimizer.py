"""Integer min-cost max-flow for one NGO's daily food requests. No database access."""
from dataclasses import dataclass
from heapq import heappop, heappush
from math import inf


@dataclass
class Edge:
    to: int
    capacity: int
    cost: int
    reverse: int


def _connect(graph, u, v, capacity, cost):
    forward = Edge(v, capacity, cost, len(graph[v]))
    graph[v].append(Edge(u, 0, -cost, len(graph[u])))
    graph[u].append(forward)
    return forward


def _augment(graph, potential):
    """Shortest residual path, with reduced costs so reverse edges can undo a match."""
    sink = len(graph) - 1
    dist = [inf] * len(graph)
    parent = [None] * len(graph)
    dist[0] = 0
    queue = [(0, 0)]
    while queue:
        cost, u = heappop(queue)
        if cost != dist[u]:
            continue
        for edge in graph[u]:
            if not edge.capacity:
                continue
            v = edge.to
            candidate = cost + edge.cost + potential[u] - potential[v]
            if candidate < dist[v]:
                dist[v] = candidate
                parent[v] = (u, edge)
                heappush(queue, (candidate, v))
    if parent[sink] is None:
        return False
    for v, cost in enumerate(dist):
        if cost != inf:
            potential[v] += cost
    path = []
    v = sink
    while v:
        u, edge = parent[v]
        path.append(edge)
        v = u
    amount = min(edge.capacity for edge in path)
    for edge in path:
        edge.capacity -= amount
        graph[edge.to][edge.reverse].capacity += amount
    return True


def plan(batches, requests):
    """Map (batch ID, beneficiary ID) to portions.

    Batches are (id, available portions, deadline). Requests are (id, remaining
    demand, earliest pickup, already served today). Supply and demand are integral.
    Prefer maximum flow, then new recipients reached, then earlier deadlines.
    """
    batches = sorted(batches, key=lambda x: (x[2], x[0]))
    requests = sorted(requests)
    n, m = len(batches), len(requests)
    if not n or not m:
        return {}
    sink = 1 + n + m
    graph = [[] for _ in range(sink + 1)]
    bound = min(sum(b[1] for b in batches), sum(r[1] for r in requests))
    # Losing one first portion must cost more than any possible expiry improvement.
    extra = bound * (n - 1) + 1
    links = {}
    ranks = {t: i for i, t in enumerate(sorted({b[2] for b in batches}))}
    for u, (batch, stock, deadline) in enumerate(batches, 1):
        _connect(graph, 0, u, stock, ranks[deadline])
        for v, (person, need, ready, _) in enumerate(requests, n + 1):
            if ready < deadline:
                links[batch, person] = _connect(graph, u, v, min(stock, need), 0)
    for v, (_, need, _, served) in enumerate(requests, n + 1):
        if not served and need:
            _connect(graph, v, sink, 1, 0)
            need -= 1
        if need:
            _connect(graph, v, sink, need, extra)
    potential = [0] * len(graph)
    while _augment(graph, potential):
        pass
    return {key: qty for key, edge in links.items()
            if (qty := graph[edge.to][edge.reverse].capacity)}
