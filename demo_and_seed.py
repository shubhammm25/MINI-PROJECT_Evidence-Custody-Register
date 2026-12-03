"""Seeds sample case register, append-only custody log, and sample custody report."""

from pathlib import Path
import shutil

from evidence_register import CustodyRegister


def main() -> None:
    root = Path(__file__).resolve().parent
    data_dir = root / "data"
    reports_dir = root / "reports"
    sample_dir = root / "sample_evidence"

    # Reset demo output directories cleanly before generating deliverables
    if data_dir.exists():
        shutil.rmtree(data_dir)
    if reports_dir.exists():
        shutil.rmtree(reports_dir)

    reg = CustodyRegister(data_dir)

    # 1. Register cases (Intake Officer)
    reg.register_case(
        case_id="CASE-2026-001",
        submitted_by="Internal Audit Department (R. Sharma)",
        description="Workstation USB export and router log review (synthetic lab sample).",
        received_at="2026-11-28T09:00:00+00:00",
    )
    reg.register_case(
        case_id="CASE-2026-002",
        submitted_by="IT Security Operations (A. Kulkarni)",
        description="Browser history export from test kiosk (synthetic lab sample).",
        received_at="2026-11-28T09:30:00+00:00",
    )

    # 2. Register evidence items with SHA-256 digests
    ev1 = reg.register_evidence(
        evidence_id="EV-2026-001",
        case_id="CASE-2026-001",
        sample_file=sample_dir / "usb_export_summary.txt",
        registered_at="2026-11-28T09:05:00+00:00",
    )
    ev2 = reg.register_evidence(
        evidence_id="EV-2026-002",
        case_id="CASE-2026-001",
        sample_file=sample_dir / "router_sys_snapshot.log",
        registered_at="2026-11-28T09:08:00+00:00",
    )
    ev3 = reg.register_evidence(
        evidence_id="EV-2026-003",
        case_id="CASE-2026-002",
        sample_file=sample_dir / "browser_history_sample.csv",
        registered_at="2026-11-28T09:35:00+00:00",
    )

    # 3. Append-only custody transfers across all three user roles
    reg.record_custody_event(
        evidence_id="EV-2026-001",
        giver="R. Sharma (Submitter)",
        receiver="Shubham Sukhadare (Intake Officer)",
        purpose="Initial intake logging and SHA-256 baseline calculation",
        timestamp="2026-11-28T09:06:00+00:00",
        recorded_by_role="intake officer",
    )
    reg.record_custody_event(
        evidence_id="EV-2026-001",
        giver="Shubham Sukhadare (Intake Officer)",
        receiver="M. Deshmukh (Examiner)",
        purpose="Transfer to examination workstation for file-listing review",
        timestamp="2026-11-28T10:15:00+00:00",
        recorded_by_role="examiner",
    )
    reg.record_custody_event(
        evidence_id="EV-2026-001",
        giver="M. Deshmukh (Examiner)",
        receiver="Dr. S. Nair (Lab Supervisor)",
        purpose="Quality assurance review and return to evidence vault",
        timestamp="2026-11-28T14:20:00+00:00",
        recorded_by_role="lab supervisor",
    )
    reg.record_custody_event(
        evidence_id="EV-2026-002",
        giver="R. Sharma (Submitter)",
        receiver="Shubham Sukhadare (Intake Officer)",
        purpose="Initial intake logging of router snapshot",
        timestamp="2026-11-28T09:09:00+00:00",
        recorded_by_role="intake officer",
    )
    reg.record_custody_event(
        evidence_id="EV-2026-003",
        giver="A. Kulkarni (Submitter)",
        receiver="Shubham Sukhadare (Intake Officer)",
        purpose="Initial intake logging of browser history CSV",
        timestamp="2026-11-28T09:36:00+00:00",
        recorded_by_role="intake officer",
    )

    # 4. Generate custody report for EV-2026-001
    report_path = reports_dir / "custody_report_EV-2026-001.txt"
    report_text = reg.generate_custody_report("EV-2026-001", output_path=report_path)
    print(f"Seeded {ev1.evidence_id}, {ev2.evidence_id}, {ev3.evidence_id}")
    print(f"Generated report at: {report_path}")
    print(report_text)


if __name__ == "__main__":
    main()
