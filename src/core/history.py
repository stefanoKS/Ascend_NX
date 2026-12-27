"""Dependency-checked history evaluation. All operations work on definition-local shapes."""

import json
import re
from math import dist

from .cad_values import center_of_mass
from .design import index, unpacked_shape
from .feature_inputs import section_plane,sketch_plane,point_anchors,resolve_hole
from .frames import ABS, X, Y,Z, Frame, dot, mul
from .topology import all_planes,add_supports
from .geometry_datums import METHODS as DATUM_METHODS,derive

PLANES={
    "Top":ABS, "Bottom":ABS.reversed(),
    "Right":Frame((0,0,0),Y,Z,X), "Left":Frame((0,0,0),Y,Z,X).reversed(),
    "Front":Frame((0,0,0),X,Z,(0,-1,0)), "Back":Frame((0,0,0),X,Z,(0,-1,0)).reversed()
}
REFERENCES=("section","tool","base","target","guide","second","source","profile","path","other")
REFERENCES+=tuple(f"{law}_{ref}" for law in ("length","opposite","angle") for ref in ("curve","baseline"))
FRAME_KEYS=("plane","x_plane","y_plane","head_plane","start_plane","axis","horizontal","direction","frame","end_plane","axis2","start_ref","end_ref","origin","position","destination","station_point")


def support_planes(shape):
    """Principal, outward planar supports. Multiple candidates at an extreme are ambiguous."""
    import Part
    candidates={name:[] for name in PLANES}
    for face in shape.Faces:
        if not isinstance(face.Surface,Part.Plane):
            continue
        normal=tuple(face.normalAt(0,0))
        for name,basis in PLANES.items():
            if dist(normal,basis.z)<1e-7:
                offset=dot(tuple(center_of_mass(face)),normal)
                candidates[name].append((offset,face))
                break
    for name,options in candidates.items():
        if not options:
            continue
        options.sort(key=lambda x:-x[0])
        offset,face=options[0]
        if len(options)>1 and offset-options[1][0]<1e-7:
            continue
        b=PLANES[name]
        yield name,Frame(mul(b.z,offset),b.x,b.y,b.z),face


def face_reference(fid,shape,subname):
    if not subname.startswith("Face"):
        raise ValueError("Pick a planar face")
    candidate=shape.getElement(subname)
    for name,_,face in all_planes(shape):
        if face.isSame(candidate):
            return fid+"."+name
    raise ValueError("Use an unambiguous planar face or a datum plane")


def anchors(built,fid,op,args,q,shape):
    from modeling.detail.patterns import OPERATIONS
    if op in ("hole","threaded_hole"):
        from machining.holes import anchors as hole_anchors
        hole_anchors(built,fid,op,args,q,shape)
    elif op=="mirror" and "method" in args:
        from modeling.detail.part_mirror import anchors as mirror_axes
        mirror_axes(built,fid,op,args,q,shape)
    elif op in OPERATIONS:
        from modeling.detail.patterns import anchors as pattern_axes
        pattern_axes(built,fid,op,args,q,shape)
    elif op in ("cylinder","cone"):
        from modeling.primitives import resolve as primitive_size
        built.anchors[fid+".Axis"]=primitive_size(op,args,q,built.frames,built.shapes).base
    elif op=="revolve":
        from modeling.extents.revolution_limits import axis_frame
        built.anchors[fid+".Axis"]=axis_frame(args,built.frames)
    if shape.Faces:
        add_supports(built,fid,shape)
    built.frames.update(built.anchors)


def referenced(args):
    if "elements" in args:
        from sketching.references import sources
        yield from sources(args)
    for key in REFERENCES:
        if args.get(key) and isinstance(args[key],str):
            yield args[key].split(".")[0]
    for key in ("sections","tools","guides","targets"):
        yield from args.get(key,[])
    if "station_sources" in args:
        sources = args["station_sources"]
        if (not isinstance(sources, (list, tuple))
                or not all(isinstance(uid, str) and uid for uid in sources)
                or len(set(sources)) != len(sources)):
            raise ValueError("Choose distinct source features for the joined stations")
        # Versioned path tokens contain owner slots. Parent identifiers stay
        # in the feature arguments for repair, copy and rebuild invalidation.
        yield from sources
    if "curve_snaps" in args:
        from modeling.curve.snap_points import curve_links
        for link in curve_links(args).values():
            yield link["owner"]
            if link["kind"] == "intersection":
                yield link["other"]["owner"]
    for ref in args.get("point_refs",[]):
        if not isinstance(ref,str) or not ref:
            raise ValueError("Select a valid point reference")
        yield ref.partition(".")[0]
    for key in FRAME_KEYS:
        if isinstance(args.get(key),str) and args[key]:
            yield args[key].split(".")[0]


