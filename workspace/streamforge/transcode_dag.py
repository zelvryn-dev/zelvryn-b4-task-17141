"""Transcode task graph construction and scheduling order.

A title fans out into probe, segment, rendition, caption, package and
notify tasks with real dependencies. Building the graph is O(tasks)
and the topological sort is O(tasks plus edges), so planning latency
stays negligible next to encode time. Cycle detection runs at plan
time, never mid encode.
"""
from collections import deque


class Task:
    """One node of the transcode graph."""

    def __init__(self, name, kind, depends_on=(), cost_ms=0):
        self.name = str(name)
        self.kind = str(kind)
        self.depends_on = tuple(depends_on)
        self.cost_ms = int(cost_ms)

    def to_dict(self):
        return {"name": self.name, "kind": self.kind,
                "depends_on": list(self.depends_on),
                "cost_ms": self.cost_ms}


class TranscodeDag:
    """Dependency graph with deterministic topological ordering."""

    def __init__(self):
        self._tasks = {}

    def add(self, task):
        if task.name in self._tasks:
            raise ValueError("duplicate task: %r" % (task.name,))
        self._tasks[task.name] = task
        return task

    def names(self):
        return sorted(self._tasks)

    def topo_order(self):
        indegree = {name: 0 for name in self._tasks}
        children = {name: [] for name in self._tasks}
        for task in self._tasks.values():
            for dep in task.depends_on:
                if dep not in self._tasks:
                    raise ValueError("unknown dependency: %r" % (dep,))
                indegree[task.name] += 1
                children[dep].append(task.name)
        ready = deque(sorted(n for n, d in indegree.items() if d == 0))
        order = []
        while ready:
            name = ready.popleft()
            order.append(name)
            freed = []
            for child in children[name]:
                indegree[child] -= 1
                if indegree[child] == 0:
                    freed.append(child)
            ready.extend(sorted(freed))
        if len(order) != len(self._tasks):
            raise ValueError("transcode graph contains a cycle")
        return order

    def critical_path_ms(self):
        finish = {}
        for name in self.topo_order():
            task = self._tasks[name]
            start = max([finish[d] for d in task.depends_on], default=0)
            finish[name] = start + task.cost_ms
        return max(finish.values(), default=0)

    def to_dict(self):
        return {"tasks": [self._tasks[n].to_dict() for n in self.names()],
                "order": self.topo_order(),
                "critical_path_ms": self.critical_path_ms()}


def watermark_filter(text, x=16, y=16, opacity=0.85):
    """Describe the watermark overlay step for one rendition."""
    if not 0.0 <= opacity <= 1.0:
        raise ValueError("opacity must be within 0 and 1")
    return {"filter": "drawtext", "text": str(text), "x": int(x),
            "y": int(y), "opacity": float(opacity)}


def retry_policy(attempt, base_ms=250, cap_ms=30000):
    """Deterministic exponential backoff for a failed task attempt."""
    if attempt < 0:
        raise ValueError("attempt must be non negative")
    return min(cap_ms, base_ms * (2 ** attempt))


def build_transcode_dag(ladder, segment_count, watermark_text=None):
    """Build the standard graph for one title and its ladder."""
    if segment_count < 0:
        raise ValueError("segment_count must be non negative")
    dag = TranscodeDag()
    dag.add(Task("probe", "probe", cost_ms=120))
    dag.add(Task("segments", "segment", depends_on=["probe"],
                 cost_ms=40 * max(1, segment_count)))
    dag.add(Task("captions", "caption", depends_on=["probe"], cost_ms=80))
    rendition_names = []
    for rung in ladder:
        name = "rendition-%dp" % int(rung["height"])
        deps = ["segments"]
        if watermark_text:
            deps.append("watermark")
        dag.add(Task(name, "encode", depends_on=deps,
                     cost_ms=int(rung["height"]) * 4))
        rendition_names.append(name)
    if watermark_text:
        dag.add(Task("watermark", "filter", depends_on=["probe"],
                     cost_ms=30))
    dag.add(Task("package", "package",
                 depends_on=rendition_names + ["captions"], cost_ms=200))
    dag.add(Task("notify", "webhook", depends_on=["package"], cost_ms=25))
    return dag
