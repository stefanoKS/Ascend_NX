"""Dimension-aware assembly predicates using the document's quantity grammar."""

import ast
import operator

from core.units import NUMBER_UNIT

_COMPARISONS = {
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
}


def condition(text, q):
    """Parse a bounded Boolean expression. Evaluate only quantity arithmetic and predicates."""
    if not isinstance(text, str) or len(text) > 256:
        raise ValueError("A suppression expression needs at most 256 characters")

    def compare(left, op, right):
        if type(op) not in _COMPARISONS:
            raise ValueError("Compare quantities using ==, !=, <, <=, > or >=")
        a, da = q._calc(left)
        b, db = q._calc(right)
        if da and db and da != db:
            raise ValueError("Compare quantities with matching units")
        if not da and db:
            a = q.read(a, db)
        if not db and da:
            b = q.read(b, da)
        return _COMPARISONS[type(op)](a, b)

    def test(node):
        if isinstance(node, ast.Constant) and type(node.value) is bool:
            return node.value
        if isinstance(node, ast.BoolOp):
            # Check both branches even when the first already decides a value.
            values = [test(x) for x in node.values]
            return all(values) if isinstance(node.op, ast.And) else any(values)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return not test(node.operand)
        if isinstance(node, ast.Compare):
            pairs = zip([node.left, *node.comparators], node.ops, node.comparators)
            return all([compare(a, op, b) for a, op, b in pairs])
        raise ValueError("Use a comparison such as Width > 50 mm")

    try:
        expression = NUMBER_UNIT.sub(r"(\1*__\2)", text.strip().replace("°", " deg"))
        root = ast.parse(expression, mode="eval").body
        # Suppression accepts comparisons and arithmetic. Keep function calls
        # in the named dimensions, outside the assembly predicate grammar.
        if any(isinstance(node, ast.Call) for node in ast.walk(root)):
            raise ValueError("Use a named expression for calculated functions in a comparison")
        return test(root)
    except (SyntaxError, ArithmeticError, RecursionError) as exc:
        raise ValueError("Check the suppression comparison, units and arithmetic") from exc
