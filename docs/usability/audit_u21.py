"""Read-only cross-check of the U21 source, installer pin and review evidence.

Use a full checkout including the review pages, with system Python 3.10+.
This checks consistency. It does not run the product, tests, installer or NX.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / "docs/usability"
EVIDENCE = REVIEW / "evidence"
sys.path.insert(0, str(ROOT))

from verification.snapshot import fingerprint, sources


def require(ok, what):
    if not ok:
        raise ValueError(what)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((EVIDENCE / name).read_text(encoding="utf8"))


def check_source(record, archive=False):
    source = record["source_sha256"]
    require(fingerprint(ROOT) == source, "Source changed since U21")
    require(sum(1 for _ in sources(ROOT)) == record["inputs"], "Source count")
    require(digest(ROOT / "docs/evidence/m0.json") == record["m0_record_sha256"], "M0 record")
    setup = read("U21-install.json")
    batch = ROOT / "bat/Install.bat"
    require(digest(batch) == setup["installer_sha256"], "Windows installer bytes")
    for key in ("code_commit", "bootstrap_commit"):
        require(record[key] == setup[key], key)
    code, checksum = record["code_commit"], record["installer_manifest_sha256"]
    require(checksum == setup["application_manifest_sha256"], "Setup manifest")
    lines = batch.read_text(encoding="ascii").splitlines()
    for key, value in (("ASCEND_REVISION", code), ("ASCEND_SHA256", checksum)):
        require(f'set "{key}={value}"' in lines, key)
    if archive:
        from verification.installer_pin import pin

        require(pin(code) == (code, checksum), "Git archive differs from the installer manifest")
    print("U21 source", source, "inputs", record["inputs"])


def check_evidence(record):
    hashes = record["records_sha256"]
    files = sorted(p for p in EVIDENCE.glob("U21-*") if p.suffix in (".json", ".png"))
    require({p.name for p in files} == set(hashes), "A U21 measurement or image was added or removed")
    for path in files:
        require(digest(path) == hashes[path.name], path.name)
        if path.suffix == ".json":
            data = read(path.name)
            if isinstance(data, dict) and "source_sha256" in data:
                require(data["source_sha256"] == record["source_sha256"], path.name + " build")
    for profile in read("U21-part.json").values():
        require(profile["source_sha256"] == record["source_sha256"], "Part walk source")
        require(profile["checks"] == read("U21-targets.json")["checks"], "Part walk targets")
    if "U21-download.json" in hashes:
        transfer = read("U21-download.json")
        setup = read("U21-install.json")
        require(transfer["application_commit"] == record["code_commit"], "Online application pin")
        require(transfer["bootstrap_commit"] == record["bootstrap_commit"], "Online bootstrap pin")
        require(transfer["installer_sha256"] == setup["installer_sha256"], "Downloaded installer bytes")
        require(transfer["archive_manifest_sha256"] == record["installer_manifest_sha256"]
                and transfer["runtime_sha256"] == setup["runtime_sha256"], "Download verification")
        require(transfer["entry_files"] == 1 and transfer["temporary_source_removed"]
                and transfer["matched_checkout"] and transfer["installed_files"] == setup["installed"]["checked_files"]
                and transfer["installed_directory"] == setup["all_module_import"]["directory"], "Installed tree")
        for step in ("download", "bootstrap", "shortcuts"):
            require(transfer["steps"][step]["exit"] == 0, "Installer " + step)
        launch = transfer["shortcuts"]
        require(launch["desktop"] and launch["install_folder"] and launch["icon"]
                and launch["model_exit"] == launch["guide_exit"] == 0, "Shortcut starts")
        checkout = transfer["working_copy"]
        require(checkout["fresh_git_archive_audited"] and checkout["matched_inputs"] == record["inputs"]
                and checkout["matched_startup_inputs"] == read("U21-picks.json")["summary"]["opened"]
                and checkout["matched_selection_reports"] == record["replay"]["reports_matched"]
                and checkout["repeated_part_profiles"] == sorted(read("U21-part.json")),
                "Repeated checkout checks")
        practice = transfer["practice"]
        parts = read("U21-practice.json")["opened"]
        example_hashes = {r["file"]: r["sha256"] for r in parts}
        require(example_hashes[practice["fixture"]] == practice["practice_sha256"]
                and practice["practice_files_unchanged"] and practice["verified_modules"] > 0
                and checkout["windows_smoke_tests"]["native_practice_files"] == len(parts),
                "Downloaded application and practice part")
        require(len(practice["cases"]) == 2 and
                {(c["language"], c["theme"]) for c in practice["cases"]} == {("en", "light"), ("ja", "dark")},
                "Installed exercise profiles")
        for case in practice["cases"]:
            require(case["faces"] == 2 and case["solid_count"] == 0 and case["area_mm2"] == 100
                    and case["show_undo_redo"] and case["saved_copy_reopened"]
                    and case["recipient_count"] == 7, "Open-chain exercise")
        print("Verified the download receipt, shortcuts and bilingual open-chain exercise")
    print("Verified", len(files), "measurement and image hashes")


def check_workflows(record):
    hashes = record["records_sha256"]
    targets = read("U21-targets.json")
    for number, filename in targets["files"].items():
        require(hashes[filename] == targets["images"][number], "Marked click " + number)
    paths = read("U21-paths.json")
    images = [paths["before"], paths["after"]]
    for path in paths["profiles"]:
        require(path["native_reopen"] and path["undo_redo"] and path["changed_by_captions"] == 0,
                "Open path")
        images.extend(path["frames"].values())
    wall = read("U21-wall.json")
    for key, profile in wall["profiles"].items():
        require(profile["source_sha256"] == record["source_sha256"], "Wall source " + key)
        result = profile["checks"]
        require(result["sheet_area_mm2"] == result["volume_mm3"] == 100 and result["area_mm2"] == 250
                and result["native_reopen"] and result["cancel_restored"] and result["undo_redo"]
                and result["undo_steps"] == 1, "Wall " + key)
        images.extend(profile.get("images", {}).values())
    for image in images:
        require(hashes[image["file"]] == image["sha256"], image["file"])
    exchange = read("U21-exchange.json")
    require(exchange["ascend_import"]["source_sha256"] == record["source_sha256"], "Reimport build")
    for name, side in (("Guide.step", "outgoing"), ("Returned.step", "incoming")):
        check = exchange["ascend_import"][name]
        require(check["source_file_sha256"] == exchange[side]["sha256"] and check["input_unchanged"]
                and check["native_reopen"] and check["reported_repairs"] == 0 and check["no_failed_entities"]
                and check["sheets"] == 2 and check["solids"] == 0, name)
    require(read("U21-practice.json")["step_sha256"] == exchange["outgoing"]["sha256"], "Example STEP")
    print("Checked the illustrated targets, profiles, walls and sheet return")


def check_tests(record):
    suites = record["suites"]
    full = suites["discovery"]
    tests = read("U21-tests.json")
    cases = tests["passed"]
    indexed = set(cases)
    modules = {name.rsplit(".", 2)[0] for name in cases}
    require(full["test_index_sha256"] == digest(EVIDENCE / "U21-tests.json"), "Test index hash")
    require(tests["status"] == "OK" and tests["log_sha256"] == full["log_sha256"], "Test log ID")
    require(len(indexed) == len(cases) == full["tests"] and full["matched_discovery_order"],
            "Discovery list")
    require(len(modules) == tests["source_modules"] == full["source_modules"], "Test files")
    older = set(read("U20-tests.json")["passed"])
    delta = record["changes_from_U20"]
    require(older <= indexed and sorted(indexed - older) == delta["added_names"], "U20 comparison")
    for title, suite in suites.items():
        require(suite["state"] == "passed" and suite["skipped"] == suite["exit"] == 0, title)
        if title == "discovery":
            continue
        subset = suite["modules"]
        require(suite["source_sha256"] == record["source_sha256"], title + " build")
        require(set(subset) <= modules and len(set(subset)) == len(subset), title + " modules")
        require(suite["matched_module_order"] and suite["tests"] ==
                sum(n.rsplit(".", 2)[0] in subset for n in cases), title + " repeated cases")
        require([round(n / suite["scale"]) for n in suite["pixels"]] == suite["available_logical_px"],
                title + " screen")
    require(suites["150%"]["modules"] == suites["200%"]["modules"], "Display module lists differ")
    print(len(cases), "named tests across", len(modules), "modules")


def check_offsets(record):
    comparison = record["signed_offsets"]
    baseline = read(comparison["reference"])
    measured = read(comparison["check"])
    require(measured["reference"] == comparison["reference"], "Offset reference")
    require(baseline["points_mm"] == [[0, 0, 5], [12, 0, 5], [12, 8, 5]]
            and baseline["travel_mm"] == 5 and baseline["part_units"] == "mm", "L section")
    expected = {case["id"]: case for case in baseline["cases"]}
    actual = {case["id"]: case for case in measured["cases"]}
    require(actual.keys() == expected.keys() and len(actual) == len(baseline["cases"])
            == len(measured["cases"]) == comparison["cases"] == 14, "Offset cases")
    fields = ("outcome", "faces", "edges", "vertices", "bounds_mm", "area_mm2", "volume_mm3")

    def same(left, right):
        return all(left.get(k) == right.get(k) for k in fields)

    differences = []
    for name, row in actual.items():
        require(row["match"] == same(row, expected[name]), "Offset result " + name)
        if not row["match"]:
            differences.append(name)
        if name == "solid-request":
            require(row["outcome"] == "rejected" and row["cancel_restored"]
                    and same(expected[name], expected["sheet"]), "Explicit Solid")
        else:
            require(row["native_reopen"] and row["undo_redo"], "Offset edit " + name)
    require(differences == comparison["differences"] == ["solid-request", "one-side"]
            and len(actual) - len(differences) == comparison["matching"] == 12, "Offset exceptions")
    require(expected["one-side"]["outcome"] == "rejected"
            and same(actual["one-side"], expected["zero-one"]), "Single-sided wall")
    images = actual["zero-one"]["images"]
    for lang in ("en", "ja"):
        for side, case in (("forward", "zero-one"), ("reverse", "minus-one-zero")):
            photo = images[lang + "-" + side]
            require(record["records_sha256"][photo["file"]] == photo["sha256"]
                    and photo["reverse"] == (side == "reverse") and same(photo, expected[case]),
                    "Offset direction " + lang + " " + side)
    print("Checked 14 NX offset outcomes including the two recorded differences")


def check_point_input(record):
    refs = record["point_inputs"]
    probe = read(refs["earlier_comparison"])
    earlier = read("U21-trials.json")["trials"]
    require([t["source_sha256"] for t in earlier[-2:]] ==
            [probe["before_source_sha256"], probe["after_source_sha256"]], "Pointer trial identities")
    rows = probe["stationary_cases"]
    summary = probe["stationary_summary"]
    require(len(rows) == summary["cases"] == 5 and probe["display"]["scale"] == 1.75,
            "Fractional display")
    for phase, misses in (("before", 3), ("after", 0)):
        for row in rows:
            hit = row[phase]
            require(hit["fixed_pointer"] and hit["same_view_recipient"] and
                    hit["hover_screen_px"] == hit["press_screen_px"] ==
                    hit["release_screen_px"] == row["screen_px"], "Stationary pointer")
            require(hit["matches_cue"] == (("tangent" in hit["accepted_relations"]) ==
                    hit["cue"].startswith("Tangent")), "Contact type")
        require(sum(not x[phase]["matches_cue"] for x in rows)
                == summary[phase + "_mismatches"] == misses, "Contact count " + phase)
        require(max(x[phase]["accepted_endpoint_error_mm"] for x in rows)
                == summary["max_" + phase + "_endpoint_error_mm"], "Hover displacement")
    require(summary["max_after_endpoint_error_mm"] < 1e-12, "Corrected endpoint")
    saved = read(refs["stationary"])["profiles"]
    require(len(saved) == len(rows) == refs["stationary_count"], "Replayed positions")
    for profile, trial in zip(saved, rows):
        target = trial["after"]
        require(profile["screen_px"] == trial["screen_px"] and profile["same_view"]
                and profile["events"] == ["MouseMove", "MouseButtonPress", "MouseButtonRelease"]
                and profile["presses"] == 16 and profile["scale"] == 1.75, "Measured position")
        require(profile["hover"]["cue"] == target["cue"] and
                profile["hover"]["point_mm"] == target["preview_endpoint_mm"] and
                profile["saved_mm"] == profile["accepted_mm"] == target["accepted_endpoint_mm"]
                and profile["error_mm"] < 1e-12 and profile["relations"] == target["accepted_relations"],
                "Reopened contact")
        require(profile["native_reopen"] and profile["undo_redo"] and profile["undo_steps"] == 1,
                "Sketch history")
        for phase in ("hover", "accepted"):
            image = profile["images"][phase]
            require(record["records_sha256"][image["file"]] == image["sha256"], image["file"])
    installed = read(refs["installed"])
    require(installed["checked_files"] == read("U21-install.json")["installed"]["checked_files"],
            "Installed files")
    profiles = installed["profiles"]
    require(len(refs["tested"]) == len(profiles) == 4 and
            {(p["scale"], p["language"], p["theme"], p["task"]) for p in profiles} == {
                (1.25, "en", "light", "model"), (1.25, "en", "dark", "wall"),
                (1.75, "ja", "dark", "model"), (1.75, "ja", "light", "wall")}, "Installed screens")
    for brief, p in zip(refs["tested"], profiles):
        require(brief == {k: p[k] for k in ("scale", "language", "theme", "task", "presses", "logical_px")}
                and p["installed_modules_loaded"] > 0 and p["platform"] == "offscreen", "Installed profile")
        if p["task"] == "model":
            require(p["presses"] == 39 and p["both_tangents"] and p["snaps"] == ["center", "curve", "mid"]
                    and p["sketch_edges"] == 7 and p["restored_camera"] and p["native_reopen"]
                    and p["undo_steps"] == 5 and p["sheet_areas_mm2"][1] == 100, "Model picks")
        else:
            w = p["checks"]
            require(p["presses"] == 16 and w["undo_redo"] and w["cancel_restored"] and w["native_reopen"]
                    and w["volume_mm3"] == 100 and w["area_mm2"] == 250 and w["undo_steps"] == 1,
                    "Wall picks")
    print("Checked five saved contacts against two earlier trials and four installed input profiles")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-archive", action="store_true",
                        help="also verify the pinned commit in local Git history")
    args = parser.parse_args()
    record = read("U21.json")
    check_source(record, archive=args.git_archive)
    check_evidence(record)
    check_workflows(record)
    check_offsets(record)
    check_point_input(record)
    check_tests(record)
    require((REVIEW / "index.html").read_bytes() == (REVIEW / "U21.html").read_bytes(),
            "The current review has moved beyond U21")
    require(f'data-rev="{record["source_sha256"][:12]}"' in
            (REVIEW / "U21.html").read_text(encoding="utf8"), "Design review build")
    print("Review matches the recorded build")


if __name__ == "__main__":
    main()
