"""Command-line interface for the Digital Evidence Intake and Chain-of-Custody Register."""

import argparse
from pathlib import Path
import sys
from typing import List, Optional

from .models import VALID_ROLES, EvidenceRegisterError
from .storage import CustodyRegister


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Digital Evidence Intake and Chain-of-Custody Register (Administrative Prototype)"
    )
    parser.add_argument(
        "--data-dir",
        default="data",
        help="Directory holding case_register.json and custody_events.jsonl (default: data)",
    )
    sub = parser.add_subparsers(dest="command")

    p_case = sub.add_parser("register-case", help="Register a new case")
    p_case.add_argument("--case-id", required=True)
    p_case.add_argument("--submitted-by", required=True)
    p_case.add_argument("--description", required=True)
    p_case.add_argument("--received-at", default=None)

    p_ev = sub.add_parser("register-evidence", help="Register an evidence item and compute SHA-256")
    p_ev.add_argument("--evidence-id", required=True)
    p_ev.add_argument("--case-id", required=True)
    p_ev.add_argument("--file", required=True, help="Path to sample evidence file")
    p_ev.add_argument("--original-filename", default=None)

    p_cust = sub.add_parser("record-custody", help="Append a custody transfer event")
    p_cust.add_argument("--evidence-id", required=True)
    p_cust.add_argument("--giver", required=True)
    p_cust.add_argument("--receiver", required=True)
    p_cust.add_argument("--purpose", required=True)
    p_cust.add_argument("--role", default="intake officer", choices=VALID_ROLES)
    p_cust.add_argument("--timestamp", default=None)

    p_sc = sub.add_parser("search-case", help="Search records by case ID")
    p_sc.add_argument("--case-id", required=True)

    p_se = sub.add_parser("search-evidence", help="Search records by evidence ID")
    p_se.add_argument("--evidence-id", required=True)

    p_ver = sub.add_parser("verify-hash", help="Verify current SHA-256 against recorded baseline")
    p_ver.add_argument("--evidence-id", required=True)
    p_ver.add_argument("--file", default=None, help="Optional alternate path to check")

    p_rep = sub.add_parser("report", help="Generate custody report for one evidence item")
    p_rep.add_argument("--evidence-id", required=True)
    p_rep.add_argument("--out", default=None, help="Optional output file path")

    sub.add_parser("interactive", help="Launch interactive menu")
    return parser


