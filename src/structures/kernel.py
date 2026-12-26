"""Feature entry point. Rebuild in work-part coordinates using prior supports."""

from .fields import DEFAULTS, CHOICES


def build(op, args, q, frames, shapes):
    from modeling.sections import Inputs
    from .members import member
    from .geometry import trim
    from .welds import fillet, spot

    if op not in DEFAULTS:
        raise ValueError("Choose a frame or weld command")
    data = {**DEFAULTS[op], **args}
    v = Inputs(data, q)
    for key in data.keys() & CHOICES.keys():
        if data[key] not in CHOICES[key]:
            raise ValueError("Select a supported " + key.replace("_", " "))

    def frame(key):
        if data[key] not in frames:
            raise ValueError("Select an existing " + key.replace("_", " "))
        return frames[data[key]]

    def shape(key):
        if data[key] not in shapes:
            raise ValueError(
                {
                    "target": "Select the member to trim",
                    "other": "Pick the second support body",
                    "source": "Select a path or seam edge",
                }[key]
            )
        return shapes[data[key]]

    if op == "frame_member":
        return member(v, shape("source") if data["source"] else None, frame("frame"))
    if op == "frame_trim" and data["treatment"] == "Plane":
        return trim(v, shape("target"), None, frame("end_plane"))
    if (
        data.get("target", data.get("source"))
        and data.get("target", data.get("source")) == data["other"]
    ):
        raise ValueError("Choose two different bodies")
    other = shape("other")
    if op == "frame_trim":
        return trim(v, shape("target"), other, None)
    if op == "fillet_weld":
        return fillet(v, shape("source"), other)
    return spot(v, shape("target"), other, frame("frame"))
