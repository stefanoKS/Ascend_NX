"""Prepare a file once with stable identities for repair and final replacement."""

import json
from dataclasses import dataclass
from core.design import ROOT, component, index
from core.model import Change
from .insert import embedded, _annotations


@dataclass(frozen=True)
class Candidate:
    """A detached design with the incoming definitions available for matching."""

    _snapshot: Change
    _ids: dict
    _annotations: dict

    @property
    def definition(self):
        return self._snapshot.uid

    @property
    def model(self):
        return self._snapshot.model

    @property
    def design(self):
        return json.loads(self._snapshot.design)

    @property
    def nodes(self):
        return json.loads(self._snapshot.data)

    @property
    def work(self):
        return self._snapshot.work

    def check(self, doc, pid):
        snap = self._snapshot
        if (doc.owner, doc.revision, doc.work, pid) != (
            snap.owner,
            snap.revision,
            snap.work,
            self.definition,
        ):
            raise ValueError("Stale replacement source. Browse again in the current assembly.")

    def plan(self, doc, design, parent, cid):
        self.check(doc, self.definition)
        _annotations(
            design[ROOT],
            dict(annotations=self._annotations),
            self._ids,
            "/".join(filter(None, (parent, cid))),
        )
        return doc.plan_design(design, cid, self.nodes, json.loads(self._snapshot.parameters))

    def for_picking(self, doc, parent, cid):
        """Show incoming geometry while the original constraints remain unsolved for it.

        This temporary sibling is only used to resolve a pick. No user command
        can accept it. The final transaction is built from the clean snapshot.
        """
        self.check(doc, self.definition)
        owner = doc.model.owners[parent]
        graph = self.design
        source = index(graph[owner]["components"])[cid]
        # Preserve the original dependency tree and solved frames during repair.
        source["hidden"] = True
        temporary = component(
            self.definition,
            graph[self.definition]["name"],
            doc.model.parts[owner].poses[cid],
            fixed=True,
        )
        graph[owner]["components"].append(temporary)
        return doc.plan_design(
            graph, temporary["id"], self.nodes, json.loads(self._snapshot.parameters)
        )


def prepare(doc, source):
    """Import one graph without creating or committing a sentinel occurrence."""
    graph, nodes, params, mapping = embedded(doc, source)
    pid = mapping[ROOT]
    root = graph[pid]
    if not any(root[key] for key in ("features", "components", "datums")):
        raise ValueError("Choose a replacement with model geometry, components or reference datums")
    annotations = root.pop("annotations", {})
    return Candidate(doc.plan_design(graph, pid, nodes, params), mapping, annotations)
