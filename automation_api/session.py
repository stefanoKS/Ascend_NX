"""Trusted Python callbacks build a disposable project through the public document methods."""

from contextlib import contextmanager

from core.model import App, Document


@contextmanager
def preserve_host():
    previous = App.activeDocument()
    name = previous.Name if previous is not None else ""
    try:
        yield
    finally:
        if name and name in App.listDocuments():
            App.setActiveDocument(name)


def plan(doc, operation):
    """Call an already-imported trusted function. Return an uncommitted Change.

    The callable takes a disposable Document and may return a feature ID.
    Python callbacks are trusted code, with the user's full process privileges.
    No callback can be specified by the recipe format or loaded via the UI.
    """
    if not callable(operation):
        raise TypeError("Pass a trusted Python callable")
    epoch = doc.owner, doc.revision, doc.work
    with preserve_host():
        stage = Document(doc.units)
        try:
            stage.commit(
                stage.plan_design(doc.design, nodes=doc.nodes, parameters=doc.meta["parameters"])
            )
            stage.host.clearUndos()
            stage.make_work_part(doc.work)
            stage.wcs = doc.wcs
            result = operation(stage)
            if result is not None and not isinstance(result, str):
                raise ValueError("Return the result ID or None")
            if epoch != (doc.owner, doc.revision, doc.work):
                raise ValueError("The original document changed while the operation was running")
            return doc.plan_design(
                stage.design, result or "", stage.nodes, stage.meta["parameters"]
            )
        finally:
            stage.close()


def run(doc, operation):
    """Commit one validated operation in one undo transaction."""
    return doc.commit(plan(doc, operation))
