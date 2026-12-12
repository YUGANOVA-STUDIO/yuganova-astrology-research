#!/usr/bin/env python3
"""
YugaNova Corpus Audit Dashboard Generator
Reads data/audit_ledger.jsonl and outputs data/CORPUS_DASHBOARD.md + data/corpus_metrics.json.
"""

import argparse
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


def is_non_rounded_minute(raw_tob: str) -> bool:
    if not raw_tob:
        return False
    m = re.search(r"\b\d{1,2}[:.](\d{2})\b", raw_tob)
    if not m:
        return False
    minute = int(m.group(1))
    return minute not in {0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Corpus Audit Dashboard")
    parser.add_argument("--data-dir", default="data", help="Directory containing audit_ledger.jsonl")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    ledger_path = data_dir / "audit_ledger.jsonl"

    records = []
    if ledger_path.exists():
        with ledger_path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    records.append(json.loads(line))

    status_counts = Counter()
    reason_counts = Counter()
    domain_stats = defaultdict(lambda: {"PASS": 0, "QUARANTINE": 0, "REJECT": 0, "DATED_T1_T4": 0, "NON_ROUNDED": 0})
    temporal_counts = Counter()
    cohort_counts = Counter()

    for rec in records:
        st = rec.get("forensic_audit", {}).get("ingestion_status", "UNKNOWN")
        rc = rec.get("forensic_audit", {}).get("status_reason_code", "UNKNOWN")
        cohort = rec.get("cohort_type", "UNKNOWN")
        status_counts[st] += 1
        reason_counts[rc] += 1
        cohort_counts[cohort] += 1

        ev = rec.get("raw_evidence", {}).get("reported_events", [{}])[0]
        dom = (ev.get("domain_primary") or "DOM-00")[:6]
        t_grade = ev.get("temporal_grade", "T5")
        raw_tob = rec.get("birth_input_raw", {}).get("raw_time_string") or ""

        domain_stats[dom][st] = domain_stats[dom].get(st, 0) + 1
        if st == "PASS":
            temporal_counts[t_grade] += 1
            if t_grade in {"T1", "T2", "T3", "T4"}:
                domain_stats[dom]["DATED_T1_T4"] += 1
            if is_non_rounded_minute(raw_tob):
                domain_stats[dom]["NON_ROUNDED"] += 1

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    metrics = {
        "updated_at_utc": now,
        "total_audited": len(records),
        "status_counts": dict(status_counts),
        "cohort_counts": dict(cohort_counts),
        "temporal_counts_pass": dict(temporal_counts),
        "reason_counts": dict(reason_counts),
        "domain_stats": dict(sorted(domain_stats.items())),
    }

    data_dir.mkdir(parents=True, exist_ok=True)
    with (data_dir / "corpus_metrics.json").open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    lines = [
        "# YugaNova Phase 3 Corpus Audit Dashboard",
        f"**Last Updated (UTC):** `{now}`  ",
        f"**Total Audited Records:** `{len(records)}` | **PASS:** `{status_counts['PASS']}` | **QUARANTINE:** `{status_counts['QUARANTINE']}` | **REJECT:** `{status_counts['REJECT']}`",
        "",
        "## Domain Breakdown (`DOM-01` – `DOM-14`)",
        "",
        "| Domain | PASS | Dated (`T1`–`T4`) | Non-Rounded Min | QUARANTINE | REJECT |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for dom_idx in range(1, 15):
        dom = f"DOM-{dom_idx:02d}"
        s = domain_stats.get(dom, {"PASS": 0, "DATED_T1_T4": 0, "NON_ROUNDED": 0, "QUARANTINE": 0, "REJECT": 0})
        lines.append(
            f"| `{dom}` | {s['PASS']} | {s['DATED_T1_T4']} | {s['NON_ROUNDED']} | {s['QUARANTINE']} | {s['REJECT']} |"
        )

    lines.extend([
        "",
        "## Temporal Precision (`PASS` Records)",
        f"- **T1 (Exact Day):** {temporal_counts['T1']}",
        f"- **T2 (Exact Month):** {temporal_counts['T2']}",
        f"- **T3 (Exact Year):** {temporal_counts['T3']}",
        f"- **T4 (Anchored Duration):** {temporal_counts['T4']}",
        f"- **T5 (Undated / Promise-Only):** {temporal_counts['T5']}",
        "",
        "## Gate Reason Ledger (`AF-06` Zero Silent Drops)",
    ])
    for rc, cnt in sorted(reason_counts.items()):
        lines.append(f"- `{rc}`: **{cnt}**")

    md = "\n".join(lines) + "\n"
    (data_dir / "CORPUS_DASHBOARD.md").write_text(md, encoding="utf-8")

    gh_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_summary:
        with open(gh_summary, "a", encoding="utf-8") as f:
            f.write(md)

    print(f"[OK] Dashboard written to {data_dir / 'CORPUS_DASHBOARD.md'}")


if __name__ == "__main__":
    main()
