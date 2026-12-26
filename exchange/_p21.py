"""Read Part 21 product metadata alongside the FreeCAD XDE transfer.

The headless host API returns product labels, but discards occurrence names
and can suffix duplicate labels. Exchange unique tokens with the host and
restore the original names by STEP entity identity. OCCT owns all geometry.
"""

from collections import defaultdict
from math import isclose
import re

from ._part_items import description, owners

BODY = "GPT_NX body"
PROFILE = "GPT_NX AP214 body products 1"
PROFILES = {schema: PROFILE.replace("AP214", schema) for schema in ("AP214", "AP242", "AP203")}
_STRING = re.compile(r"'(?:[^']|'')*'")
_TOKEN = re.compile(r"'(?:[^']|'')*'|/\*.*?\*/|;", re.S)
_ROW = re.compile(r"\s*#(\d+)\s*=\s*([A-Z_0-9]*)\s*(\(.*\))\s*;", re.S | re.I)
_UNITS = {"$": "m", ".MILLI.": "mm", ".CENTI.": "cm", ".MICRO.": "um"}
TO_MM = {"m": 1000.0, "mm": 1.0, "cm": 10.0, "um": 0.001, "in": 25.4, "ft": 304.8}
_SCHEMAS = {
    "AUTOMOTIVE_DESIGN": "AP214",
    "CONFIG_CONTROL_DESIGN": "AP203",
    "AP203_CONFIGURATION_CONTROLLED_3D_DESIGN_OF_MECHANICAL_PARTS_AND_ASSEMBLIES_MIM_LF": "AP203",
    "AP242_MANAGED_MODEL_BASED_3D_ENGINEERING": "AP242",
}


