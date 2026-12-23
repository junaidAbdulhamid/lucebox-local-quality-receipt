"""Offline comparison of supplied local-only evaluation records, not inference."""
import argparse
import json
import statistics
import sys
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def keys(value, expected, label):
    require(isinstance(value, dict) and set(value) == set(expected), f"{label}: expected keys {', '.join(expected)}")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def unique_dict(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def compare(data):
    keys(data, ("cases", "baseline", "candidate"), "document")
    require(isinstance(data["cases"], list) and data["cases"], "cases must be a nonempty list")
    cases = {}
    for c in data["cases"]:
        keys(c, ("id", "revision", "expected"), "case")
        require(all(nonempty(c[k]) for k in c), "case fields must be nonempty strings")
        require(c["id"] not in cases, f"duplicate case: {c['id']}")
        cases[c["id"]] = c

    def parse_run(name):
        run = data[name]
        keys(run, ("release", "records"), name)
        require(nonempty(run["release"]), f"{name}: empty release")
        require(isinstance(run["records"], list), f"{name}: records must be a list")
        records = {}
        for row in run["records"]:
            keys(row, ("id", "revision", "output", "latency_ms", "route"), name)
            require(nonempty(row["id"]) and nonempty(row["revision"]), f"{name}: invalid identity")
            require(row["id"] in cases, f"{name}: unknown case {row['id']}")
            require(row["id"] not in records, f"{name}: duplicate record {row['id']}")
            require(isinstance(row["output"], str), f"{name}: output must be a string")
            require(type(row["latency_ms"]) is int and 0 <= row["latency_ms"] <= 10**9,
                    f"{name}: latency must be an integer between 0 and 1000000000")
            require(row["route"] in ("local", "cloud"), f"{name}: route must be local or cloud")
            records[row["id"]] = row
        return records

    baseline, candidate = parse_run("baseline"), parse_run("candidate")
    rows = []
    matched = []
    for cid, case in cases.items():
        reasons = []
        for name, run in (("baseline", baseline), ("candidate", candidate)):
            row = run.get(cid)
            if row is None:
                reasons.append(f"{name}:missing")
            else:
                if row["revision"] != case["revision"]:
                    reasons.append(f"{name}:revision_mismatch")
                if row["route"] != "local":
                    reasons.append(f"{name}:not_local")
        if reasons:
            rows.append({"id": cid, "status": "excluded", "reasons": reasons})
            continue
        b, a = baseline[cid], candidate[cid]
        before, after = b["output"] == case["expected"], a["output"] == case["expected"]
        status = ("preserved" if before else "both_wrong") if before == after else ("fixed" if after else "regression")
        row = {"id": cid, "status": status, "baseline_correct": before, "candidate_correct": after,
               "baseline_ms": b["latency_ms"], "candidate_ms": a["latency_ms"],
               "delta_ms": a["latency_ms"] - b["latency_ms"]}
        rows.append(row)
        matched.append(row)
    counts = {s: sum(r["status"] == s for r in rows) for s in ("preserved", "fixed", "regression", "both_wrong", "excluded")}
    return {
        "scope": "supplied synthetic exact-output records; local-only matched revision pairs",
        "baseline_release": data["baseline"]["release"],
        "candidate_release": data["candidate"]["release"],
        "planned": len(cases),
        "matched": len(matched),
        "counts": counts,
        "baseline_correct_matched": sum(r["baseline_correct"] for r in matched),
        "candidate_correct_matched": sum(r["candidate_correct"] for r in matched),
        "median_matched_latency_delta_ms": statistics.median(r["delta_ms"] for r in matched) if matched else None,
        "verdict": "HOLD" if counts["excluded"] or counts["regression"] or counts["both_wrong"] else "PASS",
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.fixture.read_text(encoding="utf-8"), object_pairs_hook=unique_dict)
        report = compare(data)
    except (ValueError, OSError, RecursionError) as err:
        print(f"Invalid input: {err}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
