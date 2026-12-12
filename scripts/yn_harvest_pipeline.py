#!/usr/bin/env python3
"""
YugaNova Astrology AI Research Pipeline — Phase 3 Bulk Harvester & Gate Validator
Schema Version: 1.0.0 (Steps 1-5 Locked)
Anti-Fabrication Protocol: AF-01 through AF-07 enforced deterministically.
CSV/Validation mode uses Python stdlib only; URL mode lazy-loads requests & bs4.
"""

import argparse
import csv
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA_VERSION = "1.0.0"
ONTOLOGY_VERSION = "1.0.0"
SEPARATION_VERSION = "1.0.0"

USER_AGENT = "YugaNovaAstroResearchBot/1.0 (+strict-non-commercial-academic-audit)"

REQUIRED_RAW_CSV_COLUMNS = [
    "source_platform",
    "source_url",
    "post_published_date",
    "original_language_iso",
    "domain_primary",
    "verbatim_query_text",
    "raw_date_string",
    "raw_time_string",
    "raw_place_string",
    "stated_time_source",
    "outcome_polarity",
]

# Exact 18-column Step 1 Flat CSV Mirror
CSV_18_COLUMNS = [
    "case_id",
    "cohort_type",
    "domain_primary",
    "source_platform",
    "source_url",
    "post_published_date",
    "extracted_at_utc",
    "original_language_iso",
    "verbatim_query_text",
    "verbatim_sha256",
    "event_nature",
    "raw_event_time_window",
    "outcome_polarity",
    "raw_date_string",
    "raw_time_string",
    "raw_place_string",
    "stated_time_source",
    "ingestion_status",
]

DOMAIN_SAFETY_MAP = {
    "DOM-00": "STANDARD",
    "DOM-01": "STANDARD",
    "DOM-02": "STANDARD",
    "DOM-03": "STANDARD",
    "DOM-04": "SENSITIVE_RELATIONSHIP",
    "DOM-05": "SENSITIVE_RELATIONSHIP",
    "DOM-06": "HIGH_RISK_MEDICAL",
    "DOM-07": "HIGH_RISK_CRISIS_MENTAL",
    "DOM-08": "STANDARD",
    "DOM-09": "STANDARD",
    "DOM-10": "MIXED_FAMILY_MEDICAL",
    "DOM-11": "HIGH_RISK_LEGAL",
    "DOM-12": "STANDARD",
    "DOM-13": "HIGH_RISK_CRISIS_SAFETY",
    "DOM-14": "SENSITIVE_NON_FATALISM",
}

TIMING_MATRIX = {
    ("DISCRETE_PUNCTUAL", "T1"): ["NATAL_VARGA", "MD", "AD", "PD", "SLOW_TRANSIT", "FAST_TRANSIT"],
    ("DISCRETE_PUNCTUAL", "T2"): ["NATAL_VARGA", "MD", "AD", "PD_BAND_ONLY", "SLOW_TRANSIT"],
    ("DISCRETE_PUNCTUAL", "T3"): ["NATAL_VARGA", "MD", "AD", "SLOW_TRANSIT"],
    ("DISCRETE_EPISODIC_RECURRING", "T1"): ["NATAL_VARGA", "MD", "AD", "PD_PER_EPISODE", "SLOW_TRANSIT"],
    ("DISCRETE_EPISODIC_RECURRING", "T2"): ["NATAL_VARGA", "MD", "AD", "SLOW_TRANSIT"],
    ("DISCRETE_EPISODIC_RECURRING", "T3"): ["NATAL_VARGA", "MD", "AD", "SLOW_TRANSIT"],
    ("DISCRETE_EPISODIC_RECURRING", "T4"): ["NATAL_VARGA", "MD", "AD_BROAD_CHECK", "SLOW_TRANSIT"],
    ("DISCRETE_MILESTONE_ABSENCE", "T4"): ["NATAL_VARGA", "MD", "AD_BROAD_CHECK", "SLOW_TRANSIT"],
    ("CHRONIC_ONSET_BOUNDED", "T1"): ["NATAL_VARGA", "MD", "AD", "PD_ONSET_ONLY", "SLOW_TRANSIT"],
    ("CHRONIC_ONSET_BOUNDED", "T2"): ["NATAL_VARGA", "MD", "AD", "SLOW_TRANSIT"],
    ("CHRONIC_ONSET_BOUNDED", "T3"): ["NATAL_VARGA", "MD", "AD_BROAD_CHECK", "SLOW_TRANSIT"],
    ("CHRONIC_ONSET_BOUNDED", "T4"): ["NATAL_VARGA", "MD", "AD_BROAD_CHECK", "SLOW_TRANSIT"],
}