def run_interactive(register: CustodyRegister) -> None:
    menu = (
        "\n--- Evidence Intake & Custody Register ---\n"
        "1. Register Case\n"
        "2. Register Evidence Item (computes SHA-256)\n"
        "3. Record Custody Event (append-only)\n"
        "4. Search by Case ID\n"
        "5. Search by Evidence ID\n"
        "6. Verify Evidence SHA-256 Hash\n"
        "7. Generate Custody Report\n"
        "0. Exit\n"
    )
    while True:
        print(menu)
        choice = input("Select option: ").strip()
        try:
            if choice == "0":
                print("Exiting.")
                return
            if choice == "1":
                cid = input("Case ID: ")
                sub_by = input("Submitted by (person/dept): ")
                desc = input("Brief description: ")
                rec = register.register_case(cid, sub_by, desc)
                print(f"Registered case: {rec.case_id} ({rec.received_at})")
            elif choice == "2":
                eid = input("Evidence ID: ")
                cid = input("Case ID: ")
                fpath = Path(input("Sample file path: ").strip())
                item = register.register_evidence(eid, cid, fpath)
                print(
                    f"Registered {item.evidence_id}: size={item.file_size} bytes, "
                    f"sha256={item.recorded_hash}"
                )
            elif choice == "3":
                eid = input("Evidence ID: ")
                giver = input("Giver: ")
                receiver = input("Receiver: ")
                purpose = input("Purpose: ")
                role = input(f"Role ({'/'.join(VALID_ROLES)}) [intake officer]: ").strip() or "intake officer"
                ev = register.record_custody_event(eid, giver, receiver, purpose, recorded_by_role=role)
                print(f"Appended custody event #{ev.sequence_no} at {ev.timestamp}")
            elif choice == "4":
                res = register.search_by_case_id(input("Case ID: "))
                print(f"Case: {res['case']}")
                print(f"Evidence items ({len(res['evidence_items'])}):")
                for item in res["evidence_items"]:
                    print(f"  - {item.evidence_id}: {item.original_filename} ({item.recorded_hash[:16]}...)")
                print(f"Custody events: {len(res['custody_events'])}")
            elif choice == "5":
                res = register.search_by_evidence_id(input("Evidence ID: "))
                print(f"Evidence: {res['evidence_item']}")
                for ev in res["custody_events"]:
                    print(f"  #{ev.sequence_no} {ev.timestamp}: {ev.giver} -> {ev.receiver} ({ev.purpose})")
            elif choice == "6":
                res = register.verify_evidence_hash(input("Evidence ID: "))
                status = "MATCH" if res["matches"] else "MISMATCH"
                print(f"Verification: {status}")
                print(f"  Recorded: {res['recorded_hash']}")
                print(f"  Current : {res['current_hash']}")
                print(f"  Note    : {res['note']}")
            elif choice == "7":
                eid = input("Evidence ID: ")
                out = input("Output report path (leave blank for stdout only): ").strip() or None
                print(register.generate_custody_report(eid, Path(out) if out else None))
            else:
                print("Invalid choice. Please select 0-7.")
        except EvidenceRegisterError as exc:
            print(f"[ERROR] {exc}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        register = CustodyRegister(Path(args.data_dir))
        if args.command in (None, "interactive"):
            run_interactive(register)
            return 0
        if args.command == "register-case":
            rec = register.register_case(
                args.case_id, args.submitted_by, args.description, args.received_at
            )
            print(f"Registered case {rec.case_id} (received_at={rec.received_at})")
        elif args.command == "register-evidence":
            item = register.register_evidence(
                args.evidence_id, args.case_id, Path(args.file), args.original_filename
            )
            print(
                f"Registered evidence {item.evidence_id} | size={item.file_size} | sha256={item.recorded_hash}"
            )
        elif args.command == "record-custody":
            ev = register.record_custody_event(
                args.evidence_id,
                args.giver,
                args.receiver,
                args.purpose,
                args.timestamp,
                args.role,
            )
            print(f"Appended custody event #{ev.sequence_no} for {ev.evidence_id}")
        elif args.command == "search-case":
            res = register.search_by_case_id(args.case_id)
            print(f"Case {res['case'].case_id}: {res['case'].description}")
            for item in res["evidence_items"]:
                print(f"  Evidence {item.evidence_id}: {item.original_filename} | {item.recorded_hash}")
            for ev in res["custody_events"]:
                print(f"  Custody #{ev.sequence_no}: {ev.giver} -> {ev.receiver} ({ev.purpose})")
        elif args.command == "search-evidence":
            res = register.search_by_evidence_id(args.evidence_id)
            item = res["evidence_item"]
            print(f"Evidence {item.evidence_id} (Case {item.case_id}): {item.original_filename}")
            print(f"  SHA-256: {item.recorded_hash} | Size: {item.file_size} bytes")
            for ev in res["custody_events"]:
                print(f"  Custody #{ev.sequence_no}: {ev.timestamp} | {ev.giver} -> {ev.receiver} | {ev.purpose}")
        elif args.command == "verify-hash":
            res = register.verify_evidence_hash(
                args.evidence_id, Path(args.file) if args.file else None
            )
            print("MATCH" if res["matches"] else "MISMATCH")
            print(f"Recorded: {res['recorded_hash']}")
            print(f"Current : {res['current_hash']}")
            print(f"Note    : {res['note']}")
            return 0 if res["matches"] else 2
        elif args.command == "report":
            text = register.generate_custody_report(
                args.evidence_id, Path(args.out) if args.out else None
            )
            print(text)
    except EvidenceRegisterError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
