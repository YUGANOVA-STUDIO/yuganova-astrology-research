# YugaNova Phase 5 Forensic Audit & Confidence Triage Dashboard
**Last Updated (UTC):** `2026-12-12T10:58:33Z`  
**Total Audited Charts:** `188` | **Phase 6 Ephemeris-Ready:** `187` | **Countries:** `24`

## 4-Tier Confidence Triage by Cohort

| Cohort | N | Tier A (Gold / D60) | Tier B (High / D30) | Tier C (Mod / D1) | Tier D1 (Chandra) | Tier D2 (Quarantine) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `IQ` | 131 | 0 | 32 | 72 | 26 | 1 |
| `AA` | 26 | 13 | 6 | 7 | 0 | 0 |
| `NC` | 18 | 4 | 6 | 8 | 0 | 0 |
| `LM` | 13 | 4 | 3 | 6 | 0 | 0 |
| **TOTAL** | **188** | **21** | **47** | **93** | **26** | **1** |

## Downstream Analytical Layer Eligibility (Pre-Phase-6 Cusp Gate)
- **Phase 6 Ephemeris-Ready (`UTC + JD`):** 187 / 188 (99.5%)
- **D1 Lagna & Houses (`Tiers A+B+C`):** 161 / 188 (85.6%)
- **D2–D30 Vargas (`Tiers A+B`):** 68 / 188 (36.2%)
- **Strict D60 Shashtiamsha (`Tier A` Only):** 21 / 188 (11.2%)
- **Chandra-Only Degraded Subset (`Tier D1`):** 26 / 188
- **Hard Quarantined (`Tier D2`):** 1 / 188

## Timezone Resolution Audit (`AF-03`)
- `IANA_TZDB_VERIFIED`: **145**
- `ADB_AND_IANA_VERIFIED_MATCH`: **30**
- `MERIDIAN_LMT_EXACT`: **9**
- `QUARANTINED_TZ_LABEL_CONFLICT`: **1**
- `HISTORICAL_STATUTE_OVERRIDE`: **1**
- `HISTORICAL_COUNTY_ZONE_OVERRIDE`: **1**
- `HISTORICAL_STATE_DST_OVERRIDE`: **1**
