"""Transactional FreeCAD document for a shared design workspace.

The only committed inputs live on native objects. Evaluations are disposable
projections of those properties. The WCS is session state.
"""

import json
import os
import re
import tempfile
from copy import deepcopy
from dataclasses import dataclass
from math import dist, isfinite
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

import FreeCAD as App

from . import design as graph
from .cad_values import rotation
from .features import FIELDS, MODES, evaluate, fields, key, reference_type
from .frames import ABS, ZERO, Frame
from .options import DISPLAY, captures

TYPES = {
    "csys": "App::Placement",
    "plane": "App::Plane",
    "axis": "App::Line",
    "point": "App::Point",
}
SCHEMA = "GPT_NX/M0/2"
LEGACY = "GPT_NX/M0/1"
DESIGN_SCHEMA = "GPT_NX/Design/1"


def migrate_v1(nodes):
    # Backfill only the settings that did not exist in the original datum build.
    for n in nodes.values():
        kind, mode = n["kind"], n["mode"]
        missing = {
            "plane": {
                "lift",
                "flip_lift",
                "flip_distance",
                "angle_type",
                "flip_angle",
                "center_x",
                "center_y",
            },
            "axis": {"reverse", "start", "extent"},
            "csys": {
                "grid",
                "scale",
                "sequence",
                "order",
                "pair",
                "flip_primary",
                "flip_secondary",
            },
            "point": set(),
        }[kind]
        for f in fields(kind, mode):
            if f in missing:
                n.setdefault(key(f), FIELDS[f][1])


def capture_frame(f):
    return [f.o, f.x, f.y, f.z]


def freeze(node, frame):
    kind = node["kind"]
    fixed = dict(kind=kind, mode="frozen", name=node["name"], capture=capture_frame(frame))
    for k in DISPLAY[kind]:
        fixed[k] = node[k]
    if "grid_options" in node:
        fixed["grid_options"] = node["grid_options"]
    if kind in ("axis", "plane"):
        fixed["reverse"] = False
    return fixed


def encoded(data):
    return json.dumps(data, allow_nan=False, separators=(",", ":"))


def placement(frame):
    r = App.Rotation(*(App.Vector(*v) for v in (frame.x, frame.y, frame.z)), "XYZ")
    return App.Placement(App.Vector(*frame.o), r)


