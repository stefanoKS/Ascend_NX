"""Rigid body constraint evaluation, in parent coordinates, without touching host objects.

Dependencies outside a closed group solve first. Inside a group the moving and
reference frames may vary together. Both paths measure residual rank at the
solved pose instead of charging a fixed cost per mate.
"""

from math import atan2,cos,hypot,sin

from core.frames import ABS, Frame, add, sub, mul, dot, cross, rotate,unit
from core.design import index,token
from core.rigid import compose,unpack
from .components.deform import component_state
from .constraints.constraint_refs import resolve as reference_frame
from .constraints import cylindrical

KINDS=("Coaxial","Touch","Align","Distance","Parallel","Perpendicular","Angle",
       "Concentric","Coincident","Lock rotation","Rigid","Slide","Hinge","Cylindrical","Ball","Planar","Bond","Center","Auto Align")


class MateConflict(ValueError):
    """A conflicting local set with IDs usable for an explicit previewed repair."""

    def __init__(self, message, relations=()):
        super().__init__(message)
        self.relations=tuple(relations)


def mate(kind,moving,reference="",local="ABS.Z",remote="ABS.Z",**settings):
    name=settings.pop("name",kind)
    return dict(id=token("M"),name=name,kind=kind,moving=moving,reference=reference,
                local=local,remote=remote,**settings)


def oriented(f,axis,angle):
    return Frame(f.o,*(rotate(v,axis,angle) for v in (f.x,f.y,f.z)))


def _angle_frame(reference,about):
    """Signed projected angle, measured from the reference normal about an explicit axis."""
    z=about.z
    x=unit(sub(reference.z,mul(z,dot(reference.z,z))),"Reference projection on angle plane")
    return Frame(about.o,x,cross(z,x),z)


def _azimuth(direction,b):
    x,y=dot(direction,b.x),dot(direction,b.y)
    size=hypot(x,y)
    if size<1e-8:
        raise ValueError("The moving direction is parallel to the angle axis. Choose a different axis.")
    return x/size,y/size


def constraints(p,result,parts,q,cid,cs,records,*,local_refs=()):
    rows=[]
    for m in records:
        k=m["kind"]
        if k not in KINDS and k!="Fit":
            raise ValueError("Unknown assembly constraint "+k)
        ref=m["reference"]
        try:
            from .constraints.relations import middle
            base=result.poses[ref] if ref and ref not in local_refs else ABS
            if k=="Bond":
                rows.append(("Rigid",ABS,compose(base,unpack(m["bond"])),0,0,False))
                continue
            local_part=component_state(result,parts,cs[cid])
            remote_part=component_state(result,parts,cs[ref]) if ref else result
            local,remote=local_part.frames,remote_part.frames
            if k=="Fit":
                from .constraints.fit import resolve
                k,a,b=resolve(local_part,remote_part,m,q)
            else:
                a=reference_frame(local_part,m["local"])
                b=reference_frame(remote_part,m["remote"])
            if k=="Cylindrical":
                a=cylindrical.station(local_part,a,m.get("local2"))
                b=cylindrical.station(remote_part,b,m.get("remote2"))
            if k=="Center":
                if m.get("local2"):
                    a=middle(a,local[m["local2"]])
                if not m.get("remote2"):
                    raise ValueError("Select both reference boundaries for Center")
                b=middle(b,remote[m["remote2"]])
                k="Align"
            if k=="Auto Align":
                k=m["inferred"]
                if k not in ("Coaxial","Align","Coincident","Rigid"):
                    raise ValueError("Unrecognized automatic constraint")
                if m.get("opposed"):
                    b=b.reversed()
            b=compose(base,b)
            if m.get("about"):
                if k!="Angle" or m.get("lock"):
                    raise ValueError("Choose Angle and turn off rotation lock for a signed angle")
                about=compose(base,reference_frame(remote_part,m["about"]))
                b=_angle_frame(b.reversed() if m.get("reverse") else b,about)
                k="Directed angle"
        except KeyError as exc:
            raise ValueError(m["name"]+" · Reselect the missing component or geometry") from exc
        if m.get("reverse") and k!="Directed angle":
            b=b.reversed()
        if k=="Cylindrical":
            rows.append(cylindrical.row(m,q,a,b))
            continue
        angle=q.read(m.get("angle",90 if k=="Perpendicular" else 0),"angle")
        offset=q.read(m.get("distance",0),"length")
        if k=="Angle" and not 0<=angle<=3.141592653589794:
            raise ValueError("Use an angle between 0 and 180 degrees")
        rows.append((k,a,b,angle,offset,m.get("lock",False)))
    return rows