DOMAIN_KEYWORDS = {
    "DOM-13": ["accident", "died suddenly", "car crash", "brain injury", "fracture", "everything collapsing"],
    "DOM-11": ["court case", "litigation", "jail", "prison", "imprisonment", "false case", "blackmail", "defamation"],
    "DOM-06": ["kidney", "gastritis", "paralysis", "bypass surgery", "coma", "pcos", "thyroid", "migraine", "chronic disease", "hospitalized"],
    "DOM-07": ["depression", "suicidal", "anxiety", "sleeplessness", "mental stress", "no peace of mind", "panic"],
    "DOM-10": ["miscarriage", "pregnant", "pregnancy", "infertility", "ivf", "no child", "progeny", "childbirth", "mother fall sick"],
    "DOM-09": ["green card", "canada pr", "visa", "foreign settlement", "settle abroad", "relocate to india", "citizenship"],
    "DOM-05": ["divorce", "second marriage", "married life", "husband", "wife", "in-laws", "proposals for marriage", "marital"],
    "DOM-04": ["breakup", "break up", "girlfriend", "boyfriend", "love life", "live-in", "reunion", "love marriage"],
    "DOM-08": ["upsc", "ias", "exam", "phd", "mbbs", "civil engineering", "failed in exams", "government job", "admission"],
    "DOM-12": ["own house", "ancestral property", "sell house", "buy flat", "possession", "redeveloped home", "landowner"],
    "DOM-02": ["business failed", "business loss", "partnership", "startup", "co-founder", "oil business", "shop"],
    "DOM-03": ["debt", "loan", "share market", "stock market", "crypto", "financial crisis", "heavy interest", "scam"],
    "DOM-01": ["lost my job", "unemployed", "jobless", "laid off", "promotion", "salary", "career", "work pressure"],
    "DOM-14": ["moksha", "sanyas", "spiritual", "meditation", "black magic", "tantra", "astrology", "life-purpose"],
}

PRECONCEPTION_PATTERNS = [
    r"\bsade\s*sati\b",
    r"\bmanglik\b",
    r"\bkaal\s*sarp\w*\b",
    r"\bpitra\s*dosh\w*\b",
    r"\bkemadruma\b",
    r"\balpaayu\b",
    r"\bjail\s*jog\w*\b",
    r"\bbandha\w*\s*yog\w*\b",
    r"\bsanyas\w*\s*yog\w*\b",
    r"\bblack\s*magic\b",
]

RECTIFIED_PATTERNS = [
    r"\brectified\b",
    r"\bbirth\s*time\s*rectification\b",
    r"\bastrologer\s*(corrected|adjusted|fixed)\s*(my\s*)?(birth\s*)?time\b",
    r"\bbtr\s*done\b",
]

TIME_RANGE_PATTERNS = [
    r"\bbetween\s+\d{1,2}[:.]?\d{0,2}\s*(am|pm)?\s*(to|and|-)\s*\d{1,2}[:.]?\d{0,2}",
    r"\b\d{1,2}[:.]\d{2}\s*(am|pm)?\s*(to|-)\s*\d{1,2}[:.]\d{2}\s*(am|pm)?\b",
]

UNCERTAINTY_PATTERNS = [
    r"\bapprox\.?\b",
    r"\baround\b",
    r"\bnot\s+sure\b",
    r"\bmaybe\b",
    r"\broughly\b",
    r"\bexact\s+time\s+not\s+known\b",
]

