# YugaNova Astrology AI Research Pipeline (Phase 3 Complete Repo)

Zero-fabrication, deterministic data harvesting, SHA-256 deduplication, and gate validation pipeline pre-loaded with **Phase 1–2 locked contracts** and **Phase 3 Checkpoint 1 data (`131` verified `PASS` records across all 14 domains)**.

## What Is Pre-Loaded (14 Files)

```text
.
├── .github/
│   └── workflows/
│       ├── harvest_wave.yml            # One-tap runner (pre-set to W01W10 Checkpoint 1)
│       └── auto_validate_on_push.yml   # Auto-checks pushed batches & contracts
├── batches/
│   ├── phase3_iq_w01_w10.csv           # 131 verified PASS records (W01-W10, all 14 domains)
│   ├── phase3_quarantine_urls.txt      # 5 live-verified URLs for optional urls-mode run
│   ├── TEMPLATE_raw_batch.csv          # Blank template for future CSV waves
│   └── TEMPLATE_urls.txt               # Blank template for future URL waves
├── config/
│   ├── astro_contract_v1.json          # Locked Phase 1 Step 3 calculation contract
│   └── significator_map_v1.json        # Locked Phase 2 Step 6 14-domain map
├── data/
│   └── .gitkeep                        # Auto-populated by GitHub Actions after first run
├── scripts/
│   ├── yn_harvest_pipeline.py          # Harvester, PII scrubber, SHA-256 & AF-01..AF-07 gates
│   └── audit_corpus_stats.py           # Generates CORPUS_DASHBOARD.md & Job Summary
├── requirements.txt
├── .gitignore
└── README.md
```

## Quick Start (Zero Terminal Needed After Upload)

1. Go to **Settings -> Actions -> General -> Workflow permissions** and enable **Read and write permissions**, then click **Save**.
2. Open the **Actions** tab -> select **Phase 3 — Harvest & SHA-256 Gate Validator** -> tap **Run workflow**.
3. Leave all defaults untouched (`wave_id: W01W10`, `cohort: IQ`, `mode: csv`, `input_path: batches/phase3_iq_w01_w10.csv`) and tap the green **Run workflow** button.
4. Wait ~30 seconds for the green checkmark, then view your live corpus table in the run **Summary** or in `data/CORPUS_DASHBOARD.md`.
