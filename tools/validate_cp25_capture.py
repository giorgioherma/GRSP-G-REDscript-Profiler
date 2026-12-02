"""Offline integrity gate for a single raw GRSP strict-F11 capture.

No game execution, native DLL loading, or claim of callback-entry accuracy.
Reads a ZIP or directory without extracting archive contents.
"""
import argparse
import csv
import io
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path, PurePosixPath
import zipfile


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def rows(read, name):
    return list(csv.DictReader(io.StringIO(read(name))))


def nonnegative(value):
    result = int(value)
    require(result >= 0, "negative count")
    return result


def compare_work(items, column, expected, label):
    values = [Decimal(r[column]) for r in items]
    require(all(v.is_finite() and v >= 0 for v in values), label + ": invalid exclusive time")
    # Writers independently round each value to six decimal places.
    tolerance = Decimal("0.0000005") * (len(values) + 1)
    require(abs(sum(values, Decimal(0)) - expected) <= tolerance,
            label + ": exclusive time disagreement")


def validate(read, *, allow_empty=False):
    summary = rows(read, "GRSP_Summary.csv")
    require(len(summary) == 1, "expected exactly one summary row")
    s = summary[0]
    cid = s["capture_id"]
    total = nonnegative(s["observed_calls"])
    duration = Decimal(s["duration_ms"])
    require(duration.is_finite() and duration > 0, "invalid duration")
    require(int(s["stop_unix_ms"]) >= int(s["start_unix_ms"]), "invalid capture timestamp order")
    require(s["frame_quality"] == "GOOD" and s["shard_merge_ok"].lower() == "true",
            "frame or shard quality failed")
    require(read("GCO-F11-Complete.flag").strip() == "F11_STOP", "missing explicit F11 stop")
    markers = rows(read, "GRSP_Markers.csv")
    require([r["event"] for r in markers] == ["START", "STOP_REQUEST", "QUIESCENT"],
            "invalid capture marker sequence")
    qpc = [int(r["qpc"]) for r in markers]
    require(0 < qpc[0] < qpc[1] <= qpc[2], "invalid marker QPC order")
    status = dict(line.split(": ", 1) for line in read("GRSP_Status.txt").splitlines() if ": " in line)
    for key in ("Bind/source mapping hook", "InvokeStatic hook", "InvokeVirtual hook",
                "Running-frame listener", "Multithread shard merge", "Last CSV dump"):
        require(status.get(key) == "OK", key + " failed")
    require(status.get("State") == "COMPLETE" and status.get("Capture ID") == cid,
            "status not complete or stale")
    callsites = rows(read, "Developer/RSP_CallSites.csv")
    fmap = rows(read, "Developer/RSP_FunctionMap.csv")
    frames = rows(read, "GRSP_Frames.csv")
    functions = rows(read, "GRSP_ByFunction.csv")
    owners = rows(read, "GRSP_ByMod.csv")
    for group in (markers, callsites, frames, functions, owners):
        require(all(r["capture_id"] == cid for r in group), "mixed capture IDs")
    require(len(frames) == nonnegative(s["frames"]) > 0, "frame row count disagrees")
    require(len({r["frame_id"] for r in frames}) == len(frames), "duplicate frame IDs")
    require(len({r["stable_callsite_id"] for r in callsites}) == len(callsites), "duplicate callsite IDs")
    by_id = {}
    for r in fmap:
        key = r["stable_function_id"]
        identity = (r["owner"], r["source_path"], r["function"])
        require(key not in by_id or by_id[key] == identity, "ambiguous function map ID")
        by_id[key] = identity
    kinds = Counter()
    by_function = Counter()
    by_owner = Counter()
    for r in callsites:
        count = nonnegative(r["calls"])
        require(count > 0, "zero-count callsite")
        require(r["call_kind"] in ("static", "virtual"), "unknown invoke kind")
        key = r["stable_function_id"]
        require(by_id.get(key) == (r["owner"], r["source_path"], r["source_function"]),
                "callsite attribution disagrees with function map")
        kinds[r["call_kind"]] += count
        by_function[key] += count
        by_owner[r["owner"]] += count
    for label, group, column in (
        ("callsites", callsites, "calls"), ("frames", frames, "total_calls"),
        ("functions", functions, "outgoing_calls"), ("owners", owners, "calls")
    ):
        require(sum(nonnegative(r[column]) for r in group) == total, label + ": count disagreement")
    function_counts = Counter()
    for r in functions:
        function_counts[r["stable_function_id"]] += nonnegative(r["outgoing_calls"])
    owner_counts = Counter()
    for r in owners:
        owner_counts[r["owner"]] += nonnegative(r["calls"])
    require(function_counts == by_function, "function totals disagree by identity")
    require(owner_counts == by_owner, "owner totals disagree by identity")
    require(nonnegative(s["named_static_calls"]) + nonnegative(s["unresolved_static_calls"]) == kinds["static"],
            "static target totals disagree")
    require(nonnegative(status["Last completed observed calls"]) == total, "status count disagreement")
    require(nonnegative(status["Last completed callsite rows"]) == len(callsites), "status callsite count disagreement")
    require(nonnegative(status["Last completed frame rows"]) == len(frames), "status frame count disagreement")
    require(nonnegative(status["Observed Redscript hook threads"]) ==
            nonnegative(status["Merged thread shards"]), "thread shard count disagreement")
    expected = Decimal(s["total_exclusive_instrumented_ms"])
    require(expected.is_finite() and expected >= 0, "invalid summary exclusive time")
    for label, group in (("callsites", callsites), ("frames", frames), ("functions", functions), ("owners", owners)):
        compare_work(group, "exclusive_instrumented_ms", expected, label)
    require(total > 0 or allow_empty, "completed capture contains no measured mod calls")
    if total:
        require(kinds["static"] > 0 and kinds["virtual"] > 0, "smoke capture does not exercise both invoke kinds")
    return {"result": "POSITIVE_SMOKE" if total else "EMPTY_DIAGNOSTIC",
            "capture_id": cid, "calls": total, "static": kinds["static"], "virtual": kinds["virtual"],
            "frames": len(frames), "callsites": len(callsites), "exclusive_ms": str(expected),
            "unresolved_static": nonnegative(s["unresolved_static_calls"]),
            "dropped_spikes": nonnegative(s["dropped_spikes"]),
            "dropped_hot_paths": nonnegative(s["dropped_hot_paths"])}


def validate_path(path, *, allow_empty=False):
    path = Path(path)
    if path.is_dir():
        return validate(lambda name: (path / name).read_text(encoding="utf-8-sig"), allow_empty=allow_empty)
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        summaries = [n for n in names if PurePosixPath(n).name == "GRSP_Summary.csv"]
        require(len(summaries) == 1, "ZIP must contain exactly one raw capture")
        base = PurePosixPath(summaries[0]).parent
        def read(name):
            full = str(base / name)
            require(names.count(full) == 1, "missing or duplicate archive member: " + name)
            return archive.read(full).decode("utf-8-sig")
        return validate(read, allow_empty=allow_empty)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--allow-empty", action="store_true", help="diagnose a zero-call capture; not positive proof")
    args = parser.parse_args()
    try:
        print(json.dumps(validate_path(args.capture, allow_empty=args.allow_empty), indent=2))
    except (ValueError, KeyError, OSError, ArithmeticError, zipfile.BadZipFile) as exc:
        parser.exit(1, "FAIL: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
