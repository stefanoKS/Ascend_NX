"""Bounded parameter equations extend the same data-only unit grammar as dimensions."""
import ast
import math

import Part
from FreeCAD import Vector

from core.units import Quantities, NUMBER_UNIT, UNITS, checked
from modeling.sections import TOL,placed


class Law(Quantities):
    def __init__(self,q):
        self.units=q.units
        self.values=dict(q.values)
        self.parameters=q.parameters
        self.busy=set()
        self.t=0

    def parse(self,expression):
        text=str(expression).strip().replace("°"," deg").replace("^","**")
        if len(text)>256:
            raise ValueError("Equation exceeds 256 characters")
        try:
            node=ast.parse(NUMBER_UNIT.sub(r"(\1*__\2)",text),mode="eval").body
        except (SyntaxError,RecursionError) as exc:
            raise ValueError("Enter an equation in t") from exc
        if sum(1 for _ in ast.walk(node))>96:
            raise ValueError("Simplify the equation")
        return node

    def _calc(self,expr):
        if isinstance(expr,ast.Name) and expr.id in ("t","pi"):
            return (self.t if expr.id=="t" else math.pi),None
        if isinstance(expr,ast.BinOp) and isinstance(expr.op,ast.Pow):
            arg,unit=self._calc(expr.left)
            power,dim=self._calc(expr.right)
            if dim or unit or abs(power)>16:
                raise ValueError("Use a unitless power from −16 to 16")
            return checked(arg**power),None
        if isinstance(expr,ast.Call):
            if not isinstance(expr.func,ast.Name) or len(expr.args)!=1 or expr.keywords:
                raise ValueError("Use a named function with one argument")
            arg,dim=self._calc(expr.args[0])
            name=expr.func.id
            if name=="abs":
                return abs(arg),dim
            if name in ("cos","sin","tan"):
                if dim not in ("angle",None):
                    raise ValueError("Trigonometric functions take angles")
                a=arg if dim else math.radians(arg)
                if name=="tan" and abs(math.cos(a))<1e-12:
                    raise ValueError("Tangent is undefined here")
                return checked(getattr(math,name)(a)),None
            if name in ("sqrt","exp","log") and dim is None:
                return checked(getattr(math,name)(arg)),None
            raise ValueError("Use sin, cos, tan, abs, sqrt, exp or log with compatible units")
        return super()._calc(expr)

    def position(self,eqs,t):
        self.t=t
        result=[]
        for key,expr in zip("XYZ",eqs):
            try:
                value,dim=self._calc(expr)
                if dim=="angle":
                    raise ValueError("An equation must return a distance")
                result.append(checked(value if dim else value*UNITS[self.units][0]))
            except (ArithmeticError,ValueError,TypeError) as exc:
                raise ValueError(f"{key} at t = {t:.8g} · {exc}") from exc
        return Vector(*result)


def law_curve(v,frame):
    law=Law(v.q)
    eqs=[law.parse(v.raw[k+"_law"]) for k in "xyz"]
    a,b=[v.number(k,None) for k in ("t_min","t_max")]
    if b-a<1e-9:
        raise ValueError("End parameter must exceed start")
    count=v.count("intervals",4,512)
    tolerance=v.positive("tolerance")
    while count<=2048:
        params=[a+(b-a)*i/count for i in range(count+1)]
        points=[law.position(eqs,t) for t in params]
        if any(p.distanceToPoint(q)<=TOL for p,q in zip(points,points[1:])):
            raise ValueError("The equation repeats adjacent points. Change the sampling or equations")
        c=Part.BSplineCurve()
        c.interpolate(Points=points,Parameters=params,Tolerance=TOL)
        # Non-midpoint probes catch harmonics aliased at the interpolation stations.
        error=0.
        for left,right in zip(params,params[1:]):
            for frac in (0.211324865405,0.5,0.788675134595):
                t=left+(right-left)*frac
                error=max(error,c.value(t).distanceToPoint(law.position(eqs,t)))
            if error>tolerance:
                break
        if error<=tolerance:
            return placed(c.toShape(),frame)
        count*=2
    raise ValueError("The sampled law exceeds tolerance. Shorten its range or relax the tolerance")
