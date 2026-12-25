"""Finding groups in anyone's data without naming them beforehand. Nothing here knows what it is grouping."""
from collections import defaultdict


def communities(edges, detail=1.0):
    """The Louvain method. edges is {(a, b): weight}. Gives lists of members that hang together more than their number of links explains, biggest first. A higher detail gives smaller groups."""
    near = defaultdict(lambda: defaultdict(float))
    for (a, b), w in sorted(edges.items()):
        if a != b and w > 0: near[a][b] += w; near[b][a] += w
    inside = {n: [n] for n in near}; total = sum(sum(v.values()) for v in near.values())
    if not total: return []
    loops = defaultdict(float)
    while True:
        size = {n: sum(near[n].values()) + loops[n] for n in near}; home = {n: n for n in near}; weight = dict(size); moved_any = False
        for _ in range(30):
            moved = False
            for n in sorted(near, key=lambda n: (-size[n], n)):
                old = home[n]; weight[old] -= size[n]; pull = defaultdict(float)
                for m, w in near[n].items():
                    if m != n: pull[home[m]] += w
                best, gain = old, pull[old] - detail * weight[old] * size[n] / total
                for c, w in sorted(pull.items()):
                    g = w - detail * weight[c] * size[n] / total
                    if g > gain + 1e-9: best, gain = c, g
                home[n] = best; weight[best] += size[n]
                if best != old: moved = moved_any = True
            if not moved: break
        if not moved_any: return sorted((sorted(v) for v in inside.values()), key=lambda v: (-len(v), v))
        merged, held, own = defaultdict(lambda: defaultdict(float)), defaultdict(list), defaultdict(float)
        for n in near:
            merged[home[n]]; held[home[n]] += inside[n]; own[home[n]] += loops[n]
            for m, w in near[n].items():
                if home[m] == home[n]: own[home[n]] += w
                else: merged[home[n]][home[m]] += w
        near, inside, loops = merged, held, own


def bridges(edges):
    """{node: share of the shortest ways between any two others that run through it}. Strong links count as short ways."""
    import heapq
    near = defaultdict(list)
    for (a, b), w in edges.items(): near[a].append((b, 1 / w)); near[b].append((a, 1 / w))
    out = dict.fromkeys(near, 0.0)
    for s in near:
        dist, ways, before, order, heap = {}, defaultdict(float, {s: 1.0}), defaultdict(list), [], [(0.0, s, s)]; best = {s: 0.0}
        while heap:
            d, v, _ = heapq.heappop(heap)
            if v in dist: continue
            dist[v] = d; order.append(v)
            for m, l in near[v]:
                n = d + l
                if m not in dist and n < best.get(m, 1e18) - 1e-12: best[m] = n; ways[m] = ways[v]; before[m] = [v]; heapq.heappush(heap, (n, m, v))
                elif m not in dist and abs(n - best[m]) <= 1e-12: ways[m] += ways[v]; before[m].append(v)
        part = defaultdict(float)
        for v in reversed(order):
            for p in before[v]: part[p] += ways[p] / ways[v] * (1 + part[v])
            if v != s: out[v] += part[v]
    n = len(near); return {k: v / ((n - 1) * (n - 2)) if n > 2 else 0 for k, v in out.items()}
