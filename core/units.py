"""Small dimension-checked arithmetic language. No evaluation of user code."""

import ast
import keyword
import math
import re

UNITS = {
    "mm": (1.0, "length"),
    "in": (25.4, "length"),
    "deg": (math.pi / 180, "angle"),
    "rad": (1.0, "angle"),
    "cm": (10.0, "length"),
    "m": (1000.0, "length"),
}
LITERAL = re.compile(
    r"\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?)\s*(mm|cm|m|in|deg|rad|°)?\s*\Z"
)
NUMBER_UNIT = re.compile(
    r"(?<![\w.])((?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?)\s*(mm|cm|in|deg|rad|m)\b"
)


def checked(value):
    if type(value) not in (float, int) or not math.isfinite(value) or abs(value) > 1e15:
        raise ValueError("Enter a finite number within ±1e15")
    return float(value)


class Quantities:
    def __init__(self, units, parameters):
        if units not in ("mm", "in"):
            raise ValueError("Part units must be mm or in")
        self.units = units
        self.values = {}
        self.parameters = parameters
        self.busy = set()
        for key in parameters:
            if (
                not key.isidentifier()
                or keyword.iskeyword(key)
                or key.startswith("_")
                or key in UNITS
            ):
                raise ValueError(f"Invalid parameter name {key}")
            self.resolve(key)

    def resolve(self, key):
        if key in self.values:
            return self.values[key]
        if key not in self.parameters:
            raise ValueError(f"Unknown parameter or unit {key}")
        if key in self.busy:
            raise ValueError(f"Circular expression involving {key}")
        self.busy.add(key)
        kind, form = self.parameters[key]
        try:
            if kind not in ("length", "angle", "scalar"):
                raise ValueError("Choose length, angle or number")
            dimension = None if kind == "scalar" else kind
            self.values[key] = self.read(form, dimension), dimension
            return self.values[key]
        except ValueError as exc:
            raise ValueError(f"{key} · {exc}") from exc
        finally:
            self.busy.remove(key)

    def read(self, form, kind):
        if kind == "scalar":
            kind = None
        try:
            if isinstance(form, str):
                if len(form) > 256:
                    raise ValueError("Expression too long")
                source = NUMBER_UNIT.sub(
                    r"(\1*__\2)", form.strip().replace("°", " deg").replace("^", "**")
                )
                expr = ast.parse(source, mode="eval").body
                if sum(1 for _ in ast.walk(expr)) > 120:
                    raise ValueError("Simplify the expression")
                value, dim = self._calc(expr)
            else:
                value, dim = checked(form), None
            if dim is None:
                scale = {"length": UNITS[self.units][0], "angle": UNITS["deg"][0], None: 1.0}[kind]
                return checked(value * scale)
            if dim != kind:
                raise ValueError(f"Expected {kind or 'unitless number'}, got {dim}")
            return checked(value)
        except (SyntaxError, ZeroDivisionError, OverflowError, RecursionError) as exc:
            raise ValueError(f"Invalid expression or unit · {form}") from exc

    def _calc(self, expr):
        if isinstance(expr, ast.Constant):
            return checked(expr.value), None
        if isinstance(expr, ast.Name):
            if expr.id.startswith("__") and expr.id[2:] in UNITS:
                return UNITS[expr.id[2:]]
            if expr.id == "pi" and expr.id not in self.parameters:
                return math.pi, None
            return self.resolve(expr.id)
        if isinstance(expr, ast.Call):
            if (
                not isinstance(expr.func, ast.Name)
                or expr.keywords
                or not 1 <= len(expr.args) <= 12
            ):
                raise ValueError("Choose a supported function with numeric arguments")
            return calculate(expr.func.id, [self._calc(a) for a in expr.args])
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, (ast.USub, ast.UAdd)):
            n, d = self._calc(expr.operand)
            return (-n if isinstance(expr.op, ast.USub) else n), d
        if isinstance(expr, ast.BinOp):
            a, da = self._calc(expr.left)
            b, db = self._calc(expr.right)
            op = expr.op
            if isinstance(op, ast.Pow) and da is None and db is None and abs(b) <= 16:
                return checked(math.pow(a, b)), None
            if isinstance(op, (ast.Add, ast.Sub)) and da == db:
                return checked(a + b if isinstance(op, ast.Add) else a - b), da
            if isinstance(op, ast.Mult) and (da is None or db is None):
                return checked(a * b), da or db
            if isinstance(op, ast.Div) and db in (None, da):
                return checked(a / b), None if da == db else da
        raise ValueError("Use matching units with + and −, and a scalar for scaling")


def calculate(name, args):
    """An allowlist of dimensional operations. No Python objects are exposed."""
    nums, dims = zip(*args)
    value, dim = args[0]
    if len(args) == 1:
        if name == "abs":
            return abs(value), dim
        if name in ("sin", "cos", "tan") and dim in (None, "angle"):
            angle = value if dim else math.radians(value)
            if name == "tan" and abs(math.cos(angle)) < 1e-12:
                raise ValueError("Tangent is undefined at this angle")
            return checked(getattr(math, name)(angle)), None
        if name in ("asin", "acos", "atan") and dim is None:
            return checked(getattr(math, name)(value)), "angle"
        if name in ("sqrt", "floor", "ceil", "exp", "log", "log10") and dim is None:
            return checked(getattr(math, name)(value)), None
        if name == "round" and dim is None:
            return checked(round(value)), None
    if len(set(dims)) == 1:
        if name in ("min", "max", "hypot") and len(args) > 1:
            if name == "hypot":
                return checked(math.hypot(*nums)), dim
            return (min if name == "min" else max)(nums), dim
        if name == "atan2" and len(args) == 2:
            if nums == (0, 0):
                raise ValueError("A zero vector has no angle")
            return math.atan2(*nums), "angle"
        if name == "clamp" and len(args) == 3:
            x, lo, hi = nums
            if hi < lo:
                raise ValueError("The upper limit must be at least the lower limit")
            return min(hi, max(x, lo)), dim
    raise ValueError(f"Check the function name, argument count and units for {name}")


def value_text(quantity, units):
    value, kind = quantity
    if kind is None:
        return f"{value:.9g}"
    unit = units if kind == "length" else "deg"
    return f"{value / UNITS[unit][0]:.9g} {unit}"