def residuals(frame,rows,*,mobility=False):
    r=[]
    for k,a,b,angle,offset,lock in rows:
        f=compose(frame,a)
        if k=="Cylindrical":
            r.extend(cylindrical.errors(f,b,angle,offset,mobility))
            continue
        delta=sub(f.o,b.o)
        if k in ("Align","Touch","Distance","Coaxial","Concentric","Parallel","Rigid","Slide","Hinge","Planar"):
            r.extend(sub(f.z,b.z))
        if k in ("Touch","Distance","Align","Planar"):
            r.append(dot(delta,b.z)-offset)
        if k in ("Coaxial","Slide"):
            r.extend(cross(delta,b.z))
        if k in ("Concentric","Coincident","Rigid","Hinge","Ball"):
            r.extend(sub(delta,mul(b.z,offset)))
        if k=="Perpendicular":
            r.append(dot(f.z,b.z))
        if k=="Angle":
            if abs(sin(angle))<1e-9:
                r.extend(sub(f.z,mul(b.z,cos(angle))))
            else:
                r.append(dot(f.z,b.z)-cos(angle))
        if k=="Directed angle":
            x,y=_azimuth(f.z,b)
            r.extend((x-cos(angle),y-sin(angle)))
        if k in ("Rigid","Slide","Lock rotation") or lock:
            r.extend(sub(f.x,rotate(b.x,b.z,angle)))
    return r


def seed_pose(pose,rows):
    """An exact solution for a common chain, also avoids singular starts at 180°."""
    for k,a,b,angle,offset,lock in rows:
        if k=="Cylindrical":
            pose=seed_pose(pose,[("Coaxial",a,b,0,0,False)])
            aligned=compose(pose,a)
            angle=angle.project(cylindrical.clocking(aligned,b))
            offset=offset.project(dot(sub(aligned.o,b.o),b.z))
            k="Rigid"
        f=compose(pose,a)
        if k=="Directed angle":
            x,y=_azimuth(f.z,b)
            pose=oriented(pose,b.z,angle-atan2(y,x))
            continue
        if k in ("Angle","Perpendicular","Touch","Distance","Align","Planar","Coaxial","Concentric","Parallel","Rigid","Slide","Hinge"):
            axis=cross(f.z,b.z)
            size=hypot(*axis)
            current=atan2(size,dot(f.z,b.z))
            # This is the sine of a correction between two already unit vectors.
            # Tiny solved rotations are valid even below a point-distance tolerance.
            axis=mul(axis,1/size) if size>1e-12 else f.x
            target=(angle if k=="Angle" else 1.5707963267948966 if k=="Perpendicular" else 0)
            pose=oriented(pose,axis,current-target)
        if k in ("Rigid","Slide","Lock rotation") or lock:
            x=compose(pose,a).x
            pose=oriented(pose,b.z,atan2(dot(cross(x,b.x),b.z),dot(x,b.x))+angle)
        d=sub(compose(pose,a).o,b.o)
        if k in ("Touch","Distance","Align","Planar"):
            delta=mul(b.z,offset-dot(d,b.z))
        elif k in ("Coaxial","Slide"):
            delta=sub(mul(b.z,dot(d,b.z)),d)
        elif k in ("Concentric","Coincident","Rigid","Hinge","Ball"):
            delta=sub(mul(b.z,offset),d)
        else:
            continue
        pose=Frame(add(pose.o,delta),pose.x,pose.y,pose.z)
    return pose


def perturb(seed,x):
    f=seed
    v=tuple(float(a) for a in x[3:])
    size=hypot(*v)
    if size>1e-12:
        f=oriented(seed,mul(v,1/size),size)
    return Frame(add(seed.o,tuple(float(a) for a in x[:3])),f.x,f.y,f.z)


def tangent(pose,rows):
    """Residual Jacobian for parent-frame translation and rotation about the body origin."""
    import numpy as np
    def sample(delta):
        return np.asarray(residuals(perturb(pose,delta),rows,mobility=True),dtype=float)
    eps=1e-6
    return np.array([(sample(d)-sample(-d))/(2*eps) for d in np.eye(6)*eps]).T


