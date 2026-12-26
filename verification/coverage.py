"""Cross-reference the original planning rows with concrete test groups.

A check for a nearby workflow is useful evidence. It never certifies every option.
"""
from collections import Counter
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/"docs"


def register():
    pattern=r"^\| ([A-Z]\d{3}) \| (\w+) \| [^|]+ \| ([^|]+) \|"
    rows=re.findall(pattern,(DOCS/"FEATURES.md").read_text(encoding="utf8"),re.MULTILINE)
    assert len(rows)==len({k for k,_,_ in rows})==556,"Review feature scope change"
    return rows


def coverage():
    mapping={}
    def group(codes,tests,note,limited=False):
        for spec in codes.split():
            family=spec[0]
            lower,sep,upper=spec[1:].partition("-")
            if sep and int(upper)<int(lower):
                raise ValueError(f"Reversed evidence range {spec}")
            for n in range(int(lower),int(upper or lower)+1):
                name=f"{family}{n:03}"
                if name in mapping:
                    raise ValueError(f"Duplicate evidence mapping {name}")
                mapping[name]=(tests.split(),note,limited)
    from .matrix import populate
    populate(group)
    invalid=set(mapping)-{k for k,_,_ in register()}
    if invalid:
        raise ValueError("Unknown requirements "+str(invalid))
    return mapping


def table(report):
    evidence=coverage()
    totals=Counter()
    stages=Counter()
    details=[]
    previous=""
    for code,stage,title in register():
        if code[0]!=previous:
            previous=code[0]
            details+=["",f"## {AREAS[previous]}","",
                      "| ID | Stage | Command | Evidence | Scope and checks |","| --- | --- | --- | --- | --- |"]
        if stage=="M0":
            status="G4"
            note="[Datum prerequisite and T00](M0.md)"
            if code in ("M002","M135") and any(name.startswith("tests.integration.test_grip_values.") for name in report["passed"]):
                note+=" · [On-screen numeric handles and named dimensions](../tests/integration/test_grip_values.py)"
            if code in ("V001","V002","V003") and any(name.startswith("tests.integration.test_navigation.") for name in report["passed"]):
                note+=" · [Pointer and orientation checks](../tests/integration/test_navigation.py)"
            if code=="T001" and any(name.startswith("tests.history_edits.test_dimensions.") for name in report["passed"]):
                note+=" · [Atomic editing of multiple features and datums](../tests/history_edits/test_dimensions.py)"
            if code=="T001" and any(name.startswith("tests.integration.test_expressions.") for name in report["passed"]):
                note+=" · [Multi-row formula editing and named dimensions](../tests/integration/test_expressions.py)"
        elif code in evidence:
            suites,note,limited=evidence[code]
            links=[]
            complete=True
            for module in suites:
                key="tests."+module
                path=ROOT/("tests/"+module.replace(".","/"))
                if not path.is_dir():
                    path=path.with_suffix(".py")
                if not path.exists():
                    raise ValueError("Missing test source "+str(path))
                passed=any(t.startswith(key+".") for t in report["passed"])
                complete &= passed
                if passed:
                    label=module.split(".")[-1].removeprefix("test_").replace("_"," ")
                    links.append(f"[{label}](../{path.relative_to(ROOT).as_posix()})")
            status=("Limited" if limited else "Exercised") if complete else "Pending"
            if links:
                note+=" · "+", ".join(links)
        elif stage=="Review":
            status,note="Review","Feasibility or entry-point equivalence to check"
        elif stage=="M5":
            status,note="Deferred","Drafting excluded"
        else:
            status,note="Pending","No mapped passing workflow yet"
        stages[stage,status]+=1
        totals[status]+=1
        details.append(f"| {code} | {stage} | {title.strip()} | {status} | {note} |")
    columns=["G4","Exercised","Limited","Pending","Review","Deferred"]
    lines=[
        "# Command verification index","",
        "See [individual command measurements](ACTIONS.md) for worked examples and recovery evidence. This table also includes checks that exercise several commands in the same operation.","",
        f"The [last recorded discovery](evidence/regression.json) ran **{report['tests_run']} tests** in {report['elapsed_seconds']:.3f} seconds on {report['started_utc'][:10]}. "
        "Reproduce with `./run.cmd verify` in PowerShell on a stable tree. The report includes test names, source fingerprint, package versions and the test platform.",
        "",
        "Each row comes from the [planning register](FEATURES.md). **G4** identifies the verified datum prerequisite. "
        "**Exercised** links to passing tests for the command or its surrounding workflow. **Limited** flags a narrower geometry class, approximation or remaining test. "
        "**Pending** covers both missing evidence and open implementation. **Review** flags specialist or ambiguous scope. "
        "**Deferred** covers drafting. Test counts and links alone cannot establish full command equivalence or close T16. "
        "See [six assembly returns](evidence/nx2406-output.json), [seven shape and curve returns](evidence/nx2406-shapes.json), [three mixed assemblies](evidence/nx2406-local.json), [three hole-series parts](evidence/nx2406-series.json), [three driven stages](evidence/nx2406-stage.json), [six moved groups](evidence/nx2406-moves.json), [six edited assemblies](evidence/nx2406-seat.json), [three extracted sheet sets](evidence/nx2406-extract.json) and [NX-authored inputs](evidence/nx2406-schemas.json) for the tested STEP cases.",
        "",
        "| Stage | "+" | ".join(columns)+" | Total |",
        "| --- | "+" ---: |"*7
    ]
    for stage in ("M0","M1","M2","M3","M4","Extended","Review","M5"):
        counts=[stages[stage,k] for k in columns]
        lines.append("| "+stage+" | "+" | ".join(map(str,counts+[sum(counts)]))+" |")
    lines.append("| Total | "+" | ".join(str(totals[k]) for k in columns)+" | 556 |")
    return "\n".join(lines+details)+"\n"


AREAS={"M":"Modeling","A":"Assembly","C":"Curve","S":"Surface","K":"Sketch","H":"Workspace","V":"Display",
       "N":"Analysis","F":"Files and transfer","T":"Tools and templates","B":"Sheet metal","P":"3D annotations",
       "X":"Specialist applications","D":"Drafting"}


def write(report):
    md=table(report)
    path=DOCS/"evidence/regression.json"
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    (DOCS/"COVERAGE.md").write_text(md,encoding="utf8")