def consumed(op,args):
    """A history item remains editable after a downstream result replaces it."""
    if op=="law_extension" and "reference" in args:
        return {args["target"]} if args.get("join_source") else set()
    if op=="thicken":
        from modeling.surface.thicken import consumed as thicken_inputs
        return thicken_inputs(args)
    if op=="boolean":
        hidden=set() if args.get("retain_target") else {args.get("target"),*args.get("targets",[])}
        if not args.get("retain_tool"):
            hidden.update([args.get("tool"),*args.get("tools",[])])
        return hidden-{None,""}
    if op=="extract_geometry":
        return {args["target"]} if args.get("hide_original") else set()
    if op=="move_body" and "method" in args:
        from detailing.move_object import objects
        return set() if args.get("copy") else set(objects(args))
    if op=="mirror" and "method" in args:
        from modeling.detail.part_mirror import consumed as mirrored
        return set(mirrored(args))
    from modeling.surface.surface_options import consumed as surface_inputs
    selected=surface_inputs(op,args)
    if selected is not None:
        return set(selected)
    hidden=set()
    if op=="spot_weld":
        hidden.add(args.get("other"))
    if op=="imported":
        hidden.update(args.get("consumed_inputs",[]))
    if args.get("target") and not (op in ("block","sphere","cone","cylinder","extrude","revolve","sweep","tube","swept","through_curves","variational_sweep") and args.get("boolean","New")=="New"):
        hidden.add(args["target"])
    if op in ("extrude","revolve") and args.get("boolean","New")!="New":
        hidden.update(args.get("targets",[]))
    if op in ("trim","split","trim_extend","emboss_body") and not args.get("retain_tool",op=="emboss_body"):
        hidden.add(args.get("tool"))
    if not args.get("keep_inputs"):
        if op in ("reverse_curve","simplify_curve","trim_curve","extend_curve","divide_curve","smooth_chain","smooth_spline","rebuild_spline"):
            hidden.add(args.get("source"))
        if op=="combined_projection":
            hidden.update((args.get("source"),args.get("second")))
        if op in ("optimize_curve","shape_template"):
            hidden.add(args.get("source"))
        if op=="surface_fillet_curve" and args.get("trim_curve"):
            hidden.update((args.get("source"),args.get("second")))
        if op in ("ruled","bridge","composite","through_curves","swept","curve_mesh","section_surface"):
            if op!="bridge" or not args.get("second_key"):
                hidden.add(args.get("second"))
            hidden.update(args.get("guides",[]))
        if op!="point_set":
            hidden.update(args.get(k) for k in ("section","guide","path","profile"))
        hidden.update(args.get("sections",[]))
        if op in ("sweep", "swept", "through_curves"):
            # Curve Mesh retains selected edge owners, including joined rows.
            hidden.update(args.get("station_sources", ()))
        if op=="composite":
            keyed=zip(args.get("sections",[]),args.get("section_keys",[]))
            hidden.difference_update(owner for owner,token in keyed if token)
        elif op=="curve_mesh":
            receiver=args.get("target") if args.get("boolean","New")!="New" else None
            for owners,keys in (("sections","section_keys"),("guides","guide_keys")):
                keyed=zip(args.get(owners,[]),args.get(keys,[]))
                hidden.difference_update(owner for owner,token in keyed if token and owner!=receiver)
        elif op=="divide_curve" and args.get("source_key"):
            hidden.discard(args.get("source"))
        elif op=="helix" and args.get("guide_key"):
            hidden.discard(args.get("guide"))
        if op in ("quilt","sew","unite","intersect","subtract"):
            hidden.update(args.get("tools",[]))
    if op in ("pattern","body_pattern","geometry_pattern","pattern_face","sweep","tube","swept","through_curves","variational_sweep"):
        hidden.discard(args.get("path"))
    if args.get("guide_edges") and (args.get("guide")!=args.get("target") or args.get("boolean","New")=="New"):
        hidden.discard(args.get("guide"))
    if op in ("geometry_pattern","body_pattern","hole","threaded_hole"):
        hidden.update(args.get("targets",[]))
    if op in ("extract_edge","iso_curve","section_curve","sheet_faces","studio_surface","advanced_face_blend","styled_blend","bridge_surface") or op in ("mid_surface","bisector_surface","variable_offset_surface","styled_sweep","swept_volume") or args.get("copy") or args.get("keep_original") or (op=="mirror" and not args.get("base")):
        hidden.discard(args.get("target"))
    return hidden-{None,""}