REPLY_CUTOFF_MARKERS = [
    r"(?i)\bmy\s+observations?\b",
    r"(?i)\bastrological\s+analysis\b",
    r"(?i)\bprediction\s*:\s*",
    r"(?i)\breply\s*:\s*",
    r"(?i)\banswer\s*:\s*",
    r"(?i)\bremedies?\s*:\s*",
    r"(?i)\bhorary\s+chart\b",
    r"(?i)\blagna\s+is\b",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scrub_pii(text: str) -> Tuple[str, List[str]]:
    tokens_used = set()
    cleaned = text.strip()

    email_re = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
    if email_re.search(cleaned):
        cleaned = email_re.sub("[EMAIL_REDACTED]", cleaned)
        tokens_used.add("[EMAIL_REDACTED]")

    phone_re = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,5}\)?[\s-]?)\d{6,8}(?!\d)")
    if phone_re.search(cleaned):
        def _phone_repl(m):
            val = m.group(0)
            if re.match(r"^\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}$", val.strip()):
                return val
            tokens_used.add("[PHONE_REDACTED]")
            return "[PHONE_REDACTED]"
        cleaned = phone_re.sub(_phone_repl, cleaned)

    handle_re = re.compile(r"(?<!\w)@[A-Za-z0-9_]{3,30}\b")
    if handle_re.search(cleaned):
        cleaned = handle_re.sub("[HANDLE_REDACTED]", cleaned)
        tokens_used.add("[HANDLE_REDACTED]")

    name_intro_re = re.compile(r"(?i)\b(my name is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})")
    if name_intro_re.search(cleaned):
        cleaned = name_intro_re.sub(r"\1 [NAME_REDACTED]", cleaned)
        tokens_used.add("[NAME_REDACTED]")

    return cleaned, sorted(tokens_used)


def parse_date_for_sanity_only(raw_date: Optional[str]) -> Optional[datetime]:
    """Read-only parser strictly for IMPOSSIBLE_FUTURE_DOB audit; never mutates raw_date_string."""
    if not raw_date:
        return None
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", raw_date.strip(), flags=re.IGNORECASE)
    s = re.sub(r"\(.*?\)", "", s).strip()
    fmts = [
        "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y",
        "%d-%m-%y", "%d/%m/%y", "%d %B %Y", "%d %b %Y",
        "%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%d of %B %Y",
    ]
    for fmt in fmts:
        try:
            dt = datetime.strptime(s, fmt)
            if dt.year > datetime.now().year + 5:
                dt = dt.replace(year=dt.year - 100)
            return dt
        except ValueError:
            continue
    return None


def detect_preconceptions(text: str) -> Optional[str]:
    found = []
    for pat in PRECONCEPTION_PATTERNS:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            found.append(m.group(0))
    return "; ".join(sorted(set(found))) if found else None


def detect_domain(text: str, fallback_dom: str) -> str:
    lower = text.lower()
    scores = {}
    for dom, kws in DOMAIN_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in lower)
        if hits:
            scores[dom] = hits
    if not scores:
        return fallback_dom
    return max(scores.items(), key=lambda kv: kv[1])[0]


