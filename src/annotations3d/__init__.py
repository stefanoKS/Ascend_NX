"""Native 3D annotations evaluated against the solved occurrences, with no drawing data."""


def evaluate(model, design, q=None):
    model.annotations = {}
    model.annotation_rules = {}
    if "annotations" in design["root"]:
        from .records import resolve

        resolve(model, design["root"]["annotations"], q)
    return model
