"""Record reproducible per-action checks during a successful test discovery.

An individual assertion suite supplies the numerical expectation and what it
actually exercised for recovery, undo and persistence. Reporting stays inactive
during normal use. Targeted unittest runs still execute every comparison.
"""

from contextlib import contextmanager
import json
import math
from numbers import Real
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time

cases = []
current = ""
started = 0


def begin(test):
    global current, started
    current = test.id()
    started = time.perf_counter()


def _values(value):
    if isinstance(value, dict):
        return {str(k): _values(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_values(v) for v in value]
    if type(value) in (int, bool, str) or value is None:
        return value
    if isinstance(value, Real):
        if math.isfinite(value):
            return float(value)
        raise AssertionError("Expected a finite measured value")
    raise AssertionError("Use JSON values for measurements, received " + type(value).__name__)


def match(expected, actual, atol=1e-6, key="result"):
    """Require the same structure and compare numbers in the declared input units."""
    if isinstance(expected, dict) and isinstance(actual, dict) and expected.keys() == actual.keys():
        for k, v in expected.items():
            match(v, actual[k], atol, key + "." + k)
        return
    if (
        isinstance(expected, (list, tuple))
        and isinstance(actual, (list, tuple))
        and len(expected) == len(actual)
    ):
        for i, (v, w) in enumerate(zip(expected, actual)):
            match(v, w, atol, f"{key}[{i}]")
        return
    if type(expected) in (int, float) and type(actual) in (int, float):
        if math.isclose(expected, actual, rel_tol=0, abs_tol=atol):
            return
    elif type(expected) is type(actual) and expected == actual:
        return
    # Deliberately avoid expanding a BRep or entire file in test logs.
    raise AssertionError(f"{key} expected {str(expected)[:300]}, measured {str(actual)[:300]}")


def record(code, action, expected, actual, recovery, undo, persistence, *, atol=1e-6, limits=""):
    """Log one measured command. Each note must describe an executed check or a real exclusion."""
    if not re.fullmatch(r"[A-Z]\d{3}", code):
        raise AssertionError("One register ID is required for each measurement")
    if not all(isinstance(s, str) and s.strip() for s in (action, recovery, undo, persistence)):
        raise AssertionError(code + " needs the action, recovery, undo and persistence notes")
    if not math.isfinite(atol) or atol < 0:
        raise AssertionError("Use a finite, nonnegative absolute tolerance")
    expected, actual = _values(expected), _values(actual)
    match(expected, actual, atol, code)
    if current:
        cases.append(
            dict(
                code=code,
                test=current,
                action=action,
                expected=expected,
                actual=actual,
                tolerance=atol,
                recovery=recovery,
                undo=undo,
                persistence=persistence,
                limits=limits,
                elapsed_in_test_s=round(time.perf_counter() - started, 6),
            )
        )


def _state(a, b, operation):
    if a != b:
        match(json.loads(a), json.loads(b), 1e-8, operation)


def undo_redo(doc, before):
    """Check the immediate preceding transaction, then restore the accepted result."""
    after = doc.state()
    if after == before or doc.depth < 1:
        raise AssertionError("No committed change available for undo")
    doc.undo()
    _state(before, doc.state(), "Undo")
    doc.redo()
    _state(after, doc.state(), "Redo")


@contextmanager
def reopened(doc):
    """Reopen a verified native save copy without changing document path or saved state."""
    from core.model import Document

    before = doc.state()
    with TemporaryDirectory() as folder:
        file = Path(folder) / "Test.FCStd"
        doc.save(file, recovery=True)
        other = Document.open(file)
        try:
            _state(before, other.state(), "Reopen")
            if doc.work and doc.work in other.model.world:
                other.make_work_part(doc.work)
            yield other
        finally:
            other.close()
    _state(before, doc.state(), "Reopen changed the source")


def roundtrip(doc, inspect=None):
    """Check native data, regenerated local geometry, topology and all absolute placements."""
    with reopened(doc) as other:

        def snapshot(model):
            def measures(shape):
                return [
                    len(shape.Solids),
                    len(shape.Faces),
                    len(shape.Edges),
                    shape.Area,
                    shape.Length,
                    sum(s.Volume for s in shape.Solids),
                ]

            return _values(
                dict(
                    shapes={
                        pid: {k: measures(s) for k, s in part.shapes.items()}
                        for pid, part in model.parts.items()
                    },
                    poses={p: (f.o, f.x, f.y, f.z) for p, f in model.world.items()},
                )
            )

        match(snapshot(doc.model), snapshot(other.model), 1e-6, "Regenerated model")
        if inspect is not None:
            inspect(other)


def publish(report, docs, register):
    scope = {
        code: name.strip() for code, stage, name in register if stage in ("M1", "M2", "M3", "M4")
    }
    available = {}
    passed = set(report["passed"])
    for row in cases:
        if row["code"] not in scope or row["test"] not in passed:
            raise ValueError("Unexpected test record for " + row["code"])
        available.setdefault(row["code"], []).append(row)
    ordered = [row for key in scope for row in available.get(key, [])]
    data = {
        k: report[k]
        for k in (
            "source_sha256",
            "command",
            "started_utc",
            "freecad",
            "occt",
            "python",
            "system",
            "qt",
        )
    }
    data.update(covered=len(available), core_rows=len(scope), records=ordered)
    (docs / "evidence/actions.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8"
    )
    lines = [
        "# Individual command checks",
        "",
        f"The [last verified build](evidence/regression.json) recorded a specific example for **{len(available)} of {len(scope)}** M1–M4 commands. The earlier [39 M0 checks](M0.md) are tracked separately. [Download the measurements](evidence/actions.json) with full precision and test identifiers.",
        "",
        "Each recorded result comes from a passing test. The action and recovery notes describe its scope. An entry may cover a limited input class. A non-applicable or missing check stays visible. Product qualification and independent compatibility are separate decisions. Run `./run.cmd verify` to reproduce the suite.",
        "",
    ]

    def fmt(obj):
        if isinstance(obj, float):
            return f"{obj:.8g}"
        if isinstance(obj, dict):
            return ", ".join(k.replace("_", " ") + " " + fmt(v) for k, v in obj.items())
        if isinstance(obj, list):
            return "[" + ", ".join(fmt(v) for v in obj) + "]"
        return str(obj)

    for code, title in scope.items():
        lines.extend(["## " + code + " · " + title, ""])
        if code not in available:
            lines.extend(["No individually recorded example yet.", ""])
        for row in available.get(code, []):
            module = row["test"].rsplit(".", 2)[0]
            path = module.replace(".", "/") + ".py"
            lines.extend(
                [
                    row["action"] + " [Test](" + ("../" + path) + ")",
                    "",
                    "- **Expected** " + fmt(row["expected"]),
                    "- **Measured** " + fmt(row["actual"]),
                    "- **Recovery** " + row["recovery"],
                    "- **Undo** " + row["undo"],
                    "- **Reopen** " + row["persistence"],
                ]
            )
            if row["limits"]:
                lines.append("- **Scope** " + row["limits"])
            lines.append("")
    (docs / "ACTIONS.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    return len(available)