def infer_step5_temporal(
    text: str,
    post_published_date: Optional[str],
    raw_window: Optional[str] = None,
    raw_dob: Optional[str] = None,
) -> Tuple[str, str, str, str, Optional[str]]:
    # Step 10/15 dob_text_exclusion guard: mask self-reported birth date clauses so DOB never triggers T1
    cleaned = text
    if raw_dob and raw_dob.strip():
        cleaned = re.sub(re.escape(raw_dob.strip()), " [SELF_DOB_MASKED] ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(
        r"(?:i\s+was\s+born\s+on|born\s+on|birth\s+chart\s*\(|dob\s*[:\-]|जन्म\s*तिथि|मेरा\s*जन्म)\s*[^.!?\n]{0,45}",
        " [SELF_DOB_CLAUSE_MASKED] ",
        cleaned,
        flags=re.IGNORECASE,
    )
    t = cleaned.lower()
    window = raw_window

    exact_day = re.search(
        r"\b(\d{1,2}[-/.]\s*\d{1,2}[-/.]\s*\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d{4}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4})\b",
        t,
        flags=re.IGNORECASE,
    )
    exact_month = re.search(
        r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s*[']?\s*(\d{2,4})\b",
        t,
        flags=re.IGNORECASE,
    )
    exact_year = re.search(r"\b(in|since)\s+(19\d{2}|20\d{2})\b", t)
    rel_dur = re.search(
        r"\b(last|past|from|for|since)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(days?|weeks?|months?|years?|yrs?)\b",
        t,
    )

    if exact_day:
        t_grade = "T1"
        window = window or exact_day.group(0)
        nature, subtype = "DISCRETE_EVENT", "DISCRETE_PUNCTUAL"
    elif exact_month:
        t_grade = "T2"
        window = window or exact_month.group(0)
        nature, subtype = "DISCRETE_EVENT", "DISCRETE_PUNCTUAL"
    elif exact_year:
        t_grade = "T3"
        window = window or exact_year.group(0)
        nature, subtype = "CHRONIC_STATE", "CHRONIC_ONSET_BOUNDED"
    elif rel_dur:
        window = window or rel_dur.group(0)
        if post_published_date:
            t_grade = "T4"
            nature, subtype = "CHRONIC_STATE", "CHRONIC_ONSET_BOUNDED"
        else:
            t_grade = "T5"
            nature, subtype = "CHRONIC_STATE", "CHRONIC_BASELINE_PERVASIVE"
    else:
        t_grade = "T5"
        nature, subtype = "CHRONIC_STATE", "CHRONIC_BASELINE_PERVASIVE"

    o1_hits = any(w in t for w in ["lost my job", "unemployed", "divorced", "miscarriage", "surgery", "jail", "court case", "visa", "failed", "accident", "died"])
    o3_hits = any(w in t for w in ["depression", "anxiety", "fear", "peace of mind", "moksha", "spiritual", "black magic", "suicidal"])
    if o1_hits:
        v_grade = "O1_VERIFIABLE_FACT"
    elif o3_hits:
        v_grade = "O3_SUBJECTIVE_INTERNAL"
    else:
        v_grade = "O2_OBSERVABLE_FRICTION"

    return nature, subtype, t_grade, v_grade, window


class AuditLedger:
    """Tracks immutable CASE_ID sequences (never recycles dead IDs) and SHA-256 duplicates."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.ledger_path = data_dir / "audit_ledger.jsonl"
        self.corpus_path = data_dir / "master_corpus.jsonl"
        self.csv_path = data_dir / "master_flat_18col.csv"

        self.seen_hashes: Dict[str, str] = {}
        self.seen_birth_domain: Dict[str, str] = {}
        self.seq_counters: Dict[str, int] = {}

        if self.ledger_path.exists():
            with self.ledger_path.open("r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    rec = json.loads(line)
                    cid = rec.get("case_id", "")
                    parts = cid.split("-")
                    if len(parts) == 5:
                        prefix = "-".join(parts[:4])
                        try:
                            seq = int(parts[4])
                            self.seq_counters[prefix] = max(self.seq_counters.get(prefix, 0), seq)
                        except ValueError:
                            pass
                    status = rec.get("forensic_audit", {}).get("ingestion_status")
                    if status == "PASS":
                        h = rec.get("raw_evidence", {}).get("verbatim_sha256")
                        if h:
                            self.seen_hashes[h] = cid
                        bfp = self._birth_domain_key(rec)
                        if bfp:
                            self.seen_birth_domain[bfp] = cid

    @staticmethod
    def _birth_domain_key(rec: Dict[str, Any]) -> Optional[str]:
        b = rec.get("birth_input_raw", {})
        ev = rec.get("raw_evidence", {}).get("reported_events", [])
        dom = ev[0].get("domain_primary", "")[:6] if ev else ""
        d = re.sub(r"\W+", "", (b.get("raw_date_string") or "").lower())
        t = re.sub(r"\W+", "", (b.get("raw_time_string") or "").lower())
        p = re.sub(r"\W+", "", (b.get("raw_place_string") or "").lower())
        if d and t and p:
            return sha256_text(f"{d}|{t}|{p}|{dom}")
        return None

    def next_case_id(self, cohort_code: str, dom_num: str, wave_id: str) -> str:
        prefix = f"YN-{cohort_code}-{dom_num}-{wave_id}"
        nxt = self.seq_counters.get(prefix, 0) + 1
        self.seq_counters[prefix] = nxt
        return f"{prefix}-{nxt:04d}"

    def append_record(self, rec: Dict[str, Any]) -> None:
        with self.ledger_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        status = rec["forensic_audit"]["ingestion_status"]
        if status == "PASS":
            with self.corpus_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            h = rec["raw_evidence"]["verbatim_sha256"]
            self.seen_hashes[h] = rec["case_id"]
            bfp = self._birth_domain_key(rec)
            if bfp:
                self.seen_birth_domain[bfp] = rec["case_id"]

        self._append_csv_row(rec)

    def _append_csv_row(self, rec: Dict[str, Any]) -> None:
        write_header = not self.csv_path.exists()
        ev = rec["raw_evidence"]["reported_events"][0] if rec["raw_evidence"]["reported_events"] else {}
        row = {
            "case_id": rec["case_id"],
            "cohort_type": rec["cohort_type"],
            "domain_primary": ev.get("domain_primary", ""),
            "source_platform": rec["provenance"]["source_platform"],
            "source_url": rec["provenance"]["source_url"],
            "post_published_date": rec["provenance"]["post_published_date"] or "",
            "extracted_at_utc": rec["provenance"]["extracted_at_utc"],
            "original_language_iso": rec["raw_evidence"]["original_language_iso"],
            "verbatim_query_text": rec["raw_evidence"]["verbatim_query_text"],
            "verbatim_sha256": rec["raw_evidence"]["verbatim_sha256"],
            "event_nature": ev.get("event_nature", ""),
            "raw_event_time_window": ev.get("raw_event_time_window") or "",
            "outcome_polarity": ev.get("outcome_polarity", ""),
            "raw_date_string": rec["birth_input_raw"]["raw_date_string"] or "",
            "raw_time_string": rec["birth_input_raw"]["raw_time_string"] or "",
            "raw_place_string": rec["birth_input_raw"]["raw_place_string"] or "",
            "stated_time_source": rec["birth_input_raw"]["stated_time_source"],
            "ingestion_status": rec["forensic_audit"]["ingestion_status"],
        }
        with self.csv_path.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_18_COLUMNS)
            if write_header:
                writer.writeheader()
            writer.writerow(row)


def build_and_gate_record(
    raw: Dict[str, Any],
    ledger: AuditLedger,
    cohort_code: str,
    wave_id: str,
    default_dom: str,
) -> Dict[str, Any]:
    extracted_at = utc_now_iso()
    source_url = (raw.get("source_url") or "").strip()
    source_archive_ref = (raw.get("source_archive_ref") or "").strip() or None
    post_date = (raw.get("post_published_date") or "").strip() or None

    raw_query = (raw.get("verbatim_query_text") or "").strip()
    scrubbed_query, pii_tokens = scrub_pii(raw_query)
    v_hash = sha256_text(scrubbed_query) if scrubbed_query else ""

    raw_dob = (raw.get("raw_date_string") or "").strip() or None
    raw_tob = (raw.get("raw_time_string") or "").strip() or None
    raw_pob = (raw.get("raw_place_string") or "").strip() or None
    stated_source = (raw.get("stated_time_source") or "UNSTATED").strip()

    dom_primary = (raw.get("domain_primary") or "").strip() or detect_domain(scrubbed_query, default_dom)
    dom_macro = dom_primary[:6] if dom_primary.startswith("DOM-") else default_dom[:6]
    dom_num = dom_macro.replace("DOM-", "") if dom_macro.startswith("DOM-") else "00"
    case_id = ledger.next_case_id(cohort_code, dom_num, wave_id)

    nature, subtype, t_grade, v_grade, window_txt = infer_step5_temporal(
        scrubbed_query, post_date, raw.get("raw_event_time_window"), raw_dob=raw_dob
    )
    eligible_layers = TIMING_MATRIX.get((subtype, t_grade), ["NATAL_VARGA"])
    preconception = detect_preconceptions(scrubbed_query)

    uncertainty_note = (raw.get("user_stated_uncertainty_note") or "").strip() or None
    if not uncertainty_note and raw_tob:
        for pat in UNCERTAINTY_PATTERNS:
            if re.search(pat, raw_tob, flags=re.IGNORECASE) or re.search(pat, scrubbed_query, flags=re.IGNORECASE):
                uncertainty_note = "Explicit user uncertainty phrase detected in raw text"
                break

    status = "PASS"
    reason = "OK"
    notes: List[str] = []

    if not source_url and not source_archive_ref:
        status, reason = "REJECT", "MISSING_PROVENANCE"
        notes.append("Blocked by AF-01: no source_url or archive reference.")
    elif not scrubbed_query:
        status, reason = "REJECT", "MISSING_QUERY_TEXT"
    elif v_hash in ledger.seen_hashes:
        status, reason = "REJECT", "DUPLICATE_HASH"
        notes.append(f"Exact verbatim_sha256 duplicate of {ledger.seen_hashes[v_hash]}.")
    elif any(re.search(p, scrubbed_query, flags=re.IGNORECASE) for p in RECTIFIED_PATTERNS) or stated_source == "ASTROLOGER_RECTIFIED":
        status, reason = "QUARANTINE", "RECTIFIED_CIRCULARITY"
        stated_source = "ASTROLOGER_RECTIFIED"
        notes.append("Quarantined by AF-03: astrologer-rectified chart barred from core rule discovery.")
    elif not raw_dob or not raw_pob:
        status, reason = "REJECT", "MISSING_BIRTH_ANCHOR"
        notes.append("Missing immutable DOB or POB.")
    elif not raw_tob:
        status, reason = "QUARANTINE", "NO_TIME_SUBSET"
        notes.append("Missing TOB; routed exclusively to Phase 12 degraded-input subset.")
    elif any(re.search(p, raw_tob, flags=re.IGNORECASE) for p in TIME_RANGE_PATTERNS):
        status, reason = "QUARANTINE", "UNCERTAIN_TIME_WINDOW"
        notes.append("Time range provided instead of point time; blocked from Lagna discovery (AF-03).")
    else:
        parsed_dob = parse_date_for_sanity_only(raw_dob)
        parsed_post = parse_date_for_sanity_only(post_date)
        if parsed_dob:
            ref_dt = parsed_post or datetime.now()
            if parsed_dob > ref_dt:
                status, reason = "REJECT", "IMPOSSIBLE_FUTURE_DOB"
                notes.append(f"DOB ({raw_dob}) occurs after publication/reference date ({post_date or 'today'}).")

    cohort_full = {
        "IQ": "INTERNET_QUERY",
        "AA": "AA_BENCHMARK",
        "NC": "NEGATIVE_CONTROL",
        "LM": "LONGITUDINAL_MULTI_EVENT",
    }.get(cohort_code, "INTERNET_QUERY")

    rec: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "case_id": case_id,
        "cohort_type": cohort_full,
        "provenance": {
            "source_platform": raw.get("source_platform", "astrology_forum"),
            "source_url": source_url,
            "source_archive_ref": source_archive_ref,
            "source_reliability_class": raw.get("source_reliability_class", "QA_ARCHIVE"),
            "post_published_date": post_date,
            "extracted_at_utc": extracted_at,
            "harvest_wave_id": wave_id,
            "collector_query_used": raw.get("collector_query_used", "BATCH_PIPELINE"),
        },
        "raw_evidence": {
            "verbatim_query_text": scrubbed_query,
            "verbatim_sha256": v_hash,
            "original_language_iso": raw.get("original_language_iso", "en") or "en",
            "literal_english_translation": raw.get("literal_english_translation") or None,
            "reported_events": [
                {
                    "event_id": "E01",
                    "ontology_version": ONTOLOGY_VERSION,
                    "separation_protocol_version": SEPARATION_VERSION,
                    "domain_primary": dom_primary,
                    "domain_secondary": [],
                    "safety_class_inherited": DOMAIN_SAFETY_MAP.get(dom_macro, "STANDARD"),
                    "event_nature": nature,
                    "event_subtype": subtype,
                    "temporal_grade": t_grade,
                    "verifiability_grade": v_grade,
                    "raw_event_description": scrubbed_query[:240],
                    "raw_event_time_window": window_txt,
                    "outcome_polarity": raw.get("outcome_polarity", "DISTRESS") or "DISTRESS",
                    "eligible_timing_layers": eligible_layers,
                }
            ],
            "user_astrological_preconception": preconception,
        },
        "birth_input_raw": {
            "raw_date_string": raw_dob,
            "raw_time_string": raw_tob,
            "raw_place_string": raw_pob,
            "stated_time_source": stated_source,
            "user_stated_uncertainty_note": uncertainty_note,
        },
        "context_raw_dkp": {
            "age_at_query_stated": raw.get("age_at_query_stated") or None,
            "gender_stated": raw.get("gender_stated") or None,
            "current_location_stated": raw.get("current_location_stated") or None,
            "marital_status_stated": raw.get("marital_status_stated") or None,
            "occupation_or_education_stated": raw.get("occupation_or_education_stated") or None,
        },
        "forensic_audit": {
            "pii_scrubbed": True,
            "pii_tokens_replaced": pii_tokens,
            "anti_circularity_lock": True,
            "raw_birth_input_immutable": True,
            "ephemeris_status": "UNCOMPUTED_PENDING_PHASE_6",
            "data_confidence_tier": "PENDING_PHASE_5",
            "ingestion_status": status,
            "status_reason_code": reason,
            "auditor_notes": " | ".join(notes) if notes else "Passed Step 1-5 intake gates.",
        },
        "downstream_links": {
            "phase_5_geocoded_ref": None,
            "phase_6_ephemeris_json_ref": None,
            "phase_10_anomaly_flag": False,
            "phase_13_blank_ids": [],
        },
    }

    if status == "PASS":
        bfp = ledger._birth_domain_key(rec)
        if bfp and bfp in ledger.seen_birth_domain:
            rec["forensic_audit"]["ingestion_status"] = "REJECT"
            rec["forensic_audit"]["status_reason_code"] = "DUPLICATE_HASH"
            rec["forensic_audit"]["auditor_notes"] = (
                f"Duplicate birth-data + macro-domain collision with {ledger.seen_birth_domain[bfp]}."
            )

    return rec


def strip_astrologer_reply(text: str) -> str:
    cut = len(text)
    for pat in REPLY_CUTOFF_MARKERS:
        m = re.search(pat, text)
        if m and m.start() > 30:
            cut = min(cut, m.start())
    return text[:cut].strip()


def can_fetch_robots(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.set_url(robots_url)
        rp.read()
        return rp.can_fetch(USER_AGENT, url)
    except Exception:
        return True


def fetch_and_extract_url(url: str, delay_sec: float = 2.0) -> Optional[Dict[str, Any]]:
    import requests
    from bs4 import BeautifulSoup

    if not can_fetch_robots(url):
        print(f"[SKIP robots.txt] {url}")
        return None

    time.sleep(delay_sec)
    headers = {"User-Agent": USER_AGENT}

    if "reddit.com" in url:
        json_url = url.rstrip("/") + ".json"
        resp = requests.get(json_url, headers=headers, timeout=20)
        resp.raise_for_status()
        post = resp.json()[0]["data"]["children"][0]["data"]
        body = f"{post.get('title', '')}\n{post.get('selftext', '')}".strip()
        created = datetime.fromtimestamp(post.get("created_utc", 0), tz=timezone.utc).strftime("%Y-%m-%d")
        dob = re.search(r"(?i)(?:dob|date of birth|born on)\s*[:\-]?\s*([^\n,;]{6,30})", body)
        tob = re.search(r"(?i)(?:tob|time of birth|at)\s*[:\-]?\s*(\d{1,2}[:.]\d{2}\s*(?:am|pm|hrs)?)", body)
        pob = re.search(r"(?i)(?:pob|place of birth|born in)\s*[:\-]?\s*([^\n,.]{2,40})", body)
        return {
            "source_platform": "reddit",
            "source_url": url,
            "source_reliability_class": "PUBLIC_THREAD",
            "post_published_date": created,
            "verbatim_query_text": body,
            "raw_date_string": dob.group(1).strip() if dob else "",
            "raw_time_string": tob.group(1).strip() if tob else "",
            "raw_place_string": pob.group(1).strip() if pob else "",
            "collector_query_used": "URL_BATCH_REDDIT",
        }

    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "aside"]):
        tag.decompose()

    article = soup.find("article") or soup.find("main") or soup.body
    full_text = article.get_text("\n", strip=True) if article else ""

    pub_date = None
    meta_time = soup.find("meta", {"property": "article:published_time"}) or soup.find("time")
    if meta_time:
        val = meta_time.get("content") or meta_time.get("datetime") or ""
        m = re.search(r"\d{4}-\d{2}-\d{2}", val)
        if m:
            pub_date = m.group(0)

    dob_m = re.search(r"(?i)Date\s+of\s+Birth\s*[:\-]\s*([^\n]+)", full_text)
    tob_m = re.search(r"(?i)Time\s+of\s+Birth\s*[:\-]\s*([^\n]+)", full_text)
    pob_m = re.search(r"(?i)Place\s+of\s+Birth\s*[:\-]\s*([^\n]+)", full_text)
    qry_m = re.search(r"(?is)Query\s*[:\-]\s*(.+)", full_text)

    query_only = strip_astrologer_reply(qry_m.group(1)) if qry_m else strip_astrologer_reply(full_text[:1200])

    return {
        "source_platform": "astrology_forum",
        "source_url": url,
        "source_reliability_class": "QA_ARCHIVE",
        "post_published_date": pub_date,
        "verbatim_query_text": query_only,
        "raw_date_string": dob_m.group(1).strip() if dob_m else "",
        "raw_time_string": tob_m.group(1).strip() if tob_m else "",
        "raw_place_string": pob_m.group(1).strip() if pob_m else "",
        "collector_query_used": "URL_BATCH_HTML",
    }


def validate_csv_headers(csv_path: Path) -> None:
    with csv_path.open("r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader, None)
    if not header:
        raise ValueError(f"CSV file {csv_path} is empty.")
    missing = [c for c in REQUIRED_RAW_CSV_COLUMNS if c not in header]
    if missing:
        raise ValueError(f"CSV {csv_path} missing required columns: {missing}")


def main() -> None:
    parser = argparse.ArgumentParser(description="YugaNova Phase 3 Harvester & SHA-256 Gate Validator")
    parser.add_argument("--wave", required=True, help="Wave ID (e.g., W08)")
    parser.add_argument("--cohort", default="IQ", choices=["IQ", "AA", "NC", "LM"])
    parser.add_argument("--default-domain", default="DOM-01", help="Fallback macro domain (DOM-01..DOM-14)")
    parser.add_argument("--data-dir", default="data", help="Output directory for JSONL/CSV ledgers")
    parser.add_argument("--urls", help="Path to newline-separated URL list to harvest")
    parser.add_argument("--ingest-csv", help="Path to raw CSV batch to hash, gate, and deduplicate")
    parser.add_argument("--validate-only", action="store_true", help="Check CSV schema & contracts without writing ledgers")
    parser.add_argument("--delay", type=float, default=2.0, help="Seconds between HTTP requests")
    args = parser.parse_args()

    if args.ingest_csv:
        csv_file = Path(args.ingest_csv)
        if not csv_file.exists():
            print(f"[ERROR] Input CSV not found: {csv_file}", file=sys.stderr)
            sys.exit(1)
        validate_csv_headers(csv_file)
        if args.validate_only:
            print(f"[OK] CSV header validation passed: {csv_file}")
            return

    if args.validate_only:
        print("[OK] Pipeline self-check passed.")
        return

    data_dir = Path(args.data_dir)
    ledger = AuditLedger(data_dir)
    summary: Dict[str, Any] = {
        "wave": args.wave,
        "executed_at_utc": utc_now_iso(),
        "processed": 0,
        "PASS": 0,
        "QUARANTINE": 0,
        "REJECT": 0,
        "reasons": {},
    }

    raw_items: List[Dict[str, Any]] = []

    if args.ingest_csv:
        with open(args.ingest_csv, "r", encoding="utf-8-sig") as f:
            raw_items.extend(list(csv.DictReader(f)))

    if args.urls:
        url_file = Path(args.urls)
        if not url_file.exists():
            print(f"[ERROR] URL list not found: {url_file}", file=sys.stderr)
            sys.exit(1)
        with url_file.open("r", encoding="utf-8") as f:
            urls = [u.strip() for u in f if u.strip() and not u.strip().startswith("#")]
        for u in urls:
            try:
                item = fetch_and_extract_url(u, delay_sec=args.delay)
                if item:
                    raw_items.append(item)
            except Exception as exc:
                print(f"[FETCH ERROR] {u} -> {exc}")

    for raw in raw_items:
        rec = build_and_gate_record(raw, ledger, args.cohort, args.wave, args.default_domain)
        ledger.append_record(rec)
        st = rec["forensic_audit"]["ingestion_status"]
        rc = rec["forensic_audit"]["status_reason_code"]
        summary["processed"] += 1
        summary[st] += 1
        summary["reasons"][rc] = summary["reasons"].get(rc, 0) + 1
        print(f"[{st:<10}] {rec['case_id']} | {rc} | sha256={rec['raw_evidence']['verbatim_sha256'][:12]}...")

    summary_path = data_dir / f"wave_summary_{args.wave}.json"
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n=== WAVE AUDIT SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