def quote(name):
    """Use STEP's extended alphabet for Unicode and literal backslashes."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Supply nonempty product, occurrence and body names")
    if "\\" in name or not name.isascii() or not name.isprintable():
        return "'\\X2\\" + name.encode("utf-16-be").hex().upper() + "\\X0\\'"
    return "'" + name.replace("'", "''") + "'"


def unquote(value):
    def extended(m):
        encoding = "utf-16-be" if m[1] == "2" else "utf-32-be"
        return bytes.fromhex(m[2]).decode(encoding)

    value = value[1:-1].replace("''", "'")
    return re.sub(r"\\X([24])\\([0-9a-fA-F]+)\\X0\\", extended, value)


def statements(text):
    """Split outside quoted strings and remove comments without joining adjacent tokens."""
    start = 0
    pieces = []
    for match in _TOKEN.finditer(text):
        if match[0].startswith("/*"):
            pieces.append(text[start : match.start()])
            start = match.end()
        elif match[0] == ";":
            pieces.append(text[start : match.end()])
            yield " ".join(pieces).strip()
            pieces = []
            start = match.end()
    if text[start:].strip():
        raise ValueError("Unexpected data after STEP terminator")


def unit_name(record):
    text = "".join(record.upper().split())
    si = re.search(r"SI_UNIT\(([^,]+),\.METRE\.\)", text)
    if si:
        return _UNITS.get(si[1])
    if "CONVERSION_BASED_UNIT(" in text:
        name = _STRING.search(text)
        if name:
            return {"INCH": "in", "INCHES": "in", "IN": "in", "FOOT": "ft", "FT": "ft"}.get(
                unquote(name[0])
            )


class Table:
    def __init__(self, path):
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError:
            text = raw.decode("latin1")
        self.rows = {}
        self.kinds = defaultdict(list)
        self.refs = {}
        header = []
        section = "header"
        schema = None
        for row in statements(text):
            if section == "header":
                if row.upper().startswith("FILE_SCHEMA"):
                    schema = next((v for k, v in _SCHEMAS.items() if k in row.upper()), None)
                if re.fullmatch(r"DATA\s*;", row, re.I):
                    section = "data"
                else:
                    header.append(row)
                continue
            if row.upper() == "ENDSEC;" and section == "data":
                section = "end"
                continue
            if row.upper() == "END-ISO-10303-21;" and section == "end":
                section = "complete"
                continue
            if section != "data":
                raise ValueError("Only single-file STEP data sections are supported")
            m = _ROW.fullmatch(row)
            if not m or m[1] in self.rows:
                raise ValueError("Malformed or duplicate STEP entity")
            key, kind = m[1], m[2].upper()
            self.rows[key] = row
            self.kinds[kind].append(key)
            if kind.startswith(("PRODUCT", "SHAPE_", "NEXT_", "STYLED_ITEM")) or kind.endswith(
                "_SHAPE_REPRESENTATION"
            ):
                self.refs[key] = re.findall(r"#(\d+)", _STRING.sub("", row))[1:]
        if not header or header[0].upper() != "ISO-10303-21;" or section != "complete":
            raise ValueError("Incomplete STEP file")
        if not schema or not self.kinds["PRODUCT"]:
            raise ValueError("Expected a STEP AP203, AP214 or AP242 product")
        if self.kinds["DOCUMENT_FILE"] or self.kinds["EXTERNALLY_DEFINED_ITEM"]:
            raise ValueError("Resolve external references into a single STEP file first")
        self.schema = schema
        self.header = "\n".join(header) + "\n"
        self.own_profile = any(
            row.startswith("FILE_DESCRIPTION((" + quote(PROFILES[schema])) for row in header
        )
        self.units = self._units()
        self.products = {}
        self.body_names = {}
        self.item_data = {}
        self.local_sets = {}
        self.item_order = {}
        self.warnings = []
        self.uses = defaultdict(list)
        for key in self.kinds["PRODUCT"]:
            names = self.strings(key)
            marked = (
                self.own_profile
                and bool(re.fullmatch(r"Body[0-9]+A", names[0]))
                and len(names) > 2
                and names[2] == BODY
            )
            name = names[1] if len(names) > 1 else ""
            if not name.strip():
                name = (names and names[0].strip()) or "Product " + key
                self.warnings.append("Synthesized a missing STEP product name")
            self.products[key] = (name, marked)
            if self.own_profile and not marked and len(names) > 2:
                order = owners(names[2])
                if order is not None:
                    self.item_order[key] = order
            if marked:
                self.warnings.append(
                    "Multi-body or mixed products use auxiliary STEP body products. "
                    "Other readers may display these as child occurrences."
                )
        for key in self.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]:
            parent, child = self.refs[key][:2]
            names = self.strings(key)
            name = names[1] if len(names) > 1 else ""
            if not name.strip():
                name = (names and names[0].strip()) or "Occurrence " + key
                self.warnings.append("Synthesized a missing STEP occurrence name")
            self.uses[self.product(parent), self.product(child)].append(name)
        styled_items = {self.refs[k][-1] for k in self.kinds["STYLED_ITEM"] if self.refs[k]}
        for product, items in self.representations():
            names = set()
            item_data = []
            for item in items[:-1]:
                if item not in self.kinds["AXIS2_PLACEMENT_3D"]:
                    strings = self.strings(item)
                    if strings:
                        names.add(strings[0])
                    item_data.append((strings[0] if strings else "", item in styled_items))
            if len(item_data) > 1:
                self.item_data[product] = item_data
            if len(names) == 1:
                name = names.pop()
                if name.strip():
                    self.body_names[product] = name

    def product(self, definition):
        formation = self.refs[definition][0]
        return self.refs[formation][0]

    def strings(self, key):
        return [unquote(s) for s in _STRING.findall(self.rows[key])]

    def _units(self):
        choices = set()
        for key in self.kinds[""]:
            match = re.search(
                r"GLOBAL_UNIT_ASSIGNED_CONTEXT\s*\(\s*\(([^)]+)", self.rows[key], re.I
            )
            if match:
                lengths = [
                    self.rows[k]
                    for k in re.findall(r"#(\d+)", match[1])
                    if "LENGTH_UNIT" in self.rows[k].upper()
                ]
                if len(lengths) != 1:
                    raise ValueError("Missing or conflicting STEP length units")
                name = unit_name(lengths[0])
                if name in ("in", "ft"):
                    target = re.search(
                        r"CONVERSION_BASED_UNIT\s*\(\s*'[^']+'\s*,\s*#(\d+)", lengths[0], re.I
                    )
                    measure = self.rows[target[1]] if target else ""
                    match = re.search(
                        r"LENGTH_MEASURE_WITH_UNIT\s*\(\s*(?:LENGTH_MEASURE\s*\()?\s*([0-9.E+-]+)\s*\)?\s*,\s*#(\d+)",
                        measure,
                        re.I,
                    )
                    if not match or not isclose(
                        float(match[1]) * TO_MM.get(unit_name(self.rows[match[2]]), 0), TO_MM[name]
                    ):
                        raise ValueError("Conflicting STEP length conversion factor")
                choices.add(name)
        if len(choices) != 1 or None in choices:
            raise ValueError("Missing, conflicting or unsupported STEP length units")
        return choices.pop()

    def save(self, path):
        data = "\n".join(self.rows.values())
        path.write_text(
            self.header + "DATA;\n" + data + "\nENDSEC;\nEND-ISO-10303-21;\n", encoding="utf-8"
        )

    def tag_products(self):
        for key in self.products:
            self.rows[key] = _STRING.sub("'Item" + key + "A'", self.rows[key], count=2)

    def representations(self):
        # Some AP203 writers and the NX AP214 writer attach separate solid and
        # sheet representations to a part with plain, untransformed relationships.
        # A relationship carrying a transformation belongs to an occurrence.
        roots = {self.refs[k][1] for k in self.kinds["SHAPE_DEFINITION_REPRESENTATION"]}
        extras = defaultdict(list)
        for key in self.kinds["SHAPE_REPRESENTATION_RELATIONSHIP"]:
            refs = self.refs[key]
            if len(refs) != 2:
                continue
            a, b = refs
            if b in roots:
                a, b = b, a
            if a in roots and b not in roots and b in self.refs:
                extras[a].append(b)
        geometry = set()
        for kind in (
            "MANIFOLD_SOLID_BREP",
            "BREP_WITH_VOIDS",
            "SHELL_BASED_SURFACE_MODEL",
            "GEOMETRIC_CURVE_SET",
            "GEOMETRIC_SET",
            "FACETED_BREP",
        ):
            geometry.update(self.kinds[kind])
        assemblies={owner for owner,child in self.uses}
        records=defaultdict(list)
        for key in self.kinds["SHAPE_DEFINITION_REPRESENTATION"]:
            definition, rep = self.refs[key][:2]
            product = self.product(self.refs[definition][0])
            items = self.refs[rep]
            local = []
            for child in extras[rep]:
                members = [k for k in self.refs[child][:-1] if k in geometry]
                if members:
                    local.append(members)
            records[product].append((items,local))
        for product,representations in records.items():
            # Some assembly exporters put local items on the product's
            # primary representation, or use another binding to the same
            # product definition. XDE returns those as non-linked shapes.
            groups=[]
            combined=[]
            for items,local in representations:
                direct=[k for k in items[:-1] if k in geometry]
                if direct and (product in assemblies or len(representations)>1 or local):
                    groups.append(direct)
                groups.extend(local)
                combined.extend(items[:-1])
                combined.extend(item for group in local for item in group)
            if groups:
                self.local_sets[product]=groups
            yield product,[*combined,representations[0][0][-1]]

    def styled_bodies(self):
        styled = {self.refs[k][-1] for k in self.kinds["STYLED_ITEM"]}
        return {product for product, items in self.representations() if styled.intersection(items)}

    def finish_export(self, labels, occurrences):
        """Restore display names and add whole-body surface colors where supported.

        FreeCAD's non-GUI tuple color export only accepts top-level objects.
        Styling the B-rep items directly avoids a second copy of every body.
        """
        self.header = re.sub(
            r"FILE_DESCRIPTION\(.*?\);",
            f"FILE_DESCRIPTION(('{PROFILES[self.schema]}','Ascend NX'),'2;1');",
            self.header,
            count=1,
            flags=re.S,
        )
        # Configuration-control records are mandatory in the AP203 profile.
        # Do not transfer the OS login or an inferred organization.
        for key in self.kinds["PERSON"]:
            self.rows[key]=f"#{key} = PERSON('','Anonymous','',$,$,$);"
        for key in self.kinds["ORGANIZATION"]:
            self.rows[key]=f"#{key} = ORGANIZATION('','Unspecified','');"
        bodies = {}
        identifiers = {"AUX", "CON", "PRN", "NUL"}
        identifiers.update(f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10))
        identifiers.update(token.upper() for token, (_, marked, _) in labels.items() if marked)
        for key in self.kinds["PRODUCT"]:
            token = self.products[key][0]
            name, marked, body = labels[token]
            # Some translators use PRODUCT.id for part filenames. Keep
            # display labels verbatim and give each part a portable basename.
            stem = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_-")[:64] or "Part"
            ident = token if marked else stem
            suffix = 1
            while not marked and ident.upper() in identifiers:
                suffix += 1
                ident = f"{stem}_{suffix}"
            identifiers.add(ident.upper())
            detail = BODY if marked else description(body)
            fields = iter((quote(ident), quote(name), quote(detail) if detail else "''"))
            self.rows[key] = _STRING.sub(lambda _: next(fields), self.rows[key], count=3)
            if body is not None:
                bodies[key] = body
        for key in self.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]:
            # Identical coincident links can get blank or duplicate XDE
            # labels. Use sibling order per parent/child pair, validated
            # against the full staged tree and poses before committing.
            pair = tuple(self.products[self.product(k)][0] for k in self.refs[key][:2])
            name = occurrences[pair].popleft()
            fields = iter((quote(self.strings(key)[0]), quote(name)))
            self.rows[key] = _STRING.sub(lambda _: next(fields), self.rows[key], count=2)

        presentations={}
        number = max(map(int, self.rows))

        def add(record):
            nonlocal number
            number += 1
            self.rows[str(number)] = f"#{number} = {record};"
            return "#" + str(number)

        preserved = []
        for product, items in self.representations():
            if product not in bodies:
                continue
            body = bodies[product]
            geometry = [i for i in items[:-1] if i not in self.kinds["AXIS2_PLACEMENT_3D"]]
            if "owners" in body:
                if len(geometry) != len(body["owners"]):
                    raise ValueError("Unexpected shape item count in a multi-body STEP product")
                sources = [body["items"][i] for i in body["owners"]]
            else:
                sources = [body] * len(geometry)
            styled = []
            for item, source in zip(geometry, sources):
                if source.get("step_solid") and source["shape"].ShapeType == "Solid":
                    preserved.append((item,source,items[-1]))
                self.rows[item] = _STRING.sub(
                    lambda _: quote(source["name"]), self.rows[item], count=1
                )
                if (
                    self.schema == "AP203"
                    or source.get("color") is None
                    or item in self.kinds["GEOMETRIC_CURVE_SET"]
                ):
                    continue
                channels = ",".join(f"{x:.10f}" for x in source["color"])
                color = add(f"COLOUR_RGB('',{channels})")
                style = add(f"FILL_AREA_STYLE_COLOUR('',{color})")
                style = add(f"FILL_AREA_STYLE('',({style}))")
                style = add(f"SURFACE_STYLE_FILL_AREA({style})")
                style = add(f"SURFACE_SIDE_STYLE('',({style}))")
                style = add(f"SURFACE_STYLE_USAGE(.BOTH.,{style})")
                style = add(f"PRESENTATION_STYLE_ASSIGNMENT(({style}))")
                styled.append(add(f"STYLED_ITEM('color',({style}),#{item})"))
            if not styled:
                continue
            presentations[product]=add(
                f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join(styled)}),#{items[-1]})"
            )[1:]

        from ._local_items import attach
        attach(self,bodies,quote,_STRING,presentations,add)
        from ._precision import restore
        return restore(self,preserved,quote)