def regenerate(built,records,q,build_part,old=None):
    import Part
    from .history_edits import prepare_history,delete_output,restore_anchors
    from faceted.fields import DEFAULTS as faceted_ops,CONSTRUCTION,MESH_OPS
    from forming.fields import DEFAULTS as forming_ops
    from curve_tools.fields import DEFAULTS as curve_ops
    from sheetmetal.kernel import OPS as sheet_ops, build_sheet
    from modeling.detail.patterns import OPERATIONS
    from modeling.detail.edge_details import OPERATIONS as edge_ops
    from direct.face_rules import OPERATIONS as face_edit_ops
    from direct import wall_links
    from modeling.sweep.sweep_options import OPERATIONS as sweep_ops
    from modeling.surface.surface_options import OPERATIONS as surface_ops
    prepare_history(records,q)
    entries=index(records)
    for rec in records:
        fid,op,args=rec["id"],rec["op"],dict(rec["args"])
        if op in faceted_ops:
            args={**faceted_ops[op],**args}
        if op in forming_ops:
            args={**forming_ops[op],**args}
        if op in curve_ops:
            args={**curve_ops[op],**args}
        built.parents[fid]=list(dict.fromkeys(k for k in referenced(args) if k!="ABS"))
        if op=="stock_plan" and rec.get("construction") is not True:
            raise ValueError("Keep stock review geometry as construction")
        if rec.get("suppressed"):
            continue
        try:
            if op=="point_cloud" and not rec.get("construction"):
                raise ValueError("Keep point clouds as reference geometry")
            if op=="facet_mesh" or op in MESH_OPS:
                if not rec.get("construction"):
                    raise ValueError("Keep facet meshes as references. Use Convert Mesh to create a solid")
                built.facets.add(fid)
            for ref in built.parents[fid]:
                if ref in built.facets and op not in ("convert_mesh","mesh_repair"):
                    raise ValueError("Use Convert Mesh before referencing triangulated data")
                if ref not in built.shapes and ref not in built.frames:
                    name=entries.get(ref,{}).get("name",ref)
                    raise ValueError(f"Missing, suppressed or later reference · {name}. Reselect the input.")
            if op=="spot_weld":
                for ref in (args["target"],args["other"]):
                    src=built.outputs.get(ref)
                    if not src or ref in built.consumed or src.get("construction") or (
                        src["op"]=="linked" and "context" in src["args"]
                    ):
                        raise ValueError("Pick two active local solid outputs for a spot weld")
            if op=="delete_body":
                delete_output(built,fid,args)
                continue
            if op=="linked_datum":
                from assembly.links import linked_frame
                linked_frame(built,rec,build_part(args["definition"]))
                continue
            if op=="print_csys":
                from additive.frames import derive as print_frame
                print_frame(built,rec,args,q)
                continue
            if op in DATUM_METHODS:
                derive(built,rec,args,q)
                continue
            if op == "extrude" and args.get("output") == "Inferred":
                from modeling.limits import inferred_body

                # Resolve inside the trial so a nested sketch is available.
                # Parent edits must never silently change a saved body's kind.
                rec["args"]["output"] = args["output"] = inferred_body(args, built.shapes, q)
            if op=="hole":
                resolve_hole(args,built.frames)
            if op in ("hole","threaded_hole"):
                from machining.holes import bind_source
                bind_source(args,built)
                if args.get("source_points"):
                    rec["args"]["source_points"]=args["source_points"]
                else:
                    rec["args"].pop("source_points",None)
            if (op=="extract_geometry" and args.get("extract")=="Region boundary faces"
                    and "boundary_sides" not in args):
                from detailing.face_regions import select_region
                _,sides=select_region(built.shapes[args["target"]],args,q,built.shapes)
                rec["args"]["boundary_sides"]=args["boundary_sides"]=sides
            if op in sweep_ops and args.get("guide_edges"):
                from modeling.sweep.sweep_options import bind
                bind(args,built.shapes,q,rec["args"])
            if op in wall_links.TRACKED:
                wall_links.reconnect(op,fid,args,rec["args"],built,old)
            if op in face_edit_ops:
                from direct.face_rules import bind
                bind(op,args,built.shapes,built.frames,q,rec["args"])
            if op in edge_ops:
                from modeling.detail.edge_details import bind
                bind(op,args,built.shapes,q,rec["args"])
            refs=tuple((key,built.frames[key]) for key in (args.get(f) for f in FRAME_KEYS)
                       if isinstance(key,str) and key in built.frames)
            for key in args.get("point_refs",()):
                if key not in built.frames:
                    raise ValueError("Missing point reference. Reselect the hole positions")
            refs+=tuple((key,built.frames[key]) for key in args.get("point_refs",()))
            payload=json.dumps(args,sort_keys=True)
            used=set(re.findall(r"\b[^\W\d]\w*\b",payload)) & q.values.keys() if op!="imported" else set()
            sig=(op,payload,tuple((k,q.values[k]) for k in sorted(used)),refs,
                 tuple(built.versions.get(k) for k in built.parents[fid]))
            if op=="linked":
                src=build_part(args["definition"])
                donor=args["feature"]
                if donor in src.facets:
                    raise ValueError("Convert the mesh before linking it to another part")
                if donor not in src.shapes:
                    raise ValueError("The original body is missing")
                sig+=(src.versions[donor],)
            if op in sheet_ops:
                sig+=(built.sheet_rules,)
            if op=="mirror" and "method" in args:
                from modeling.detail.part_mirror import prepare as check_mirror
                check_mirror(op,args,entries,built)
                sig+=(tuple(args.get("_seed_order",())),)
            reuse=bool(old and old.signatures.get(fid)==sig)
            if reuse:
                shape=old.shapes[fid]
                if op in sheet_ops:
                    built.sheets[fid]=old.sheets[fid]
                if fid in old.stock_plans:
                    built.stock_plans[fid]=old.stock_plans[fid]
                if fid in old.boards:
                    built.boards[fid]=old.boards[fid]
                if fid in old.laminates:
                    built.laminates[fid]=old.laminates[fid]
                if fid in old.tooling:
                    built.tooling[fid]=old.tooling[fid]
                if fid in old.structures:
                    built.structures[fid]=old.structures[fid]
                if fid in old.facet_reports:
                    built.facet_reports[fid]=old.facet_reports[fid]
                if fid in old.decorations:
                    built.decorations[fid]=old.decorations[fid]
                if fid in old.sketches:
                    built.sketches[fid]=old.sketches[fid]
            elif op in sheet_ops:
                shape=build_sheet(built,fid,op,args,q)
            elif op=="point_set":
                from modeling.curve.point_sets import build as point_set
                shape=point_set({"count":5,**args},q,built.frames,built.shapes,entries)
            elif op=="stock_plan":
                from cam_review.kernel import build as stock_build
                shape,built.stock_plans[fid]=stock_build(op,args,q,built.frames,built.shapes)
            elif op=="laminate":
                from composites.kernel import build as build_laminate
                shape,built.laminates[fid]=build_laminate(op,args,q,built.frames,built.shapes)
            elif op=="pcb_layout":
                from pcb.kernel import build as board_build
                shape,built.boards[fid],lines=board_build(op,args,q,built.frames,built.shapes)
                if lines is not None:
                    built.decorations[fid]=lines
            elif op in ("mold_split","strip_layout"):
                from tooling.kernel import build as tooling_build
                shape,built.tooling[fid]=tooling_build(op,args,q,built.frames,built.shapes)
            elif op in ("frame_member","frame_trim","fillet_weld","spot_weld"):
                from structures.kernel import build as structure_build
                shape,built.structures[fid]=structure_build(op,args,q,built.frames,built.shapes)
            elif op in faceted_ops:
                from faceted.kernel import build as faceted_build
                shape,built.facet_reports[fid]=faceted_build(op,args,q,built.frames,built.shapes)
            elif op=="facet_mesh":
                from neutral_io.facets import restore
                shape=restore(args)
            elif op=="convert_mesh":
                if args["target"] not in built.facets:
                    raise ValueError("Select a facet mesh to convert")
                from neutral_io.facets import convert
                shape=convert(built.shapes[args["target"]])
            elif op=="imported":
                shape=unpacked_shape(args["brep"])
            elif op=="linked":
                from assembly.links import linked_shape
                shape=linked_shape(src.shapes[donor],args)
            else:
                from direct.fields import DEFAULTS as direct_ops
                from detailing.fields import DEFAULTS as detail_ops
                from machining.fields import DEFAULTS as machining_ops
                if op in curve_ops:
                    from curve_tools.kernel import build
                elif op in forming_ops:
                    from forming.kernel import build
                elif op=="hole" or op in machining_ops:
                    from machining.kernel import build
                elif op in detail_ops:
                    from detailing.kernel import build
                elif op in direct_ops:
                    from direct.kernel import build
                else:
                    from modeling.kernel import build
                frames=built.frames
                linked_sketch=op=="sketch" and any(e.get("link") or e.get("type")=="pattern" for e in args.get("elements",[]))
                if linked_sketch:
                    from sketching.references import resolve
                    args=resolve(args,built.shapes,sketch_plane(args,built.frames,q),q)
                if op=="sketch" and ("relations" in args or "dimensions" in args or linked_sketch):
                    from sketching.solve import solve
                    elements,status=solve(args,q)
                    built.sketches[fid]={**status,"elements":elements}
                    args["elements"]=elements
                shapes=built.shapes
                if op=="sketch":
                    frames={**frames,args.get("plane","ABS.XY"):sketch_plane(args,frames,q)}
                if op in ("extrude","revolve"):
                    from modeling.limits import build,extrude_inputs,revolve_inputs
                if op=="extrude":
                    frames,shapes=extrude_inputs(args,section_plane(args,entries,frames,q),frames,shapes,q)
                elif op=="revolve":
                    frames,shapes=revolve_inputs(args,frames,shapes,q,support=section_plane(args,entries,frames,q))
                if op in ("tube_route","harness_route"):
                    from routing.kernel import build
                if op=="mirror" and "method" in args:
                    from modeling.detail.part_mirror import build
                elif op in OPERATIONS:
                    from modeling.detail.patterns import build,prepare
                    prepare(op,args,entries)
                if op in edge_ops:
                    from modeling.detail.edge_details import build
                if op in surface_ops:
                    from modeling.surface.surface_options import build
                if op in sweep_ops:
                    from modeling.sweep.sweep_options import build,prepare
                    prepare(op,args,entries)
                shape=build(op,args,q,frames,shapes)
                if op in ("thread","threaded_hole") and args.get("representation")=="Symbolic":
                    from machining.kernel import symbolic_curve
                    pattern=symbolic_curve(op,args,q,frames,shapes)
                    if pattern is not None:
                        built.decorations[fid]=pattern
            # unpacked_shape already validates the complete BREP after decoding it.
            if not reuse and (shape is None or shape.isNull() or
                              (op!="imported" and not shape.isValid())):
                raise ValueError("The operation returned invalid geometry")
            built.signatures[fid]=sig
            built.shapes[fid]=shape
            if op in wall_links.TRACKED:
                wall_links.remember(built,old,op,fid,args,q,shape,reuse)
            built.consumed.update(consumed(op,args))
            built.outputs[fid]=rec
            # A generation identity keeps signature comparison linear even for
            # feature chains that repeatedly consume the same ancestors.
            if reuse:
                built.versions[fid]=old.versions[fid]
                frames,axes=old.supports[fid]
                built.frames.update(frames)
                built.anchors.update(axes)
            else:
                built.versions[fid]=object()
                if op!="facet_mesh" and op not in CONSTRUCTION:
                    anchors(built,fid,op,args,q,shape)
                    point_anchors(built,fid,op,args,q,shape)
                if op=="imported":
                    restore_anchors(built,fid,args)
                frames={k:v for k,v in built.frames.items() if k.startswith(fid+".")}
                axes={k:v for k,v in built.anchors.items() if k.startswith(fid+".")}
            built.supports[fid]=(frames,axes)
            if rec.get("module_planes"):
                from modules.supports import add_planes
                add_planes(built,rec,shape)
        except (Part.OCCError,RuntimeError,ValueError,KeyError,TypeError,IndexError,ArithmeticError,AttributeError) as exc:
            raise ValueError(f"{rec['name']} · {exc}") from exc
    for fid in built.consumed:
        built.outputs.pop(fid,None)
