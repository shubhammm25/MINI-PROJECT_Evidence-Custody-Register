# Case Study 03: Digital Evidence Intake and Chain-of-Custody Register

**Student:** Shubham Sukhadare | **Roll No:** 150097926053  
**Scope Notice:** This project is an **administrative prototype** built with Python's standard library (`hashlib`, `json`, `pathlib`, `argparse`, `unittest`). It is **not** a forensic acquisition tool and **not** a substitute for validated forensic procedures or legal chain-of-custody controls.

---

## Project Structure

```text
evidence_custody_register/
├── main.py                              # CLI entry point
├── demo_and_seed.py                     # Seeds sample cases, custody events, and custody report
├── evidence_register/
│   ├── __init__.py
│   ├── models.py                        # CaseRecord, EvidenceItem, CustodyEvent, domain exceptions
│   ├── hashing.py                       # SHA-256 hashing (hashlib.file_digest / chunked fallback)
│   ├── storage.py                       # JSON register, append-only JSONL custody log, search, reports
│   └── cli.py                           # Subcommands and interactive menu
├── sample_evidence/                     # Synthetic sample evidence files
│   ├── usb_export_summary.txt
│   ├── router_sys_snapshot.log
│   └── browser_history_sample.csv
├── data/                                # Generated case register & append-only custody log
│   ├── case_register.json
│   └── custody_events.jsonl
├── reports/                             # Generated custody report
│   └── custody_report_EV-2026-001.txt
├── tests/
│   └── test_custody_register.py         # Unit tests (missing/changed files, permissions, append-only)
└── docs/
    ├── AI_Verification_Log.md           # Verification of every fictional lab memo claim
    └── Viva_Study_Guide.md              # Direct answers to all 6 viva prompts
```

---

## Quick Start

### 1. Run Automated Tests
```bash
python3 -m unittest discover -s tests -v
```

### 2. Seed Sample Data & Generate Custody Report
```bash
python3 demo_and_seed.py
```

### 3. Use the CLI
```bash
# Interactive menu
python3 main.py interactive

# Search by case ID or evidence ID
python3 main.py search-case --case-id CASE-2026-001
python3 main.py search-evidence --evidence-id EV-2026-001

# Verify current file integrity against intake SHA-256
python3 main.py verify-hash --evidence-id EV-2026-001

# Generate a custody report
python3 main.py report --evidence-id EV-2026-001 --out reports/custody_report_EV-2026-001.txt
```

---

## What a Cryptographic Hash Can and Cannot Establish

- **What it CAN establish:** A cryptographic hash (such as SHA-256) produces a deterministic 256-bit fingerprint of exact byte contents. Comparing a freshly computed digest against a previously recorded digest helps detect whether even a single bit of the file has changed since intake.
- **What it CANNOT establish:**
  - **Identity:** It does not prove *who* handled, copied, or submitted a device or file.
  - **Lawful collection & provenance:** It does not prove authority, warrant scope, consent, or whether the acquisition tool used a write-blocker or validated imaging process.
  - **Legal admissibility:** Admissibility is determined by legal rules of evidence, witness testimony, and documented chain of custody—not by a matching hash or software function alone.

---

## Why Timestamps, Access Control, Backups, and Validated Procedures Matter in a Real Lab

1. **Reliable Timestamps (Synchronized UTC / NTP):** Establish an unambiguous chronological sequence of intake, transfers, and analysis without timezone ambiguity or clock skew.
2. **Access Control (Role Separation & Least Privilege):** Prevents unauthorized users from reading sensitive evidence, altering registers, or forging custody entries; separates duties across intake officers, examiners, and lab supervisors.
3. **Backups & Tamper-Evident Storage:** Protects registers and logs from accidental loss, hardware failure, or silent alteration (in a real lab, append-only logs are backed up off-host or to WORM/immutable storage).
4. **Validated Procedures & Tooling:** Ensures acquisition tools (write-blockers, imaging software) and handling SOPs are tested, repeatable, and peer-reviewed so results hold up under audit or court scrutiny.