def solve_pose(pose,rows,grounded,records=None,*,redundant=None):
    import numpy as np
    def errors(f):
        return np.asarray(residuals(f,rows),dtype=float)
    if not grounded:
        pose=seed_pose(pose,rows)
        if max(abs(errors(pose)))>1e-8:
            from scipy.optimize import least_squares
            seed=pose
            sol=least_squares(lambda x:errors(perturb(seed,x)),np.zeros(6),method="trf",
                              ftol=1e-13,xtol=1e-13,gtol=1e-13,max_nfev=200)
            pose=perturb(seed,sol.x)
    residual=max(abs(errors(pose)))
    if residual>1e-7:
        raise MateConflict(f"Constraint conflict (remaining error {residual:.5g})")
    if grounded:
        return pose,0,["Fixed"]
    rank=0
    warnings=[]
    jac=tangent(pose,rows)
    for i in range(1,len(rows)+1):
        end=len(residuals(pose,rows[:i]))
        m=jac[:end]
        new_rank=int(np.linalg.matrix_rank(m,tol=1e-7))
        if new_rank==rank:
            warnings.append("Redundant relation "+(records[i-1]["name"] if records else str(i)))
            if records and redundant is not None:
                redundant.add(records[i-1]["id"])
        rank=new_rank
    return pose,6-rank,warnings


def _conflicts(frame,rows,grounded,records):
    """Try each omission on small sets. Report a conflicting subset, never edit it."""
    keep=list(range(len(rows)))
    if 1<len(rows)<=8:
        for index_ in range(len(rows)):
            trial=[i for i in keep if i!=index_]
            if not trial:
                break
            try:
                solve_pose(frame,[rows[i] for i in trial],grounded)
            except MateConflict:
                keep=trial
            except (ValueError,ArithmeticError):
                pass
    return [records[i] for i in keep]


def solve(p,result,parts,q,previous=None):
    from .configuration import drivers
    from .kinematics.loops import groups, solve_group
    from .motion import motion_rules,driven_rows
    result.redundant_mates=set()
    result.loop_tangents={}
    driven=drivers(p,result,q,parts)
    result.placement_sources={cid:rule.sources for cid,rule in driven.items()}
    placements,drives=motion_rules(p,result,q)
    if placements.keys() & driven.keys():
        raise ValueError("Edit the component pattern before changing a driven placement")
    cs=index(p["components"])
    by_moving={cid:[] for cid in cs}
    for m in p["mates"]:
        if m["moving"] not in cs or (m["reference"] and m["reference"] not in cs):
            raise ValueError(m["name"]+" · Missing component. Resolve this relation before removing it.")
        if m["moving"]==m["reference"]:
            raise ValueError("Select two different components")
        if not m.get("suppressed"):
            by_moving[m["moving"]].append(m)
    for group in groups(cs,by_moving,driven):
        if len(group)>1:
            solve_group(group,p,result,parts,q,cs,placements,driven,drives,previous)
            continue
        cid=group[0]
        c=cs[cid]
        records=by_moving[cid]
        if cid in placements:
            f,fixed=placements[cid],True
        elif cid in driven:
            f=driven[cid].solved(result.poses)
            fixed=True
        else:
            f=unpack(c["pose"])
            fixed=c.get("fixed",False)
        dof=0 if fixed else 6
        warnings=[]
        if records:
            try:
                rows=constraints(p,result,parts,q,cid,cs,records)
                rows=driven_rows(records,rows,drives)
                f,dof,warnings=solve_pose(f,rows,fixed,records,redundant=result.redundant_mates)
            except MateConflict as exc:
                conflicts=_conflicts(f,rows,fixed,records)
                names=", ".join(m["name"] for m in conflicts)
                if fixed:
                    cause=("Placement rule" if cid in placements else "Pattern placement"
                           if cid in driven else "Fixed component")
                    names=f"{cause} · {names}"
                raise MateConflict(f"{c['name']} · {names} · {exc}",[m["id"] for m in conflicts]) from exc
            except ValueError as exc:
                names=", ".join(m["name"] for m in records)
                raise ValueError(f"{c['name']} · {names} · {exc}") from exc
        result.poses[cid]=f
        result.freedom[cid]=dof
        result.diagnostics[cid]=warnings