def read_project(path, *, keep_model=False, previous=None):
    # Import only the versioned data subset. Do not instantiate arbitrary FCStd
    # objects, external links, expressions or proxies from a selected file.
    try:
        with ZipFile(path) as archive:
            if archive.getinfo("Document.xml").file_size > 256 * 1024 * 1024:
                raise ValueError("Document exceeds the 256 MiB metadata limit")
            xml = ElementTree.fromstring(archive.read("Document.xml"))
        objects = {}
        for obj in xml.findall("./ObjectData/Object"):
            name = obj.attrib["name"]
            if name in objects:
                raise ValueError("Duplicate object identity")
            objects[name] = obj

        def get(name, prop):
            elem = objects[name].find(f"./Properties/Property[@name='{prop}']/String")
            if elem is None:
                raise ValueError("Missing project information")
            return json.loads(elem.attrib["value"])

        meta = get("Project", "DatumProject")
        required={"schema","units","ids","parameters"}
        if meta["schema"]==DESIGN_SCHEMA:
            required.add("design")
        if meta["schema"] not in (SCHEMA, LEGACY, DESIGN_SCHEMA) or set(meta)!=required:
            raise ValueError("Unsupported project schema")
        ids = meta["ids"]
        if (
            not isinstance(ids, list)
            or len(set(ids)) != len(ids)
            or any(not re.fullmatch("D[0-9a-f]{32}", uid) for uid in ids)
            or set(objects) != {"Project", *ids}
        ):
            raise ValueError("Unexpected objects or invalid identities")
        nodes = {uid: get(uid, "DatumInputs") for uid in ids}
        if meta["schema"] == LEGACY:
            migrate_v1(nodes)
            meta["schema"] = SCHEMA
        if not isinstance(meta["parameters"], dict):
            raise ValueError("Invalid parameter table")
        result = evaluate(nodes, meta["units"], meta["parameters"])
        verified = None
        if 'design' in meta:
            verified = graph.evaluate(meta['design'],nodes,result,previous)
        types = {
            item.attrib["name"]: item.attrib["type"] for item in xml.findall("./Objects/Object")
        }
        expected = {k: TYPES[n["kind"]] for k, n in nodes.items()}
        if types != {"Project": "App::VarSet", **expected}:
            raise ValueError("Unexpected native object type")
        for uid in ids:
            props = objects[uid].find("Properties")
            links = props.findall("./Property[@name='DatumParents']/LinkList/Link")
            if [item.attrib["value"] for item in links] != result.parents[uid]:
                raise ValueError("Native dependencies disagree with the project")
            pose = props.find("./Property[@name='Placement']/PropertyPlacement").attrib
            xyz = tuple(float(pose[k]) for k in ("Px", "Py", "Pz"))
            quat = tuple(float(pose["Q" + str(i)]) for i in range(4))
            f = result.frames[uid]
            q = rotation(placement(f)).Q
            # Opposite quaternion signs describe exactly the same rotation.
            if (
                not all(map(isfinite, xyz + quat))
                or dist(xyz, f.o) > 1e-6
                or min(dist(q, quat), dist(q, tuple(-v for v in quat))) > 1e-9
            ):
                raise ValueError(f"Native placement differs from {nodes[uid]['name']}")
        return (meta, nodes, verified) if keep_model else (meta, nodes)
    except (
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        BadZipFile,
        ElementTree.ParseError,
        ValueError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise ValueError(f"Cannot read Ascend NX project (GPT_NX format) · {exc}") from exc


@dataclass(frozen=True)
class Change:
    owner: str
    revision: int
    uid: str
    data: str
    parameters: str
    result: object
    design: str
    model: object
    work: str


class Document:
    def __init__(self, units="mm"):
        self.result = evaluate({}, units, {})
        self.work = ""
        self.model = graph.evaluate(graph.empty(),{},self.result)
        self.host = App.newDocument("Datum")
        self.owner = uuid4().hex
        self.revision = 0
        self.wcs = ABS
        self.path = None
        obj = self.host.addObject("App::VarSet", "Project")
        obj.addProperty("App::PropertyString", "DatumProject", "Model")
        obj.DatumProject = encoded(dict(schema=SCHEMA, units=units, ids=[], parameters={}))
        self.host.recompute()
        self.host.UndoMode = 1
        self.saved = self.state()

    def _metadata(self):
        """Read through to host changes, sharing only immutable strings across edits.

        Each frame of a drag reads the design, units, and datum IDs repeatedly.
        Large embedded BREP payloads need decoding only once per distinct state.
        A direct native change or an undo also invalidates the cached value.
        """
        raw = self.host.getObject("Project").DatumProject
        if len(raw) < 65536:
            self._large_meta = None
            return json.loads(raw)
        cached = getattr(self, "_large_meta", None)
        if cached is None or cached[0] != raw:
            self._large_meta = (raw, json.loads(raw))
        return self._large_meta[1]

    @property
    def meta(self):
        data = self._metadata()
        return deepcopy(data) if self._large_meta else data

    @property
    def units(self):
        return self._metadata()["units"]

    @property
    def nodes(self):
        return {uid: json.loads(self.host.getObject(uid).DatumInputs) for uid in self._metadata()["ids"]}

    @property
    def design(self):
        return self.meta.get("design",graph.empty())

    @property
    def target(self):
        return self.model.owners[self.work]

    @property
    def local_nodes(self):
        return graph.work_datums(self.design,self.nodes,self.target)

    @property
    def active(self):
        return self.model.parts[self.target]

    @property
    def reference_nodes(self):
        return {**self.local_nodes,**self.active.geometry_datums}

    def make_work_part(self,path):
        if path not in self.model.owners:
            raise ValueError("Select an active occurrence")
        if path in self.model.unloaded:
            self.set_loaded([path],True)
        if self.work!=path:
            self.work=path
            self.reset_wcs()

    def set_loaded(self,paths,load=True):
        from assembly.components.loading import planned,install
        install(self.model,planned(self,paths,load))

    def _restore_work(self):
        while self.work not in self.model.owners:
            self.work=self.work.rpartition("/")[0]
            self.reset_wcs()

    @property
    def depth(self):
        return self.host.UndoCount

    def state(self):
        return encoded([self.meta, self.nodes])

    @property
    def dirty(self):
        return self.state() != self.saved

    def ref(self, uid):
        if uid == "WCS":
            return self.wcs
        if uid not in self.active.frames:
            raise ValueError(f"Unknown reference {uid}")
        return self.active.frames[uid]

    def coords(self, point, frame="ABS"):
        return self.ref(frame).local_point(self.ref(point).o)

    def measure(self, first, second):
        if any(reference_type(self.reference_nodes, r) != "plane" for r in (first, second)):
            raise ValueError("Choose two planes")
        return self.ref(first).plane_measure(self.ref(second))

    def align(self, uid):
        if reference_type(self.reference_nodes, uid) not in ("csys", "plane"):
            raise ValueError("Choose a frame or plane")
        self.wcs = self.ref(uid)

    def shifted_wcs(self, delta, angles):
        q = self.result.quantities
        return self.wcs.offset(
            tuple(q.read(t, "length") for t in delta), tuple(q.read(t, "angle") for t in angles)
        )

    def move_wcs(self, delta=ZERO, angles=ZERO):
        self.wcs = self.shifted_wcs(delta, angles)

    def reset_wcs(self):
        self.wcs = ABS

    def prepare(self, kind, name, uid=None, *, parameters=None, **inputs):
        nodes = self.nodes
        if uid is not None and (uid not in nodes or nodes[uid]["kind"] != kind):
            raise ValueError("Unknown edit target")
        old = nodes.get(uid, {})
        if kind not in MODES:
            raise ValueError("Choose a datum type")
        mode = inputs.pop("mode", old.get("mode", next(iter(MODES[kind]))))
        n = {"kind": kind, "mode": mode, "name": name}
        associative = inputs.pop("associative", True)
        if type(associative) is not bool:
            raise ValueError("Associative must be on or off")
        count = inputs.pop("count", 1)
        params = self.meta["parameters"] if parameters is None else parameters
        q=self.result.quantities
        if parameters is not None:
            from .units import Quantities
            q=Quantities(self.units,params)
        count = q.read(count, None)
        if not count.is_integer() or not 1 <= count <= 100:
            raise ValueError("Number of planes must be an integer from 1 to 100")
        if count != 1 and (kind != "plane" or mode != "offset" or uid):
            raise ValueError("A series requires a new offset plane")
        view = inputs.pop("view", None)
        fixed = inputs.pop("fixed_frame", None)
        if fixed is not None and (not isinstance(fixed, Frame) or mode != "frozen" or uid is not None):
            raise ValueError("A fixed placement requires a frame on a new fixed datum")
        freezing = mode == "frozen" and uid and old.get("mode") != "frozen"
        motions = inputs.pop("motions", [] if freezing else old.get("motions", []))
        if motions:
            n["motions"] = motions
        if freezing and kind in ("plane", "axis"):
            inputs.setdefault("reverse", False)
        if kind in ("plane", "csys") and ("grid_options" in inputs or "grid_options" in old):
            n["grid_options"] = inputs.pop("grid_options", old.get("grid_options", {}))
        all_key = "which" if kind == "plane" else "principal"
        group = (
            kind in ("axis", "plane")
            and mode in ("principal", "work")
            and inputs.get(all_key) == "All"
        )
        if group:
            if uid:
                raise ValueError("All is only available on creation")
            directions = ("XY", "YZ", "ZX") if kind == "plane" else ("X", "Y", "Z")
            inputs[all_key] = directions[0]
            n["name"] = name + " " + directions[0]
        for field in fields(kind, mode):
            k = key(field)
            same = mode == old.get("mode") or field in DISPLAY[kind] or field == "reverse"
            default = FIELDS[field][1]
            n[k] = inputs.pop(k, old.get(k, default) if same else default)
        if captures(kind, mode):
            if old.get("mode") == mode and view is None:
                n["capture"] = old["capture"]
            else:
                f = self.ref(uid) if freezing else self.wcs if fixed is None else fixed
                if mode == "view":
                    if not isinstance(view, Frame):
                        raise ValueError("Supply the current view")
                    f = Frame(f.o, view.x, view.y, view.z)
                n["capture"] = capture_frame(f)
        if inputs:
            raise ValueError("Unexpected inputs · " + ", ".join(inputs))
        uid = uid or "D" + uuid4().hex
        nodes[uid] = n
        created = [uid]
        if group:
            for direction in directions[1:]:
                token = "D" + uuid4().hex
                nodes[token] = {**n, all_key: direction, "name": name + " " + direction}
                created.append(token)
        for i in range(2, int(count) + 1):
            token = "D" + uuid4().hex
            # The first copy drives pitch. A parent edit regenerates all instances.
            instance = dict(
                kind=kind,
                name=f"{name} ({i})",
                mode="series",
                plane=n["plane"],
                other=uid,
                factor=i,
            )
            for k in fields(kind, "series"):
                instance.setdefault(k, n.get(k, FIELDS[k][1]))
            if "grid_options" in n:
                instance["grid_options"] = n["grid_options"]
            instance["reverse"] = False
            nodes[token] = instance
            created.append(token)
        if not associative:
            result = evaluate(nodes, self.units, params)
            for token in created:
                nodes[token] = freeze(nodes[token], result.frames[token])
        design=self.design
        if self.target!=graph.ROOT:
            known=self.nodes
            design[self.target]["datums"].extend(k for k in created if k not in known)
        return self._plan(uid, nodes, params, design)

    def _plan(self, uid, nodes, params, design=None):
        if design is None:
            design=self.design
        result = evaluate(nodes, self.units, params)
        content=encoded(design)
        try:
            proposed=json.loads(content)
            built=graph.evaluate(proposed,nodes,result,self.model)
            # A freed relation starts at the last valid solved location, even after restart.
            for pid,part in proposed.items():
                solved=built.parts[pid].poses
                for c in part["components"]:
                    if c["id"] in solved:
                        current=graph.pose(solved[c["id"]])
                        if any(dist(a,b)>1e-10 for a,b in zip(current,c["pose"])):
                            c["pose"]=current
            content=encoded(proposed)
        except (KeyError, TypeError, IndexError, AttributeError, RecursionError, ArithmeticError) as exc:
            raise ValueError(f"Invalid design input · {exc}") from exc
        return Change(self.owner, self.revision, uid, encoded(nodes), encoded(params),
                      result,content,built,self.work)

    def plan_design(self,design,uid="",nodes=None,parameters=None):
        return self._plan(uid, self.nodes if nodes is None else nodes,
                          self.meta["parameters"] if parameters is None else parameters,design)

    def plan_feature(self,op,name,args,uid=None,*,nested=None,parameters=None,**attributes):
        design=self.design
        history=design[self.target]["features"]
        if op=="extract_geometry" and "associative" in args:
            from detailing.extraction import snapshot
            args=dict(args)
            follow=args.pop("associative")
            if type(follow) is not bool:
                raise ValueError("Choose an associative or independent extraction")
            if not follow:
                if uid:
                    raise ValueError("Create a new extraction to make an independent copy")
                args=snapshot(self,args,parameters)
                op="imported"
        if op=="move_body" and "associative" in args:
            args=dict(args)
            keep=args.pop("associative")
            if type(keep) is not bool:
                raise ValueError("Specify whether to retain the placement references")
            if not keep and args.get("method")!="Fixed":
                from detailing.move_object import freeze
                q=self.result.quantities if parameters is None else evaluate(self.nodes,self.units,parameters).quantities
                args=freeze(args,q,self.active.frames,self.active.shapes)
        if op=="mirror" and "method" in args:
            from modeling.detail.part_mirror import bind
            args=bind(args,graph.index(history).get(uid,{}).get("args",{}))
        if op in ("block","cone","sphere","cylinder") and "associative" in args:
            args=dict(args)
            associative=args.pop("associative")
            if type(associative) is not bool:
                raise ValueError("Choose a valid associativity option")
            if not associative and not args.get("fixed_placement"):
                from modeling.primitives import freeze
                args=freeze(op,args,self.active.frames,self.active.shapes)
        if op=="point_set" and "associative" in args:
            args=dict(args)
            associative=args.pop("associative")
            if type(associative) is not bool:
                raise ValueError("Choose associative or fixed points")
            if not associative and not args.get("fixed_points"):
                from modeling.curve.point_sets import build as point_set
                q=evaluate(self.nodes,self.units,parameters if parameters is not None else self.meta["parameters"]).quantities
                shape=point_set({"count":5,**args},q,self.active.frames,self.active.shapes,graph.index(history))
                args={"fixed_points":[list(point.Point) for point in shape.Vertexes]}
        if op=="stock_plan" and uid is None:
            attributes.setdefault("construction",True)
            attributes.setdefault("hidden",True)
        if op=="flat_pattern":
            args={"keep_original":True,**args}
            if uid is None:
                attributes.setdefault("construction",True)
        if uid is not None and uid not in graph.index(history):
            raise ValueError("Select a feature in the current work part")
        if nested:
            if uid:
                rec=graph.index(history)[uid]
                history.insert(history.index(rec),nested)
            else:
                history.append(nested)
        if uid:
            current=graph.index(history)[uid]
            if current["op"]!=op:
                raise ValueError("Cannot change the feature type")
            current.update(name=name,args=args,**attributes)
        else:
            from .display import work_layer
            current=graph.feature(op,name,args,**attributes)
            if work_layer(design)!=1:
                current.setdefault("layer",work_layer(design))
            history.append(current)
            uid=current["id"]
        return self.plan_design(design,uid,parameters=parameters)

    def create(self,op,name,**args):
        return self.commit(self.plan_feature(op,name,args))

    def revise(self,uid,**updates):
        rec=graph.index(self.design[self.target]["features"])[uid]
        return self.commit(self.plan_feature(rec["op"],rec["name"],{**rec["args"],**updates},uid))

    def prepare_parameter(self, name, kind, formula):
        params = self.meta["parameters"]
        params[name] = [kind, formula]
        return self._plan("", self.nodes, params)

    def parameter(self, name, kind, formula):
        self.commit(self.prepare_parameter(name, kind, formula))

    def _edit(self, uid, changes):
        n = self.nodes.get(uid)
        if not n:
            raise ValueError("Unknown datum")
        return self.prepare(n["kind"], changes.pop("name", n["name"]), uid, **changes)

    def preview(self, uid, **changes):
        return self._edit(uid, changes).result.frames

    def add(self, kind, name, **fields):
        return self.commit(self.prepare(kind, name, **fields))

    def edit(self, uid, **changes):
        return self.commit(self._edit(uid, changes))

    def commit(self, change):
        if (change.owner, change.revision, change.work) != (self.owner, self.revision, self.work):
            raise ValueError("Stale preview. Reopen the command")
        nodes = json.loads(change.data)
        params = json.loads(change.parameters)
        result = evaluate(nodes, self.units, params)
        design = json.loads(change.design)
        if self.nodes == nodes and self.meta["parameters"] == params and self.design == design:
            return change.uid
        built=graph.evaluate(design,nodes,result,self.model)
        self.host.openTransaction("Edit design")
        try:
            self._write(nodes, params, result, design)
            self.host.commitTransaction()
        except Exception:
            self.host.abortTransaction()
            raise
        self.result = result
        self.model=built
        self._restore_work()
        self.revision += 1
        return change.uid

    def _write(self, nodes, params, result, design):
        meta = self.meta
        removed=set(meta["ids"])-set(nodes)
        if design!=graph.empty():
            meta.update(schema=DESIGN_SCHEMA,design=design)
        else:
            meta.pop("design",None)
            meta.update(schema=SCHEMA)
        meta.update(ids=list(nodes), parameters=params)
        self.host.getObject("Project").DatumProject = encoded(meta)
        for uid, n in nodes.items():
            obj = self.host.getObject(uid)
            if obj is None:
                obj = self.host.addObject(TYPES[n["kind"]], uid)
                if obj.Name != uid:
                    raise ValueError("Host changed the requested identity")
                obj.addProperty("App::PropertyString", "DatumInputs", "Model")
                obj.addProperty("App::PropertyLinkList", "DatumParents", "Model")
            if obj.DatumInputs != encoded(n):
                obj.DatumInputs = encoded(n)
                obj.Label = n["name"]
            obj.Placement = placement(result.frames[uid])
        for uid, parents in result.parents.items():
            obj = self.host.getObject(uid)
            if [p.Name for p in obj.DatumParents] != parents:
                obj.DatumParents = [self.host.getObject(p) for p in parents]
        for uid in removed:
            self.host.removeObject(uid)
        self.host.recompute()
        for obj in self.host.Objects:
            if not obj.isValid():
                raise ValueError(f"Cannot recompute {obj.Label}")

    def _rebuild(self):
        self.result = evaluate(self.nodes, self.units, self.meta["parameters"])
        self.model=graph.evaluate(self.design,self.nodes,self.result,self.model)
        self._restore_work()
        self.host.recompute()
        self.revision += 1

    def undo(self):
        if self.host.UndoCount:
            self.host.undo()
            self._rebuild()

    def redo(self):
        if self.host.RedoCount:
            self.host.redo()
            self._rebuild()

    def save(self, path, *, recovery=False):
        path = Path(path).absolute()
        with tempfile.TemporaryDirectory(prefix=".saving-", dir=path.parent) as tmp:
            stage = Path(tmp) / "part.FCStd"
            self.host.saveCopy(str(stage))
            meta, nodes = read_project(stage, previous=self.model if recovery else None)
            if meta != self.meta or nodes != self.nodes:
                raise ValueError("Save verification failed")
            with stage.open("rb+") as handle:
                os.fsync(handle.fileno())
            os.replace(stage, path)
        if not recovery:
            self.path = path
            self.saved = self.state()

    @classmethod
    def open(cls, path):
        meta, nodes, verified = read_project(path, keep_model=True)
        doc = cls(meta["units"])
        try:
            # The reader validated the imported geometry and all references.
            # Reuse exact signature matches in the normal plan and commit path.
            if verified is not None:
                doc.model = verified
            doc.commit(doc._plan("", nodes, meta["parameters"], meta.get("design")))
            doc.host.clearUndos()
            doc.path = Path(path).absolute()
            doc.saved = doc.state()
            return doc
        except Exception:
            doc.close()
            raise

    @classmethod
    def from_step(cls,path):
        from exchange.step import read_step
        root,products,report=read_step(path)
        doc=cls()
        try:
            from exchange.native_storage import import_plan
            doc.commit(import_plan(doc, root, products, report))
            doc.host.clearUndos()
            doc.saved=None
            return doc,report
        except Exception:
            doc.close()
            raise

    def export_step(self,path,scope="displayed",visible_only=False,selection=None,*,display_root="",visible=None,schema="AP214",units="mm",include_curves=False):
        from exchange.scope import products
        from exchange.step import write_step
        key,graph_data,warnings=products(self,scope,visible_only,selection,display_root=display_root,visible=visible,include_curves=include_curves)
        from exchange.audit import exclusions
        excluded=exclusions(self,scope,visible_only,selection,display_root=display_root,visible=visible,include_curves=include_curves)
        report=write_step(path,key,graph_data,schema=schema,units=units,include_curves=include_curves)
        report["excluded"]=excluded
        report["warnings"].extend(warnings)
        return report

    def close(self):
        if self.host is not None:
            App.closeDocument(self.host.Name)
            self.host = None
