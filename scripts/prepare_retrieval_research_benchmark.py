"""Create the frozen, deterministic 100-document ForensIQ benchmark v1.0.

Reuses verbatim evidence records from the existing manually authored
``ForensIQ_Retrieval_Test_Corpus/case_014`` for Case 01 (CASE-2027-014) and
constructs nine additional distinct synthetic digital forensic cases
(Cases 02-10) so each of the 10 cases has exactly 10 documents across
10 forensic evidence categories (100 documents total, no verbatim boilerplate
collision across cases).

Splits development (Cases 01-05, 25 queries) and held-out test
(Cases 06-10, 25 queries) strictly by underlying case/evidence scenario.
Graded relevance judgments (0-3) are emitted with ``human_approved: false``
so an independent human reviewer must inspect and approve them before
running the held-out test split.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.retrieval.lexical import CHUNKING_VERSION, DEFAULT_CHUNK_CHARS, _chunk_ranges

OUT = ROOT / "research" / "retrieval_evaluation"
MANUAL_CORPUS_DIR = (
    ROOT
    / "data"
    / "incoming"
    / "folder_04ad7f9d4c6844949714ebe24af38f31"
    / "ForensIQ_Retrieval_Test_Corpus"
    / "ForensIQ_Retrieval_Test_Corpus"
    / "case_014"
)
VERSION = "1.0"
DATASET_ID = "forensiq-research-synthetic-v1.0"


def _read_manual(name: str) -> str:
    path = MANUAL_CORPUS_DIR / name
    return path.read_text(encoding="utf-8").strip()


def _build_case_01() -> list[dict]:
    """Case 01 (CASE-2027-014) reuses the existing manual corpus verbatim."""
    case_id = "bench-v1-case-01"
    case_label = "CASE-2027-014"
    joel_text = _read_manual("witness_statement_joel.txt")
    # Preserve Joel Mathew's exact conflicting west-stairwell recollection in
    # Malayalam and Manglish supplementary statements while keeping the 8 core
    # case_014 files verbatim.
    specs = [
        ("incident_report", "en", _read_manual("incident_report.txt"), "reused_manual_corpus", "case_014/incident_report.txt", "2027-01-01T20:15:00+05:30"),
        ("witness_statement", "en", _read_manual("witness_statement_mira.txt"), "reused_manual_corpus", "case_014/witness_statement_mira.txt", "2027-01-02T09:20:00+05:30"),
        ("cctv_summary", "en", _read_manual("cctv_summary_ev002.md"), "reused_manual_corpus", "case_014/cctv_summary_ev002.md", "2027-01-01T19:27:00+05:30"),
        ("access_control", "en", _read_manual("access_control_ev001.csv"), "reused_manual_corpus", "case_014/access_control_ev001.csv", "2027-01-01T19:16:42+05:30"),
        ("device_examination", "en", _read_manual("device_examination_ev004.txt"), "reused_manual_corpus", "case_014/device_examination_ev004.txt", "2027-01-02T00:00:00+05:30"),
        ("chain_of_custody", "en", _read_manual("chain_of_custody.csv"), "reused_manual_corpus", "case_014/chain_of_custody.csv", "2027-01-02T09:50:00+05:30"),
        ("server_access_log", "en", _read_manual("server_access_ev005.log"), "reused_manual_corpus", "case_014/server_access_ev005.log", "2027-01-01T19:58:44+05:30"),
        ("analyst_note", "en", _read_manual("analyst_note_duplicate.md"), "reused_manual_corpus", "case_014/analyst_note_duplicate.md", "2027-01-02T00:00:00+05:30"),
        (
            "multilingual_statement",
            "ml",
            (
                "മൊഴി സംഗ്രഹം (CASE-2027-014 — സാക്ഷി ജോയൽ മാത്യു): 2027-01-01 രാത്രി 19:40 ഓടെ "
                "പട്രോളിംഗിനിടെ കിഴക്കൻ കോണിപ്പടിയിലല്ല, പടിഞ്ഞാറൻ കോണിപ്പടിയുടെ സമീപത്ത് ഒരു നീല ബാക്ക്പാക്ക് "
                "കണ്ടു. കൈകൊണ്ട് എഴുതിയ ഷിഫ്റ്റ് കുറിപ്പിൽ സമയം 19:40 എന്നാണ്; അത് അൽപ്പം വൈകി രേഖപ്പെടുത്തിയതാകാം. "
                "ആരാണ് ബാഗ് അവിടെ വെച്ചതെന്ന് കണ്ടില്ല. റൂം B-12 അടച്ചിരുന്നു. "
                "സൂചന: NB-LT-044 ലാപ്‌ടോപ്പ് കാണാതായ സംഭവവുമായി ബന്ധപ്പെട്ട വൈരുദ്ധ്യമുള്ള സ്ഥല/സമയ വിവരണം."
            ),
            "derived_from_manual_corpus",
            "case_014/witness_statement_joel.txt",
            "2027-01-02T10:05:00+05:30",
        ),
        (
            "manglish_statement",
            "manglish",
            (
                f"CASE-2027-014 supplementary note (Manglish): Joel Mathew paranju — ente patrol note-il "
                f"blue backpack west stairwell aduthu aanu kandathu, east stairwell-il alla. Time 19:40 "
                f"ennu ezhuthi, pakshe late aayi enter cheythathayirikkam. Room B-12 closed aayirunnu. "
                f"Aaru bag vechu ennu njan kandilla. Original English witness ref: 10:05 on 2027-01-02. "
                f"Checksum note: laptop NB-LT-044 absent."
            ),
            "derived_from_manual_corpus",
            "case_014/witness_statement_joel.txt",
            "2027-01-02T10:05:00+05:30",
        ),
    ]
    assert "west stairwell" in joel_text.lower()
    return [
        {
            "case_id": case_id,
            "case_label": case_label,
            "split": "development",
            "category": cat,
            "language": lang,
            "text": text,
            "source_origin": origin,
            "manual_source_ref": ref,
            "event_timestamp": ts,
        }
        for cat, lang, text, origin, ref, ts in specs
    ]


def _make_structured_case(cfg: dict) -> list[dict]:
    """Generate 10 distinct, domain-authentic forensic records for one case."""
    cid = cfg["case_id"]
    clab = cfg["case_label"]
    split = cfg["split"]
    d = cfg["date"]
    specs = [
        ("incident_report", "en", cfg["incident"], cfg["t_incident"]),
        ("witness_statement", "en", cfg["witness"], cfg["t_witness"]),
        ("cctv_summary", "en", cfg["cctv"], cfg["t_cctv"]),
        ("access_control", "en", cfg["access"], cfg["t_access"]),
        ("device_examination", "en", cfg["device"], cfg["t_device"]),
        ("chain_of_custody", "en", cfg["custody"], cfg["t_custody"]),
        ("server_access_log", "en", cfg["server"], cfg["t_server"]),
        ("analyst_note", "en", cfg["analyst"], cfg["t_analyst"]),
        ("multilingual_statement", "ml", cfg["ml"], cfg["t_ml"]),
        ("manglish_statement", "manglish", cfg["manglish"], cfg["t_manglish"]),
    ]
    return [
        {
            "case_id": cid,
            "case_label": clab,
            "split": split,
            "category": cat,
            "language": lang,
            "text": text.strip(),
            "source_origin": "synthetic_v1_generated",
            "manual_source_ref": None,
            "event_timestamp": f"{d}T{ts}+05:30",
        }
        for cat, lang, text, ts in specs
    ]


def _other_case_configs() -> list[dict]:
    return [
        # --- CASE 02 (development) — Pharmacy controlled-stock cabinet tampering (Thrissur)
        {
            "case_id": "bench-v1-case-02",
            "case_label": "CASE-2027-102",
            "split": "development",
            "date": "2027-01-05",
            "t_incident": "22:15:00",
            "t_witness": "21:30:00",
            "t_cctv": "21:42:00",
            "t_access": "21:40:18",
            "t_device": "23:10:00",
            "t_custody": "23:45:00",
            "t_server": "21:44:09",
            "t_analyst": "23:55:00",
            "t_ml": "21:50:00",
            "t_manglish": "21:55:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-102 (Thrissur Community Pharmacy)\n"
                "Missing item: sealed sedative vial tray TR-409 from locked dispensary cabinet C-2. "
                "Night pharmacist discovered the acrylic latch forced open at 22:15 on 2027-01-05. "
                "Last intact stock count was logged at 20:00 by duty clerk Kavya Menon."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-102\n"
                "Witness: Kavya Menon (dispensing clerk), recorded 2027-01-06 08:40.\n"
                "I locked cabinet C-2 before stepping out to the front counter at 21:30. "
                "No delivery courier entered the back dispensary during my shift. I recall seeing a green "
                "tool pouch beside the sink around 21:35, though I did not touch it."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-102 | Camera: CAM-PH-03\n"
                "Review window: 2027-01-05 21:15–22:20 (+05:30). Reviewer: Analyst S. Pillai.\n"
                "At 21:42, overhead fluorescent glare obscures the dispensary doorway. A silhouette wearing "
                "a dark rain jacket moves from the rear corridor toward cabinet C-2. Facial detail is unusable."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-01-05T20:01:12+05:30,PH-DISP,CR-209,ENTRY,GRANTED,keypad-P2\n"
                "2027-01-05T21:40:18+05:30,PH-BACK,CR-214,ENTRY,GRANTED,keypad-P2\n"
                "2027-01-05T21:43:05+05:30,PH-DISP,CR-214,ENTRY,DENIED,keypad-P2\n"
                "2027-01-05T21:47:51+05:30,PH-BACK,CR-214,EXIT,GRANTED,keypad-P2"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-102\n"
                "Device: handheld barcode scanner BC-884, asset tag PH-BC-884.\n"
                "Firmware clock drifted 6 minutes fast compared to NTP. Last scan recorded tray TR-409 "
                "at 20:06 local (clock-adjusted 20:00). SHA-256 of exported scan CSV:\n"
                "2f8a1c9e4b7d0e6a3c5f8b1d9e2a4c6f0b8d1e3a5c7f9b2d4e6a8c0f1b3d5e7a"
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "PH-EV-01,Keypad controller dump,2027-01-05 23:20,A Varghese,intact,Exported via read-only USB\n"
                "PH-EV-02,Swab of cabinet C-2 latch,2027-01-05 23:35,N Jose,intact,Labelled and sealed\n"
                "PH-EV-03,Barcode scanner BC-884,2027-01-05 23:45,A Varghese,tamper_band_creased,Crease photographed before intake"
            ),
            "server": (
                "# Pharmacy inventory terminal log — CASE-2027-102 | Host: PHARM-POS-02\n"
                "2027-01-05 21:28:11 INFO user=kmenon action=shift_lock result=ok\n"
                "2027-01-05 21:44:09 WARN user=maint02 action=stock_override result=denied src=10.8.2.19\n"
                "2027-01-05 21:46:?? ERR corupt_byte_seq; partial record retained\n"
                "2027-01-05 22:16:02 INFO user=rpaul action=incident_flag item=TR-409"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-102 (near-duplicate check)\n"
                "Controlled tray TR-409 reported missing from cabinet C-2 at 22:15 on 2027-01-05. "
                "This summary mirrors the incident report for triage and is not independent corroboration. "
                "Note unresolved clock skew (+6 min) on scanner BC-884."
            ),
            "ml": (
                "മൊഴി (CASE-2027-102 — തൃശ്ശൂർ ഫാർമസി): രാത്രി 21:50 ഓടെ പിൻവാതിൽ വഴി ഒരു മരുന്ന് വിതരണക്കാരൻ "
                "അകത്തേക്ക് കയറിയതായി സെക്യൂരിറ്റി ജീവനക്കാരൻ അരുൺ കുമാർ പറഞ്ഞു. എന്നാൽ കാവ്യ മേനോൻ "
                "ആരും അകത്തേക്ക് വന്നില്ലെന്നാണ് മൊഴി നൽകിയത്. പച്ച ടൂൾ ബാഗ് കാണപ്പെട്ടത് സംശയാസ്പദമാണ്."
            ),
            "manglish": (
                "CASE-2027-102 Manglish note: security guard arun paranju night 21:50-nu back door vazhi "
                "delivery aalu keri ennu. pakshe kavya paranju aarum vannilla. cabinet C-2 seal crease "
                "undakkiya tray TR-409 miss aayi. ente shift register-il green pouch kandu."
            ),
        },
        # --- CASE 03 (development) — Payroll server unauthorized export (Kochi)
        {
            "case_id": "bench-v1-case-03",
            "case_label": "CASE-2027-103",
            "split": "development",
            "date": "2027-01-09",
            "t_incident": "07:45:00",
            "t_witness": "08:50:00",
            "t_cctv": "00:38:00",
            "t_access": "00:34:22",
            "t_device": "10:15:00",
            "t_custody": "11:00:00",
            "t_server": "00:41:17",
            "t_analyst": "12:10:00",
            "t_ml": "09:15:00",
            "t_manglish": "09:30:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-103 (Kochi Infopark Payroll Office)\n"
                "An automated DLP alert flagged a 480 MB archive (payroll_q4_2026.tar.gz) copied to "
                "removable flash drive USB-17 from finance workstation WS-ACC-09 on 2027-01-09 at 00:41. "
                "No scheduled overnight batch export was authorized."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-103\n"
                "Witness: Deepak Menon (payroll lead), recorded 2027-01-09 08:50.\n"
                "I shut down WS-ACC-09 at 18:30 on 2027-01-08 and kept USB-17 in my top drawer. "
                "When I opened the office at 07:35 the next morning, the drawer key was missing and the "
                "workstation fan was still running."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-103 | Camera: CAM-FIN-01\n"
                "Interval: 2027-01-09 00:20–01:05. Reviewer: Analyst R. Devi.\n"
                "At 00:38 a person wearing a grey hoodie passes the glass partition carrying a small black "
                "drive case. No motion frames were captured inside the cubicle due to the blind angle."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-01-08T18:32:10+05:30,FIN-DOOR,CR-305,EXIT,GRANTED,ctrl-kochi-1\n"
                "2027-01-09T00:34:22+05:30,FIN-DOOR,CR-318,ENTRY,GRANTED,ctrl-kochi-1\n"
                "2027-01-09T00:52:49+05:30,FIN-DOOR,CR-318,EXIT,GRANTED,ctrl-kochi-1"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-103\n"
                "Workstation WS-ACC-09 and seized companion phone IMEI 356789012345103.\n"
                "Windows USBSTOR registry lists vendor serial USB-17-99A4 mounted between 00:39:05 and "
                "00:46:12. The archive payroll_q4_2026.tar.gz was deleted from Desktop after copy. "
                "Note: physical USB-17 media has not yet been recovered."
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "KC-EV-01,Bit-stream image of WS-ACC-09 NVMe,2027-01-09 10:30,V Kurian,intact,Write-blocker WB-04 used\n"
                "KC-EV-02,DLP export alert packet,2027-01-09 10:45,V Kurian,intact,Verified JSON checksum\n"
                "KC-EV-03,Seized phone IMEI 356789012345103,2027-01-09 11:00,M Nair,intact,Placed in Faraday bag FB-12"
            ),
            "server": (
                "# Payroll file server log — CASE-2027-103 | Host: KOCHI-PAY-01\n"
                "2027-01-09 00:36:04 INFO user=dmenon action=smb_login src=10.14.8.52 result=success\n"
                "2027-01-09 00:41:17 WARN user=dmenon action=bulk_read bytes=503316480 path=/payroll/q4\n"
                "2027-01-09 00:45:03 ERROR user=dmenon action=pwd_reset result=failed reason=mfa_timeout\n"
                "2027-01-09 00:47:?? INFO truncated_syslog_frame"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-103\n"
                "Credential CR-318 opened FIN-DOOR at 00:34:22, while the SMB session authenticated as "
                "dmenon from 10.14.8.52. Do not assume badge owner equals keyboard operator. "
                "USB-17 remains unrecovered; flag pending subpoena."
            ),
            "ml": (
                "അനുബന്ധ മൊഴി (CASE-2027-103 — കൊച്ചി): അർദ്ധരാത്രി 12:35-ന് ശേഷം ഓഫീസിന്റെ വാതിൽ "
                "തുറന്നിട്ട നിലയിൽ കണ്ടതായി ക്ലീനിംഗ് ജീവനക്കാരൻ സന്തോഷ് പറഞ്ഞു. പക്ഷേ ഡീപക് മേനോൻ "
                "6:30-ന് വാതിൽ പൂട്ടിയാണ് പോയതെന്ന് പറയുന്നു. പേറോൾ ഫയൽ USB-17-ൽ പകർത്തിയെന്ന് DLP മുന്നറിയിപ്പ്."
            ),
            "manglish": (
                "CASE-2027-103 chat excerpt (Manglish): kochi office-il midnight 00:40-nu computer fan "
                "odunnathu kettirunnu. payroll file usb-17-il copy cheythu ennu alert vannu. drawer key "
                "evide aanu ennu deepak-nu ariyilla."
            ),
        },
        # --- CASE 04 (development) — University exam paper leak investigation (Kozhikode)
        {
            "case_id": "bench-v1-case-04",
            "case_label": "CASE-2027-104",
            "split": "development",
            "date": "2027-01-14",
            "t_incident": "09:10:00",
            "t_witness": "10:00:00",
            "t_cctv": "06:18:00",
            "t_access": "06:14:55",
            "t_device": "11:40:00",
            "t_custody": "12:15:00",
            "t_server": "06:21:08",
            "t_analyst": "13:00:00",
            "t_ml": "10:30:00",
            "t_manglish": "10:45:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-104 (Kozhikode Engineering College Exam Cell)\n"
                "Sealed external drive HDD-EX-04 containing encrypted semester question papers was found "
                "outside its safe with a broken wax seal at 09:10 on 2027-01-14. A partial draft PDF "
                "circulated in a messaging group before the 09:30 exam start."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-104\n"
                "Witness: Dr. Priya Krishnan (exam superintendent), recorded 2027-01-14 10:00.\n"
                "The print room safe was locked at 20:00 on 2027-01-13 with both keys in custody. "
                "I arrived at 08:45 and noticed copier tray 2 still warm with leftover toner smudges."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-104 | Camera: CAM-EXAM-02\n"
                "Window: 2027-01-14 06:00–07:00. Reviewer: Analyst T. Mathew.\n"
                "At 06:18 a person approaches the print room door holding a lanyard badge and leaves at "
                "06:29 carrying a manila envelope. Camera frame rate dropped to 1 fps during power flicker."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-01-13T20:02:14+05:30,EXAM-PRINT,CR-401,EXIT,GRANTED,exam-ctrl\n"
                "2027-01-14T06:14:55+05:30,EXAM-PRINT,CR-404,ENTRY,GRANTED,exam-ctrl\n"
                "2027-01-14T06:29:11+05:30,EXAM-PRINT,CR-404,EXIT,GRANTED,exam-ctrl"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-104\n"
                "Encrypted external drive HDD-EX-04 (label reads HDD-EX-O4 on smudged thermal sticker).\n"
                "SMART power-on count incremented by 1 since 2027-01-13 inventory. Copier spooler retained "
                "a 14-page monochrome job queued at 06:21:08. Hostname discrepancy: PRINT-SRV-04 vs PRINT-SRV-O4."
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "KZ-EV-01,External drive HDD-EX-04,2027-01-14 11:55,S Joseph,damaged,Wax tamper seal SEAL-EX-04 cracked before seizure\n"
                "KZ-EV-02,Copier spool cache export,2027-01-14 12:05,S Joseph,intact,SHA-256 recorded on intake\n"
                "KZ-EV-03,Access controller CSV log,2027-01-14 12:15,R Das,intact,Read-only copy"
            ),
            "server": (
                "# Exam print server log — CASE-2027-104 | Host: PRINT-SRV-04\n"
                "2027-01-14 06:19:41 INFO user=exam_ops action=unlock_spooler\n"
                "2027-01-14 06:21:08 INFO user=exam_ops action=print_job pages=14 job=QP-SEM6\n"
                "2027-01-14 06:24:19 WARN user=unknown action=usb_mount result=blocked\n"
                "2027-01-14 06:28:?? ERROR malformed_counter_reset"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-104\n"
                "Thermal label shows O/0 visual confusion on HDD-EX-04. Spool job QP-SEM6 (14 pages) "
                "corresponds chronologically to the 06:14–06:29 badge entry. Do not cite unverified social "
                "media screenshots without original message headers."
            ),
            "ml": (
                "മൊഴി (CASE-2027-104 — കോഴിക്കോട്): പരീക്ഷാ പ്രിന്റ് റൂമിലെ ഫോട്ടോകോപ്പി മെഷീൻ രാവിലെ "
                "6:20-ന് പ്രവർത്തിച്ചതിന്റെ ശബ്ദം കേട്ടതായി ഹോസ്റ്റൽ വാച്ചർ രാജേഷ് പറഞ്ഞു. പക്ഷേ "
                "കോളേജ് അറ്റൻഡർ പ്രദീപ് 8:30 വരെയും ആരും പ്രിന്റ് റൂമിലേക്ക് പോയിട്ടില്ലെന്നാണ് പറഞ്ഞത്."
            ),
            "manglish": (
                "CASE-2027-104 Manglish note: exam cell print room-il morning 06:20-nu copier sound "
                "kettu ennu watcher rajesh paranju. SEAL-EX-04 broken aayirunnu; paper leak msg group-il "
                "vannathu 09:00-nu munne aanu."
            ),
        },
        # --- CASE 05 (development) — Warehouse courier parcel switch (Alappuzha)
        {
            "case_id": "bench-v1-case-05",
            "case_label": "CASE-2027-105",
            "split": "development",
            "date": "2027-01-18",
            "t_incident": "16:40:00",
            "t_witness": "17:10:00",
            "t_cctv": "15:12:00",
            "t_access": "15:09:44",
            "t_device": "18:05:00",
            "t_custody": "18:30:00",
            "t_server": "15:16:33",
            "t_analyst": "19:00:00",
            "t_ml": "17:25:00",
            "t_manglish": "17:40:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-105 (Alappuzha Medical Depot)\n"
                "Outbound crate intended to hold portable diagnostic scanner MED-SC-55 arrived at the "
                "district clinic containing weighted scrap tiles. Tamper seal SEAL-WH-505 was intact on "
                "outer cardboard, indicating possible swap at loading bay BAY-03 on 2027-01-18."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-105\n"
                "Witness: Harish Babu (dispatch supervisor), recorded 2027-01-18 17:10.\n"
                "I verified scanner MED-SC-55 inside the foam box at 14:40 and applied tape. "
                "Van KL-04-T-8821 reversed into BAY-03 around 15:05, earlier than its scheduled 15:45 slot."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-105 | Camera: CAM-BAY-03\n"
                "Interval: 2027-01-18 14:55–15:35. Reviewer: Analyst P. George.\n"
                "At 15:12 a white delivery van blocks the bay sightline. Loading takes 9 minutes. "
                "License plate KL-04-T-8821 is partially obscured by dust and glare."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-01-18T14:41:02+05:30,BAY-03,CR-501,EXIT,GRANTED,dock-ctrl\n"
                "2027-01-18T15:09:44+05:30,BAY-03,CR-522,ENTRY,GRANTED,dock-ctrl\n"
                "2027-01-18T15:21:08+05:30,BAY-03,CR-522,EXIT,GRANTED,dock-ctrl"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-105\n"
                "Weigh-scale terminal WS-DOCK-3 log shows parcel gross weight 4.2 kg at 14:42 and "
                "re-weighed manifest label 6.9 kg at 15:16:33. Scanner MED-SC-55 factory weight is 2.8 kg "
                "without packaging. Seal printer memory retains duplicate print job for SEAL-WH-505."
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "AL-EV-01,Returned crate and scrap tiles,2027-01-18 18:10,J Thomas,intact,Photographed before opening\n"
                "AL-EV-02,Outer seal SEAL-WH-505 tape strip,2027-01-18 18:20,J Thomas,intact,Retained in glassine envelope\n"
                "AL-EV-03,Weigh-scale CSV export,2027-01-18 18:30,R Nair,intact,Baseline SHA-256 captured"
            ),
            "server": (
                "# Depot WMS server log — CASE-2027-105 | Host: ALP-WMS-01\n"
                "2027-01-18 14:42:15 INFO user=hbabu action=label_print id=SEAL-WH-505 weight_kg=4.2\n"
                "2027-01-18 15:16:33 WARN user=dock_temp action=reprint id=SEAL-WH-505 weight_kg=6.9\n"
                "2027-01-18 15:19:01 INFO user=dock_temp action=manifest_close bay=BAY-03\n"
                "2027-01-18 15:20:?? ERR wms_sync_timeout"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-105\n"
                "Duplicate reprint of SEAL-WH-505 explains how the outer cardboard appeared intact despite "
                "content substitution. Gross weight jumped from 4.2 kg to 6.9 kg in 34 minutes."
            ),
            "ml": (
                "മൊഴി (CASE-2027-105 — ആലപ്പുഴ): വാൻ KL-04-T-8821 മൂന്നു മണിക്ക് ശേഷം ബേ-03-ലേക്ക് "
                "വന്നതായി ഡ്രൈവർ സുനിൽ പറയുന്നു. എന്നാൽ ഹരീഷ് ബാബു 15:05-നാണ് വാൻ എത്തിയതെന്ന് "
                "പറയുന്നു. സ്കാനർ MED-SC-55-ന് പകരം കല്ലുകളാണ് പെട്ടിയിൽ ലഭിച്ചത്."
            ),
            "manglish": (
                "CASE-2027-105 Manglish note: driver sunil paranju van KL-04-T-8821 15:30-nu aanu bay-03-il "
                "vannathu. pakshe dock record 15:09 kaanikkunnu. weight 4.2 kg ninnu 6.9 kg aayi maari; "
                "seal SEAL-WH-505 duplicate print cheythittundu."
            ),
        },
        # --- CASE 06 (test / HELD-OUT) — Hospital records room tablet theft (Kollam)
        {
            "case_id": "bench-v1-case-06",
            "case_label": "CASE-2027-106",
            "split": "test",
            "date": "2027-01-22",
            "t_incident": "06:30:00",
            "t_witness": "07:15:00",
            "t_cctv": "02:14:00",
            "t_access": "02:11:37",
            "t_device": "09:00:00",
            "t_custody": "09:40:00",
            "t_server": "02:19:52",
            "t_analyst": "10:20:00",
            "t_ml": "07:45:00",
            "t_manglish": "08:00:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-106 (Kollam District Hospital)\n"
                "Encrypted clinical triage tablet TAB-HOSP-62 disappeared from records room MED-REC-2 "
                "overnight between 23:00 on 2027-01-21 and 06:30 on 2027-01-22. The charging dock cable "
                "remained coiled inside the wall alcove."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-106\n"
                "Witness: Nurse Latha Varma, recorded 2027-01-22 07:15.\n"
                "I docked TAB-HOSP-62 at 22:55 and double-checked the green charge LED. I did not hear "
                "anyone enter MED-REC-2 during the quiet period before 03:00."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-106 | Camera: CAM-REC-06\n"
                "Review window: 2027-01-22 02:00–02:45. Reviewer: Analyst A. Roy.\n"
                "At 02:14 a scrub-clad figure pauses outside MED-REC-2 carrying a canvas laundry tote. "
                "Resolution is insufficient to confirm whether a tablet was placed inside the tote."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-01-21T22:56:10+05:30,MED-REC-2,CR-603,EXIT,GRANTED,ward-ctrl\n"
                "2027-01-22T02:11:37+05:30,MED-REC-2,CR-612,ENTRY,GRANTED,ward-ctrl\n"
                "2027-01-22T02:23:04+05:30,MED-REC-2,CR-612,EXIT,GRANTED,ward-ctrl"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-106\n"
                "Missing tablet TAB-HOSP-62, cellular IMEI 356789012345106. Last MDM beacon checked in "
                "from Ward-B AP at 02:19:52 at 64% battery, then powered off. No remote wipe command "
                "has succeeded because the handset has not reconnected."
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "KL-EV-01,Charging dock and USB-C lead,2027-01-22 09:10,M Thomas,intact,Fingerprinted dock tray\n"
                "KL-EV-02,MDM telemetry dump,2027-01-22 09:25,M Thomas,intact,SHA-256 baseline verified\n"
                "KL-EV-03,Laundry corridor keycard audit,2027-01-22 09:40,R Nair,damaged,Evidence pouch seal SEAL-HO-606 torn on arrival"
            ),
            "server": (
                "# Hospital EMR sync log — CASE-2027-106 | Host: KLM-EMR-02\n"
                "2027-01-22 02:15:12 INFO device=TAB-HOSP-62 action=sync_start patients=14\n"
                "2027-01-22 02:19:52 WARN device=TAB-HOSP-62 action=unexpected_disconnect batt=64\n"
                "2027-01-22 02:20:09 ERROR user=guest_triage action=login result=denied\n"
                "2027-01-22 02:21:?? ERROR emr_heartbeat_corrupt"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-106\n"
                "This summary mirrors the missing-device facts of the incident report and must not be "
                "treated as independent evidence. Evidence pouch seal SEAL-HO-606 damage on KL-EV-03 "
                "requires chain-of-custody addendum."
            ),
            "ml": (
                "മൊഴി (CASE-2027-106 — കൊല്ലം ആശുപത്രി): രാത്രി 2:15-ന് റെക്കോർഡ്സ് റൂമിൽ ലൈറ്റ് "
                "തെളിഞ്ഞിരുന്നതായി വാർഡ് ബോയ് ബിനു പറഞ്ഞു. എന്നാൽ നഴ്സ് ലത വർമ 3:00 വരെ ആരും "
                "മുറിയിൽ കയറിയില്ലെന്നാണ് ഓർക്കുന്നത്. ടാബ്‌ലെറ്റ് TAB-HOSP-62 കാണാതായി."
            ),
            "manglish": (
                "CASE-2027-106 Manglish note: ward boy binu paranju 02:15-nu MED-REC-2 room-il light "
                "kandu, laundry bag vechu oraal nadannu. pakshe nurse latha paranju aarum vannilla. "
                "tablet TAB-HOSP-62 battery 64%-il off aayi."
            ),
        },
        # --- CASE 07 (test / HELD-OUT) — Bank branch ATM maintenance key loss (Kannur)
        {
            "case_id": "bench-v1-case-07",
            "case_label": "CASE-2027-107",
            "split": "test",
            "date": "2027-01-25",
            "t_incident": "11:20:00",
            "t_witness": "11:55:00",
            "t_cctv": "08:47:00",
            "t_access": "08:43:19",
            "t_device": "13:15:00",
            "t_custody": "13:45:00",
            "t_server": "08:50:41",
            "t_analyst": "14:30:00",
            "t_ml": "12:15:00",
            "t_manglish": "12:30:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-107 (Kannur Branch ATM Vestibule)\n"
                "Dual-custody fascia key KEY-ATM-07 was reported missing after morning vendor servicing "
                "at vestibule VV-01 on 2027-01-25. Cash cassette seals were verified intact, but the "
                "key register signature column for 08:45 is blank."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-107\n"
                "Witness: Manoj K (branch teller), recorded 2027-01-25 11:55.\n"
                "I handed the sealed key envelope to the technician before 08:50 and watched him walk "
                "toward VV-01. I did not observe him return the brass key KEY-ATM-07 to the safe."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-107 | Camera: CAM-VB-01\n"
                "Interval: 2027-01-25 08:30–09:15. Reviewer: Analyst D. Nair.\n"
                "Camera feed suffered a 4-minute blackout between 08:47 and 08:51 during UPS failover. "
                "Prior to the dropout, two people stood beside the ATM fascia."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-01-25T08:43:19+05:30,VV-01,CR-707,ENTRY,GRANTED,bank-ctrl-7\n"
                "2027-01-25T08:52:06+05:30,VV-01,CR-707,EXIT,GRANTED,bank-ctrl-7\n"
                "2027-01-25T09:04:12+05:30,VV-01,CR-712,ENTRY,DENIED,bank-ctrl-7"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-107\n"
                "ATM service laptop SVC-KNR-07 examined offline. Exported diagnostic log SHA-256 differs "
                "from the emailed manifest digest:\n"
                "expected 9a1b2c3d4e5f60718293a4b5c6d7e8f90123456789abcdef0123456789abcdef\n"
                "actual   9a1b2c3d4e5f60718293a4b5c6d7e8f90123456789abcdef0123456789abcdee"
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "KN-EV-01,Key register paper ledger,2027-01-25 13:20,S Menon,intact,Page 42 photographed\n"
                "KN-EV-02,ATM diagnostic USB image,2027-01-25 13:35,S Menon,intact,Discrepancy flagged for hash review\n"
                "KN-EV-03,Vestibule DVR clip,2027-01-25 13:45,A Paul,intact,Gap 08:47-08:51 documented"
            ),
            "server": (
                "# ATM telemetry gateway log — CASE-2027-107 | Host: KNR-ATM-GW\n"
                "2027-01-25 08:44:02 INFO atm=VV-01 event=fascia_open sensor=door_1\n"
                "2027-01-25 08:50:41 WARN atm=VV-01 event=ups_failover duration_s=240\n"
                "2027-01-25 08:53:18 INFO atm=VV-01 event=fascia_closed sensor=door_1\n"
                "2027-01-25 08:54:?? ERROR telemetry_checksum_bad"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-107\n"
                "One-nibble SHA-256 mismatch (...def vs ...dee) on KN-EV-02 diagnostic manifest indicates "
                "either transcription typo or modified export. Verify against original vendor email MIME."
            ),
            "ml": (
                "മൊഴി (CASE-2027-107 — കണ്ണൂർ എടിഎം): സർവീസ് ടെക്നീഷ്യൻ താക്കോൽ KEY-ATM-07 "
                "8:55-ന് കൗണ്ടറിൽ തിരികെ വെച്ചതായി അയാൾ അവകാശപ്പെട്ടു. എന്നാൽ ടെല്ലർ മനോജ് "
                "താക്കോൽ തിരികെ ലഭിച്ചിട്ടില്ലെന്നാണ് മൊഴി നൽകിയത്. ക്യാമറ 8:47-ന് ഓഫായി."
            ),
            "manglish": (
                "CASE-2027-107 Manglish note: technician paranju KEY-ATM-07 return cheythu ennu, pakshe "
                "teller manoj paranju safe-il illa. 08:47 muthal 08:51 vare CCTV blackout aayirunnu. "
                "register-il signature blank aanu."
            ),
        },
        # --- CASE 08 (test / HELD-OUT) — Port customs seal tampering (Palakkad ICD)
        {
            "case_id": "bench-v1-case-08",
            "case_label": "CASE-2027-108",
            "split": "test",
            "date": "2027-01-29",
            "t_incident": "14:05:00",
            "t_witness": "14:40:00",
            "t_cctv": "11:22:00",
            "t_access": "11:18:05",
            "t_device": "15:20:00",
            "t_custody": "16:00:00",
            "t_server": "11:26:49",
            "t_analyst": "16:30:00",
            "t_ml": "15:00:00",
            "t_manglish": "15:10:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-108 (Palakkad Inland Container Depot)\n"
                "High-security bolt seal SEAL-ICD-808 on freight container CNTR-PK-88 was found substituted "
                "with a counterfeit plastic tag during outbound yard check at 14:05 on 2027-01-29. "
                "Declared electronics cargo manifested from gate terminal GT-04."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-108\n"
                "Witness: Inspector Fathima Rahman, recorded 2027-01-29 14:40.\n"
                "The bolt seal matched manifest number SEAL-ICD-808 when the truck cleared GT-04 at 10:30. "
                "When I inspected the rear latches near lane 3 at 14:05, the shackle showed fresh pliers marks."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-108 | Camera: CAM-GT-04\n"
                "Window: 2027-01-29 11:00–11:45. Reviewer: Analyst H. Iqbal.\n"
                "Container CNTR-PK-88 stayed stationary beside the weigh-bridge from 11:18 to 11:34. "
                "At 11:22 a utility tractor parked directly behind its doors, blocking rear view."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-01-29T10:31:15+05:30,GT-04,CR-801,ENTRY,GRANTED,icd-gate\n"
                "2027-01-29T11:18:05+05:30,YARD-L3,CR-819,ENTRY,GRANTED,icd-gate\n"
                "2027-01-29T11:35:42+05:30,YARD-L3,CR-819,EXIT,GRANTED,icd-gate"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-108\n"
                "Handheld RFID seal reader RF-PK-08. Stored tag dump lists SEAL-ICD-808 scanned at 10:31, "
                "followed by an unregistered blank tag EPC 0000-88-FAKE at 11:26:49. "
                "Reader battery log indicates no tampering with device enclosure."
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "PK-EV-01,Counterfeit plastic seal tag,2027-01-29 15:35,G Menon,intact,Bagged in tamper-evident sleeve\n"
                "PK-EV-02,RFID reader RF-PK-08 dump,2027-01-29 15:50,G Menon,intact,SHA-256 recorded\n"
                "PK-EV-03,Weigh-bridge printout strip,2027-01-29 16:00,R Nair,intact,Ink faded near bottom margin"
            ),
            "server": (
                "# ICD weigh-bridge server log — CASE-2027-108 | Host: PKD-WB-04\n"
                "2027-01-29 10:32:08 INFO cntr=CNTR-PK-88 seal=SEAL-ICD-808 tons=18.4\n"
                "2027-01-29 11:26:49 WARN cntr=CNTR-PK-88 rfid_err=unregistered_tag epc=0000-88-FAKE\n"
                "2027-01-29 11:31:?? ERR serial_bridge_garbled_ts\n"
                "2027-01-29 14:06:11 INFO inspector=frahman action=hold_placed cntr=CNTR-PK-88"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-108\n"
                "RFID read at 11:26:49 confirms tag swap happened while container CNTR-PK-88 was hidden "
                "by the utility tractor. Confirm tractor operator assignment for badge CR-819."
            ),
            "ml": (
                "മൊഴി (CASE-2027-108 — പാലക്കാട് ഐസിഡി): കണ്ടെയ്നർ CNTR-PK-88 ലെയ്ൻ 3-ൽ "
                "നിർത്തിയ സമയത്ത് ആരും പിൻവാതിൽ തുറന്നില്ലെന്ന് ഡ്രൈവർ മാർട്ടിൻ പറയുന്നു. എന്നാൽ "
                "ഇൻസ്പെക്ടർ ഫാത്തിമ പ്ലയർ പാടുകളും വ്യാജ സീലും കണ്ടെത്തി."
            ),
            "manglish": (
                "CASE-2027-108 Manglish note: driver martin paranju lane 3-il aarum container door "
                "thurannilla. pakshe RFID log 11:26-nu fake tag kaanikkunnu; SEAL-ICD-808 maatti "
                "puthiya plastic tag ittittundu."
            ),
        },
        # --- CASE 09 (test / HELD-OUT) — Municipal fiber-room sabotage (Kottayam)
        {
            "case_id": "bench-v1-case-09",
            "case_label": "CASE-2027-109",
            "split": "test",
            "date": "2027-02-03",
            "t_incident": "05:50:00",
            "t_witness": "06:40:00",
            "t_cctv": "03:08:00",
            "t_access": "03:04:11",
            "t_device": "08:10:00",
            "t_custody": "08:50:00",
            "t_server": "03:11:28",
            "t_analyst": "09:30:00",
            "t_ml": "07:05:00",
            "t_manglish": "07:20:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-109 (Kottayam Municipal Network Hub)\n"
                "Six uplink jumpers on fiber patch panel PP-KT-09 inside cabinet CAB-F-09 were cut cleanly, "
                "dropping traffic-camera telemetry across four junctions at 03:11 on 2027-02-03. "
                "Maintenance discovered the outage during morning shift check at 05:50."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-109\n"
                "Witness: Vineeth Thomas (contractor), recorded 2027-02-03 06:40.\n"
                "I left the municipal fiber hub at 21:00 on 2027-02-02 after splicing trunk B. "
                "I did not return overnight and left my spare wire snips inside my parked scooter."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-109 | Camera: CAM-HUB-09\n"
                "Interval: 2027-02-03 02:55–03:30. Reviewer: Analyst K. Nair.\n"
                "At 03:08 a figure wearing a reflective vest enters the corridor facing away from the lens. "
                "No ladder or toolbox is visible. Camera lost link at 03:11:28 when uplink was severed."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-02-02T21:01:33+05:30,HUB-F1,CR-902,EXIT,GRANTED,muni-ctrl\n"
                "2027-02-03T03:04:11+05:30,HUB-F1,CR-909,ENTRY,GRANTED,muni-ctrl\n"
                "2027-02-03T03:14:57+05:30,HUB-F1,CR-909,EXIT,GRANTED,muni-ctrl"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-109\n"
                "Severed LC-duplex patch cords from panel PP-KT-09 show 45-degree clean blade cuts, "
                "inconsistent with accidental bending. OTDR trace measured break distance at 1.4 m from "
                "port SFP-12. Cabinet lock cylinder shows no pick marks."
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "KT-EV-01,Six cut fiber jumpers from PP-KT-09,2027-02-03 08:25,S Raj,intact,Coiled in padded carton\n"
                "KT-EV-02,SNMP trap export,2027-02-03 08:40,S Raj,intact,Verified UTC/IST offset\n"
                "KT-EV-03,Cabinet door latent lift,2027-02-03 08:50,P Menon,damaged,Pouch seal SEAL-KT-909 peeled slightly at corner"
            ),
            "server": (
                "# Municipal SNMP trap log — CASE-2027-109 | Host: KTM-NMS-01\n"
                "2027-02-03 03:11:28 CRIT node=CAB-F-09 port=SFP-12 trap=link_down reason=los\n"
                "2027-02-03 03:11:29 CRIT node=CAM-HUB-09 trap=unreachable\n"
                "2027-02-03 03:13:?? ERR syslog_udp_drop count=19\n"
                "2027-02-03 05:52:04 INFO user=ops_ktm action=ticket_open id=INC-KT-09"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-109\n"
                "Time alignment between badge CR-909 entry (03:04:11) and SNMP loss-of-signal (03:11:28) "
                "is exact. Evidence pouch SEAL-KT-909 corner lift logged as chain-of-custody defect."
            ),
            "ml": (
                "മൊഴി (CASE-2027-109 — കോട്ടയം): പുലർച്ചെ 3 മണിക്ക് ഒരു വെളുത്ത കാർ കെട്ടിടത്തിന് പുറത്ത് "
                "നിർത്തിയതായി അയൽവാസി ജോസ് പറഞ്ഞു. എന്നാൽ കരാറുകാരൻ വിനീത് ആ സമയത്ത് അവിടെ "
                "ആരും ഉണ്ടായിരുന്നില്ലെന്നാണ് പറയുന്നത്. ഫൈബർ പാനൽ PP-KT-09 മുറിച്ചുമാറ്റി."
            ),
            "manglish": (
                "CASE-2027-109 Manglish note: neighbor jose paranju 03:00-nu white car muni hub "
                "munpil ninnu. pakshe contractor vineeth paranju night avide aarum poyilla. cabinet "
                "CAB-F-09 fiber cables cut aayirunnu."
            ),
        },
        # --- CASE 10 (test / HELD-OUT) — Cold-storage vaccine telemetry tampering (Malappuram)
        {
            "case_id": "bench-v1-case-10",
            "case_label": "CASE-2027-110",
            "split": "test",
            "date": "2027-02-07",
            "t_incident": "08:20:00",
            "t_witness": "09:00:00",
            "t_cctv": "04:16:00",
            "t_access": "04:12:48",
            "t_device": "10:30:00",
            "t_custody": "11:05:00",
            "t_server": "04:22:05",
            "t_analyst": "11:45:00",
            "t_ml": "09:20:00",
            "t_manglish": "09:35:00",
            "incident": (
                "INCIDENT REPORT — CASE-2027-110 (Malappuram Cold-Storage Annex)\n"
                "Cold room CR-C3 temperature logger TMP-LG-10 was swapped with an uncalibrated unit "
                "reporting flat 4.0 C readings while actual analog dial hit 11.5 C at 08:20 on 2027-02-07. "
                "Vaccine batch VB-2027-09 was quarantined pending stability assay."
            ),
            "witness": (
                "WITNESS STATEMENT — CASE-2027-110\n"
                "Witness: Shift Supervisor Razak Ali, recorded 2027-02-07 09:00.\n"
                "The analog thermometer read 3.8 C during my midnight check. I never authorized replacing "
                "logger TMP-LG-10 and did not notice the compressor breaker tripped."
            ),
            "cctv": (
                "CCTV REVIEW SUMMARY — CASE-2027-110 | Camera: CAM-CS-10\n"
                "Interval: 2027-02-07 04:00–04:40. Reviewer: Analyst N. Basheer.\n"
                "Heavy frost condensation fogs the cold-room window. At 04:16 a person briefly opens "
                "CR-C3 for 42 seconds and walks away carrying a small grey plastic module."
            ),
            "access": (
                "timestamp,door_id,credential_id,event,result,source\n"
                "2027-02-07T00:04:12+05:30,CR-C3,CR-1002,ENTRY,GRANTED,cold-ctrl\n"
                "2027-02-07T04:12:48+05:30,CR-C3,CR-1010,ENTRY,GRANTED,cold-ctrl\n"
                "2027-02-07T04:17:20+05:30,CR-C3,CR-1010,EXIT,GRANTED,cold-ctrl"
            ),
            "device": (
                "DEVICE EXAMINATION NOTE — CASE-2027-110\n"
                "Seized substitute logger reports serial TMP-LG-99 instead of registered TMP-LG-10. "
                "Internal EEPROM holds a repeating static table (4.0 C every 5 minutes) rather than live "
                "thermistor readings. Original TMP-LG-10 remains missing."
            ),
            "custody": (
                "evidence_id,description,collected_or_received,received_by,seal_status,notes\n"
                "MP-EV-01,Substitute logger TMP-LG-99,2027-02-07 10:40,S Nair,intact,Placed in anti-static pouch\n"
                "MP-EV-02,Analog chart recorder strip,2027-02-07 10:55,S Nair,intact,Spikes to 11.5 C after 04:15\n"
                "MP-EV-03,Cold-room sensor CSV export,2027-02-07 11:05,K Thomas,intact,SHA-256 recorded"
            ),
            "server": (
                "# Cold-chain telemetry log — CASE-2027-110 | Host: MLP-COLD-01\n"
                "2027-02-07 04:10:00 INFO room=CR-C3 sensor=TMP-LG-10 temp_c=3.9\n"
                "2027-02-07 04:16:30 WARN room=CR-C3 event=door_open_alarm duration_s=42\n"
                "2027-02-07 04:22:05 INFO room=CR-C3 sensor=TMP-LG-99 temp_c=4.0\n"
                "2027-02-07 04:25:?? ERR csv_row_truncated_sensor"
            ),
            "analyst": (
                "ANALYST NOTE — CASE-2027-110\n"
                "Analog recorder (MP-EV-02) shows temperature rising to 11.5 C after 04:15 while telemetry "
                "switched from TMP-LG-10 to static TMP-LG-99 at 04:22:05. Note: unrelated cafeteria "
                "refrigerator filter RF-220 memo is NOT part of this cold-chain investigation."
            ),
            "ml": (
                "മൊഴി (CASE-2027-110 — മലപ്പുറം കോൾഡ് സ്റ്റോറേജ്): പുലർച്ചെ 4:15-ന് കംപ്രസർ അലാറം "
                "കേട്ടതായി ഗാർഡ് മുഹമ്മദ് പറഞ്ഞു. എന്നാൽ ഷിഫ്റ്റ് സൂപ്പർവൈസർ റസാഖ് അലി അലാറം "
                "ഒന്നും കേട്ടിട്ടില്ലെന്നാണ് പറയുന്നത്. ലോഗർ TMP-LG-10 മാറ്റിവച്ചു."
            ),
            "manglish": (
                "CASE-2027-110 Manglish note: guard muhammed paranju 04:15-nu compressor alarm kettu "
                "ennu. pakshe razak ali paranju alarm undayilla. CR-C3 temp 11.5 C aayi, logger "
                "TMP-LG-10 swap cheythu TMP-LG-99 vechu."
            ),
        },
    ]


def make_documents() -> list[dict]:
    raw_docs = _build_case_01()
    for cfg in _other_case_configs():
        raw_docs.extend(_make_structured_case(cfg))
    documents: list[dict] = []
    for ordinal, item in enumerate(raw_docs, 1):
        document_id = f"bench-v1-doc-{ordinal:03d}"
        evidence_id = f"bench-v1-evidence-{ordinal:03d}"
        text = item["text"]
        # Confirm every benchmark doc stays a single chunk under ForensIQ's default chunker
        ranges = _chunk_ranges(text, DEFAULT_CHUNK_CHARS)
        assert len(ranges) == 1, f"{document_id} split into {len(ranges)} chunks (len={len(text)})"
        chunk_id = f"bench-v1-chunk-{ordinal:03d}"
        raw = text.encode("utf-8")
        documents.append({
            "document_id": document_id,
            "evidence_id": evidence_id,
            "chunk_id": chunk_id,
            "case_id": item["case_id"],
            "case_label": item["case_label"],
            "split": item["split"],
            "category": item["category"],
            "language": item["language"],
            "filename": f"{item['case_label'].lower()}_{item['category']}.txt",
            "source_reference": f"synthetic://{item['case_id']}/{item['category']}/{document_id}",
            "source_origin": item["source_origin"],
            "manual_source_ref": item["manual_source_ref"],
            "event_timestamp": item["event_timestamp"],
            "sha256": hashlib.sha256(raw).hexdigest(),
            "char_count": len(text),
            "text": text,
        })
    return documents


def _q(
    qid: str,
    scenario: str,
    split: str,
    query: str,
    qtype: str,
    language: str,
    target_category: str,
    graded: dict[str, int],
    *,
    case_id: str | None = None,
    tags: list[str] | None = None,
    rationale: str = "",
) -> dict:
    return {
        "query_id": qid,
        "scenario_id": scenario,
        "split": split,
        "query": query,
        "query_type": qtype,
        "query_language": language,
        "target_category": target_category,
        "case_id": case_id,
        "tags": tags or [qtype],
        "rationale": rationale,
        "graded_documents": graded,
    }


def make_queries(docs: list[dict]) -> list[dict]:
    by = {(d["case_label"], d["category"]): d["document_id"] for d in docs}

    def doc(clab: str, cat: str) -> str:
        return by[(clab, cat)]

    # 25 development queries (Cases 01-05) + 25 held-out test queries (Cases 06-10)
    # Zero case/scenario overlap between development and test!
    return [
        # --- CASE-2027-014 (development) ---
        _q("dev-01", "scen-c01-laptop", "development", "NB-LT-044 Room B-12 missing laptop", "exact_keyword", "en", "incident_report",
           {doc("CASE-2027-014", "incident_report"): 3, doc("CASE-2027-014", "analyst_note"): 2, doc("CASE-2027-014", "device_examination"): 2, doc("CASE-2027-014", "witness_statement"): 1, doc("CASE-2027-103", "incident_report"): 0},
           tags=["exact_keyword", "exact_identifier"], rationale="Exact asset ID NB-LT-044 and room number."),
        _q("dev-02", "scen-c01-seal", "development", "damaged outer evidence bag seal EV-004", "provenance", "en", "chain_of_custody",
           {doc("CASE-2027-014", "chain_of_custody"): 3, doc("CASE-2027-014", "device_examination"): 1, doc("CASE-2027-104", "chain_of_custody"): 0},
           tags=["provenance"], rationale="Damaged seal provenance record for EV-004."),
        _q("dev-03", "scen-c01-backpack-conflict", "development", "blue backpack east versus west stairwell conflict", "contradictory_evidence", "en", "witness_statement",
           {doc("CASE-2027-014", "witness_statement"): 3, doc("CASE-2027-014", "manglish_statement"): 3, doc("CASE-2027-014", "multilingual_statement"): 3, doc("CASE-2027-014", "cctv_summary"): 2, doc("CASE-2027-014", "incident_report"): 1},
           tags=["contradictory_evidence"], rationale="Conflicting east (Mira) vs west (Joel) stairwell sightings."),
        _q("dev-04", "scen-c01-ml-backpack", "development", "പടിഞ്ഞാറൻ കോണിപ്പടിയിൽ നീല ബാക്ക്പാക്ക് കണ്ട സമയം", "multilingual", "ml", "multilingual_statement",
           {doc("CASE-2027-014", "multilingual_statement"): 3, doc("CASE-2027-014", "manglish_statement"): 2, doc("CASE-2027-014", "witness_statement"): 1, doc("CASE-2027-014", "cctv_summary"): 1},
           tags=["multilingual", "cross_language"], rationale="Malayalam query for west stairwell backpack time."),
        _q("dev-05", "scen-c01-manglish-joel", "development", "west stairwell blue backpack 19:40 ente patrol note", "manglish", "manglish", "manglish_statement",
           {doc("CASE-2027-014", "manglish_statement"): 3, doc("CASE-2027-014", "multilingual_statement"): 2, doc("CASE-2027-014", "witness_statement"): 1},
           tags=["manglish"], rationale="Manglish query with patrol note phrasing."),

        # --- CASE-2027-102 (development) ---
        _q("dev-06", "scen-c02-tray", "development", "TR-409 cabinet C-2 missing sedative vial tray", "exact_keyword", "en", "incident_report",
           {doc("CASE-2027-102", "incident_report"): 3, doc("CASE-2027-102", "analyst_note"): 2, doc("CASE-2027-102", "device_examination"): 2, doc("CASE-2027-102", "server_access_log"): 1, doc("CASE-2027-105", "incident_report"): 0},
           tags=["exact_keyword", "exact_identifier"], rationale="Exact controlled tray identifier TR-409."),
        _q("dev-07", "scen-c02-glare", "development", "Why could the camera not identify who entered the pharmacy?", "semantic", "en", "cctv_summary",
           {doc("CASE-2027-102", "cctv_summary"): 3, doc("CASE-2027-102", "incident_report"): 1, doc("CASE-2027-105", "cctv_summary"): 0},
           tags=["semantic", "paraphrase"], rationale="Paraphrases fluorescent glare obscuring doorway."),
        _q("dev-08", "scen-c02-access-scoped", "development", "denied entry keypad PH-DISP after hours", "metadata_filter", "en", "access_control",
           {doc("CASE-2027-102", "access_control"): 3, doc("CASE-2027-102", "server_access_log"): 1, doc("CASE-2027-014", "access_control"): 0},
           case_id="bench-v1-case-02", tags=["metadata_filter", "exact_keyword"], rationale="Case-scoped access-control denied event."),
        _q("dev-09", "scen-c02-noisy-log", "development", "corupt byte partial record 21:46", "noisy_incomplete", "en", "server_access_log",
           {doc("CASE-2027-102", "server_access_log"): 3, doc("CASE-2027-014", "server_access_log"): 0},
           tags=["noisy_incomplete", "timestamp"], rationale="Matches misspelled 'corupt_byte_seq' and malformed timestamp."),
        _q("dev-10", "scen-c02-manglish", "development", "arun paranju back door delivery aalu keri", "manglish", "manglish", "manglish_statement",
           {doc("CASE-2027-102", "manglish_statement"): 3, doc("CASE-2027-102", "multilingual_statement"): 3, doc("CASE-2027-102", "witness_statement"): 2},
           tags=["manglish", "contradictory_evidence"], rationale="Manglish conflicting delivery-person statement."),

        # --- CASE-2027-103 (development) ---
        _q("dev-11", "scen-c03-usb", "development", "USB-17 payroll_q4_2026.tar.gz WS-ACC-09", "exact_keyword", "en", "incident_report",
           {doc("CASE-2027-103", "incident_report"): 3, doc("CASE-2027-103", "device_examination"): 3, doc("CASE-2027-103", "analyst_note"): 1, doc("CASE-2027-103", "multilingual_statement"): 1},
           tags=["exact_keyword", "exact_identifier"], rationale="Exact USB drive, archive, and workstation ID."),
        _q("dev-12", "scen-c03-timestamp", "development", "2027-01-09 00:41 bulk read payroll", "timestamp", "en", "server_access_log",
           {doc("CASE-2027-103", "server_access_log"): 3, doc("CASE-2027-103", "incident_report"): 2, doc("CASE-2027-103", "device_examination"): 1},
           tags=["timestamp"], rationale="Exact date and time of SMB bulk read."),
        _q("dev-13", "scen-c03-paraphrase", "development", "Who disconnected or removed the flash storage after midnight?", "paraphrase", "en", "device_examination",
           {doc("CASE-2027-103", "device_examination"): 3, doc("CASE-2027-103", "incident_report"): 2, doc("CASE-2027-103", "access_control"): 1, doc("CASE-2027-103", "cctv_summary"): 1},
           tags=["semantic", "paraphrase"], rationale="Paraphrases USBSTOR mount window without naming USB-17."),
        _q("dev-14", "scen-c03-ml-cross", "development", "രാത്രി പേറോൾ ഡാറ്റ പകർത്തിയ സംഭവം", "cross_language_ml", "ml", "incident_report",
           {doc("CASE-2027-103", "incident_report"): 3, doc("CASE-2027-103", "multilingual_statement"): 3, doc("CASE-2027-103", "server_access_log"): 2, doc("CASE-2027-103", "manglish_statement"): 2},
           tags=["cross_language_ml", "multilingual"], rationale="Malayalam query retrieving English and Malayalam payroll theft records."),
        _q("dev-15", "scen-c03-custody", "development", "Faraday bag FB-12 phone IMEI 356789012345103", "provenance", "en", "chain_of_custody",
           {doc("CASE-2027-103", "chain_of_custody"): 3, doc("CASE-2027-103", "device_examination"): 2, doc("CASE-2027-106", "device_examination"): 0},
           tags=["provenance", "exact_identifier"], rationale="Custody entry for Faraday-bagged phone."),

        # --- CASE-2027-104 (development) ---
        _q("dev-16", "scen-c04-seal", "development", "cracked wax tamper seal SEAL-EX-04 HDD-EX-04", "provenance", "en", "chain_of_custody",
           {doc("CASE-2027-104", "chain_of_custody"): 3, doc("CASE-2027-104", "incident_report"): 2, doc("CASE-2027-104", "manglish_statement"): 1},
           tags=["provenance", "exact_identifier"], rationale="Broken wax seal custody record."),
        _q("dev-17", "scen-c04-ocr-noise", "development", "HDD-EX-O4 PRINT-SRV-O4 thermal sticker", "noisy_incomplete", "en", "device_examination",
           {doc("CASE-2027-104", "device_examination"): 3, doc("CASE-2027-104", "analyst_note"): 2, doc("CASE-2027-014", "device_examination"): 0},
           tags=["noisy_incomplete"], rationale="O/0 optical ambiguity on smudged thermal label."),
        _q("dev-18", "scen-c04-print-time", "development", "2027-01-14 06:21:08 print job QP-SEM6", "timestamp", "en", "server_access_log",
           {doc("CASE-2027-104", "server_access_log"): 3, doc("CASE-2027-104", "device_examination"): 2, doc("CASE-2027-104", "analyst_note"): 1},
           tags=["timestamp", "exact_keyword"], rationale="Timestamp of unauthorized exam paper printing."),
        _q("dev-19", "scen-c04-ml-conflict", "development", "പരീക്ഷാ പ്രിന്റ് റൂമിൽ രാവിലെ ശബ്ദം കേട്ട വൈരുദ്ധ്യ മൊഴി", "multilingual", "ml", "multilingual_statement",
           {doc("CASE-2027-104", "multilingual_statement"): 3, doc("CASE-2027-104", "manglish_statement"): 2, doc("CASE-2027-104", "witness_statement"): 1},
           tags=["multilingual", "contradictory_evidence"], rationale="Conflicting morning copier sound accounts in Malayalam."),
        _q("dev-20", "scen-c04-scoped", "development", "lanyard badge manila envelope print room", "metadata_filter", "en", "cctv_summary",
           {doc("CASE-2027-104", "cctv_summary"): 3, doc("CASE-2027-104", "access_control"): 1, doc("CASE-2027-102", "cctv_summary"): 0},
           case_id="bench-v1-case-04", tags=["metadata_filter", "semantic"], rationale="Case-scoped CCTV summary lookup."),

        # --- CASE-2027-105 (development) ---
        _q("dev-21", "scen-c05-weight", "development", "parcel weight increased from 4.2 kg to 6.9 kg swap", "semantic", "en", "device_examination",
           {doc("CASE-2027-105", "device_examination"): 3, doc("CASE-2027-105", "server_access_log"): 3, doc("CASE-2027-105", "analyst_note"): 2, doc("CASE-2027-105", "incident_report"): 1},
           tags=["semantic", "paraphrase"], rationale="Evidence of parcel substitution via weigh-scale jump."),
        _q("dev-22", "scen-c05-reprint", "development", "duplicate seal reprint SEAL-WH-505", "provenance", "en", "analyst_note",
           {doc("CASE-2027-105", "analyst_note"): 3, doc("CASE-2027-105", "device_examination"): 2, doc("CASE-2027-105", "server_access_log"): 2, doc("CASE-2027-105", "chain_of_custody"): 1},
           tags=["provenance", "exact_identifier"], rationale="Explains how outer seal looked intact."),
        _q("dev-23", "scen-c05-van-conflict", "development", "KL-04-T-8821 van arrival time discrepancy bay-03", "contradictory_evidence", "en", "manglish_statement",
           {doc("CASE-2027-105", "manglish_statement"): 3, doc("CASE-2027-105", "multilingual_statement"): 3, doc("CASE-2027-105", "witness_statement"): 2, doc("CASE-2027-105", "access_control"): 2},
           tags=["contradictory_evidence", "timestamp"], rationale="Driver claims 15:30 vs dock log 15:09."),
        _q("dev-24", "scen-c05-manglish", "development", "driver sunil paranju van bay-03-il vannathu", "manglish", "manglish", "manglish_statement",
           {doc("CASE-2027-105", "manglish_statement"): 3, doc("CASE-2027-105", "multilingual_statement"): 2, doc("CASE-2027-105", "witness_statement"): 1},
           tags=["manglish"], rationale="Manglish witness statement about van arrival."),
        _q("dev-25", "scen-c05-noisy", "development", "wms sync timeout 15:20 scanner MED-SC-55", "noisy_incomplete", "en", "server_access_log",
           {doc("CASE-2027-105", "server_access_log"): 3, doc("CASE-2027-105", "incident_report"): 1},
           tags=["noisy_incomplete", "timestamp"], rationale="Truncated WMS sync timeout log line."),

        # =========================================================================
        # HELD-OUT TEST SET (Cases 06-10) — DO NOT USE FOR TUNING OR RUN UNTIL APPROVED
        # =========================================================================

        # --- CASE-2027-106 (test) ---
        _q("test-01", "scen-c06-imei", "test", "TAB-HOSP-62 IMEI 356789012345106", "exact_keyword", "en", "device_examination",
           {doc("CASE-2027-106", "device_examination"): 3, doc("CASE-2027-106", "incident_report"): 2, doc("CASE-2027-106", "server_access_log"): 1, doc("CASE-2027-103", "device_examination"): 0},
           tags=["exact_keyword", "exact_identifier"], rationale="Exact tablet ID and cellular IMEI."),
        _q("test-02", "scen-c06-seal", "test", "torn evidence pouch seal SEAL-HO-606", "provenance", "en", "chain_of_custody",
           {doc("CASE-2027-106", "chain_of_custody"): 3, doc("CASE-2027-106", "analyst_note"): 2, doc("CASE-2027-014", "chain_of_custody"): 0},
           tags=["provenance", "exact_identifier"], rationale="Torn evidence pouch seal on KL-EV-03."),
        _q("test-03", "scen-c06-ml-light", "test", "രാത്രി റെക്കോർഡ്സ് റൂമിൽ ലൈറ്റ് കണ്ട മൊഴി", "multilingual", "ml", "multilingual_statement",
           {doc("CASE-2027-106", "multilingual_statement"): 3, doc("CASE-2027-106", "manglish_statement"): 2, doc("CASE-2027-106", "witness_statement"): 1},
           tags=["multilingual", "contradictory_evidence"], rationale="Ward boy vs nurse conflicting recollections in Malayalam."),
        _q("test-04", "scen-c06-manglish", "test", "binu paranju MED-REC-2 light kandu laundry bag", "manglish", "manglish", "manglish_statement",
           {doc("CASE-2027-106", "manglish_statement"): 3, doc("CASE-2027-106", "multilingual_statement"): 2, doc("CASE-2027-106", "cctv_summary"): 2},
           tags=["manglish"], rationale="Manglish statement about laundry bag and light."),
        _q("test-05", "scen-c06-timestamp", "test", "2027-01-22 02:19:52 unexpected disconnect", "timestamp", "en", "server_access_log",
           {doc("CASE-2027-106", "server_access_log"): 3, doc("CASE-2027-106", "device_examination"): 2},
           tags=["timestamp"], rationale="Exact timestamp of tablet MDM disconnect."),

        # --- CASE-2027-107 (test) ---
        _q("test-06", "scen-c07-key", "test", "KEY-ATM-07 missing dual-custody key VV-01", "exact_keyword", "en", "incident_report",
           {doc("CASE-2027-107", "incident_report"): 3, doc("CASE-2027-107", "witness_statement"): 2, doc("CASE-2027-107", "manglish_statement"): 1},
           tags=["exact_keyword", "exact_identifier"], rationale="Exact missing ATM fascia key."),
        _q("test-07", "scen-c07-hash", "test", "SHA-256 mismatch diagnostic export KN-EV-02", "provenance", "en", "device_examination",
           {doc("CASE-2027-107", "device_examination"): 3, doc("CASE-2027-107", "analyst_note"): 3, doc("CASE-2027-107", "chain_of_custody"): 1, doc("CASE-2027-014", "device_examination"): 0},
           tags=["provenance", "exact_keyword"], rationale="Actual one-nibble SHA-256 mismatch."),
        _q("test-08", "scen-c07-blackout", "test", "Why is there a gap in vestibule video recording?", "paraphrase", "en", "cctv_summary",
           {doc("CASE-2027-107", "cctv_summary"): 3, doc("CASE-2027-107", "server_access_log"): 2, doc("CASE-2027-107", "chain_of_custody"): 1},
           tags=["semantic", "paraphrase"], rationale="Paraphrases UPS failover camera blackout."),
        _q("test-09", "scen-c07-conflict", "test", "technician says ATM key returned teller disagrees", "contradictory_evidence", "en", "multilingual_statement",
           {doc("CASE-2027-107", "multilingual_statement"): 3, doc("CASE-2027-107", "manglish_statement"): 3, doc("CASE-2027-107", "witness_statement"): 2},
           tags=["contradictory_evidence"], rationale="Contradiction between technician and teller."),
        _q("test-10", "scen-c07-scoped", "test", "denied entry VV-01 CR-712", "metadata_filter", "en", "access_control",
           {doc("CASE-2027-107", "access_control"): 3, doc("CASE-2027-102", "access_control"): 0},
           case_id="bench-v1-case-07", tags=["metadata_filter", "exact_identifier"], rationale="Case-scoped denied vestibule badge event."),

        # --- CASE-2027-108 (test) ---
        _q("test-11", "scen-c08-rfid", "test", "CNTR-PK-88 fake RFID tag 0000-88-FAKE", "exact_keyword", "en", "device_examination",
           {doc("CASE-2027-108", "device_examination"): 3, doc("CASE-2027-108", "server_access_log"): 3, doc("CASE-2027-108", "analyst_note"): 2},
           tags=["exact_keyword", "exact_identifier"], rationale="Exact counterfeit RFID tag EPC."),
        _q("test-12", "scen-c08-sightline", "test", "What blocked the rear doors during container stop?", "semantic", "en", "cctv_summary",
           {doc("CASE-2027-108", "cctv_summary"): 3, doc("CASE-2027-108", "analyst_note"): 2, doc("CASE-2027-105", "cctv_summary"): 0},
           tags=["semantic", "paraphrase"], rationale="Utility tractor obscuring rear container doors."),
        _q("test-13", "scen-c08-noisy", "test", "serial bridge garbled 11:31 weigh-bridge", "noisy_incomplete", "en", "server_access_log",
           {doc("CASE-2027-108", "server_access_log"): 3, doc("CASE-2027-108", "chain_of_custody"): 1},
           tags=["noisy_incomplete", "timestamp"], rationale="Garbled weigh-bridge timestamp log line."),
        _q("test-14", "scen-c08-ml-cross", "test", "കണ്ടെയ്നർ വ്യാജ സീൽ മാറ്റിയ വിവരം", "cross_language_ml", "ml", "incident_report",
           {doc("CASE-2027-108", "incident_report"): 3, doc("CASE-2027-108", "multilingual_statement"): 3, doc("CASE-2027-108", "manglish_statement"): 2, doc("CASE-2027-108", "witness_statement"): 2},
           tags=["cross_language_ml", "multilingual"], rationale="Malayalam query matching English and Malayalam seal-swap records."),
        _q("test-15", "scen-c08-custody", "test", "counterfeit plastic seal tag tamper-evident sleeve", "provenance", "en", "chain_of_custody",
           {doc("CASE-2027-108", "chain_of_custody"): 3, doc("CASE-2027-108", "incident_report"): 1},
           tags=["provenance"], rationale="Custody entry for recovered fake seal."),

        # --- CASE-2027-109 (test) ---
        _q("test-16", "scen-c09-patch", "test", "PP-KT-09 CAB-F-09 cut fiber jumpers", "exact_keyword", "en", "incident_report",
           {doc("CASE-2027-109", "incident_report"): 3, doc("CASE-2027-109", "device_examination"): 2, doc("CASE-2027-109", "chain_of_custody"): 1},
           tags=["exact_keyword", "exact_identifier"], rationale="Exact fiber patch panel and cabinet."),
        _q("test-17", "scen-c09-timestamp", "test", "2027-02-03 03:11:28 link_down SFP-12", "timestamp", "en", "server_access_log",
           {doc("CASE-2027-109", "server_access_log"): 3, doc("CASE-2027-109", "analyst_note"): 2, doc("CASE-2027-109", "cctv_summary"): 1},
           tags=["timestamp", "exact_keyword"], rationale="Exact timestamp of SNMP loss-of-signal trap."),
        _q("test-18", "scen-c09-manglish", "test", "jose paranju white car 03:00 muni hub", "manglish", "manglish", "manglish_statement",
           {doc("CASE-2027-109", "manglish_statement"): 3, doc("CASE-2027-109", "multilingual_statement"): 3, doc("CASE-2027-109", "witness_statement"): 1},
           tags=["manglish", "contradictory_evidence"], rationale="Manglish neighbor sighting contradicting contractor."),
        _q("test-19", "scen-c09-seal", "test", "SEAL-KT-909 peeled pouch latent lift", "provenance", "en", "chain_of_custody",
           {doc("CASE-2027-109", "chain_of_custody"): 3, doc("CASE-2027-109", "analyst_note"): 2},
           tags=["provenance", "exact_identifier"], rationale="Chain-of-custody defect on peeled seal pouch."),
        _q("test-20", "scen-c09-paraphrase", "test", "Were the optical cables damaged deliberately or by bending?", "paraphrase", "en", "device_examination",
           {doc("CASE-2027-109", "device_examination"): 3, doc("CASE-2027-109", "incident_report"): 1},
           tags=["semantic", "paraphrase"], rationale="Paraphrases 45-degree clean blade cuts vs accidental bending."),

        # --- CASE-2027-110 (test) ---
        _q("test-21", "scen-c10-logger", "test", "TMP-LG-10 swapped with TMP-LG-99 CR-C3", "exact_keyword", "en", "incident_report",
           {doc("CASE-2027-110", "incident_report"): 3, doc("CASE-2027-110", "device_examination"): 3, doc("CASE-2027-110", "server_access_log"): 2, doc("CASE-2027-110", "analyst_note"): 2},
           tags=["exact_keyword", "exact_identifier"], rationale="Exact logger serial swap."),
        _q("test-22", "scen-c10-alarm-conflict", "test", "guard heard compressor alarm supervisor denies", "contradictory_evidence", "en", "multilingual_statement",
           {doc("CASE-2027-110", "multilingual_statement"): 3, doc("CASE-2027-110", "manglish_statement"): 3, doc("CASE-2027-110", "witness_statement"): 2},
           tags=["contradictory_evidence"], rationale="Conflicting compressor alarm accounts."),
        _q("test-23", "scen-c10-ml-temp", "test", "വാക്സിൻ കോൾഡ് റൂമിലെ താപനില ലോഗർ മാറ്റിയത്", "cross_language_ml", "ml", "incident_report",
           {doc("CASE-2027-110", "incident_report"): 3, doc("CASE-2027-110", "multilingual_statement"): 3, doc("CASE-2027-110", "device_examination"): 2, doc("CASE-2027-110", "manglish_statement"): 2},
           tags=["cross_language_ml", "multilingual"], rationale="Malayalam cross-language query for cold-storage logger swap."),
        _q("test-24", "scen-c10-noisy", "test", "csv row truncated sensor 04:25", "noisy_incomplete", "en", "server_access_log",
           {doc("CASE-2027-110", "server_access_log"): 3, doc("CASE-2027-102", "server_access_log"): 0},
           tags=["noisy_incomplete", "timestamp"], rationale="Malformed truncated CSV telemetry line."),
        _q("test-25", "scen-c10-scoped", "test", "analog chart recorder spikes 11.5 C", "metadata_filter", "en", "chain_of_custody",
           {doc("CASE-2027-110", "chain_of_custody"): 3, doc("CASE-2027-110", "analyst_note"): 2, doc("CASE-2027-110", "incident_report"): 1},
           case_id="bench-v1-case-10", tags=["metadata_filter", "semantic"], rationale="Case-scoped custody & analyst record for temperature spike."),
    ]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    docs = make_documents()
    queries = make_queries(docs)

    # Structural invariants
    assert len(docs) == 100, f"expected 100 docs, got {len(docs)}"
    assert len({d["document_id"] for d in docs}) == 100
    assert len({d["chunk_id"] for d in docs}) == 100
    assert len({d["sha256"] for d in docs}) == 100, "unexpected exact duplicate text inside corpus"
    cases = sorted({d["case_id"] for d in docs})
    assert len(cases) == 10
    assert all(sum(d["case_id"] == c for d in docs) == 10 for c in cases)

    # Zero scenario/case leakage between dev and test!
    doc_by_id = {d["document_id"]: d for d in docs}
    dev_cases = {doc_by_id[did]["case_id"] for q in queries if q["split"] == "development" for did, r in q["graded_documents"].items() if r > 0}
    test_cases = {doc_by_id[did]["case_id"] for q in queries if q["split"] == "test" for did, r in q["graded_documents"].items() if r > 0}
    assert not (dev_cases & test_cases), f"Case leakage between dev and test: {dev_cases & test_cases}"
    dev_scenarios = {q["scenario_id"] for q in queries if q["split"] == "development"}
    test_scenarios = {q["scenario_id"] for q in queries if q["split"] == "test"}
    assert not (dev_scenarios & test_scenarios), "Scenario leakage between dev and test!"
    assert len({q["scenario_id"] for q in queries}) == len(queries)

    # Write corpus JSONL
    corpus_path = OUT / "corpus_v1.0.jsonl"
    with corpus_path.open("w", encoding="utf-8", newline="\n") as stream:
        for document in docs:
            stream.write(json.dumps(document, ensure_ascii=False, sort_keys=True) + "\n")

    # Manifest
    lang_counts: dict[str, int] = {}
    cat_counts: dict[str, int] = {}
    origin_counts: dict[str, int] = {}
    for d in docs:
        lang_counts[d["language"]] = lang_counts.get(d["language"], 0) + 1
        cat_counts[d["category"]] = cat_counts.get(d["category"], 0) + 1
        origin_counts[d["source_origin"]] = origin_counts.get(d["source_origin"], 0) + 1

    manifest = {
        "dataset_id": DATASET_ID,
        "version": VERSION,
        "frozen": True,
        "synthetic_only": True,
        "document_count": len(docs),
        "case_count": len(cases),
        "documents_per_case": 10,
        "chunking_method": "paragraph_window",
        "chunking_version": CHUNKING_VERSION,
        "default_chunk_chars": DEFAULT_CHUNK_CHARS,
        "language_counts": lang_counts,
        "category_counts": cat_counts,
        "source_origin_counts": origin_counts,
        "reused_manual_corpus": "data/incoming/folder_04ad7f9d4c6844949714ebe24af38f31/ForensIQ_Retrieval_Test_Corpus/ForensIQ_Retrieval_Test_Corpus/case_014",
        "sha256_corpus_jsonl": hashlib.sha256(corpus_path.read_bytes()).hexdigest(),
        "documents": [
            {
                k: d[k]
                for k in (
                    "document_id", "evidence_id", "chunk_id", "case_id", "case_label",
                    "split", "category", "language", "filename", "source_reference",
                    "source_origin", "manual_source_ref", "event_timestamp", "char_count", "sha256",
                )
            }
            for d in docs
        ],
    }
    (OUT / "dataset_manifest_v1.0.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Queries (no qrels embedded inside queries file, keep separate!)
    query_rows = [
        {k: q[k] for k in ("query_id", "scenario_id", "split", "query", "query_type", "query_language", "target_category", "case_id", "tags", "rationale")}
        for q in queries
    ]
    query_payload = {
        "dataset_id": DATASET_ID,
        "version": VERSION,
        "query_count": len(query_rows),
        "development_count": sum(q["split"] == "development" for q in query_rows),
        "test_count": sum(q["split"] == "test" for q in query_rows),
        "split_policy": (
            "Whole cases define disjoint evidence scenarios: Cases 01-05 (CASE-2027-014, "
            "CASE-2027-102..105) form the development split; Cases 06-10 (CASE-2027-106..110) "
            "form the held-out test split. No case or scenario is shared across splits."
        ),
        "queries": query_rows,
    }
    (OUT / "queries_v1.0.json").write_text(json.dumps(query_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Graded qrels (0-3) — strictly pending independent human review!
    qrels = []
    for q in queries:
        for did, rel in q["graded_documents"].items():
            assert rel in (0, 1, 2, 3)
            d = doc_by_id[did]
            qrels.append({
                "query_id": q["query_id"],
                "scenario_id": q["scenario_id"],
                "split": q["split"],
                "document_id": did,
                "chunk_id": d["chunk_id"],
                "case_id": d["case_id"],
                "category": d["category"],
                "language": d["language"],
                "relevance": rel,
                "review_status": "pending_human_review",
                "reviewer_notes": "",
            })

    grade_counts = {str(g): sum(r["relevance"] == g for r in qrels) for g in (0, 1, 2, 3)}
    qrel_payload = {
        "dataset_id": DATASET_ID,
        "version": VERSION,
        "judgment_scale": {
            "0": "Not relevant (explicitly judged negative / distractor)",
            "1": "Partially relevant (background, indirect reference, or derivative mention)",
            "2": "Relevant (supporting, corroborating, or cross-language equivalent record)",
            "3": "Highly relevant (primary evidence directly answering the query)",
        },
        "judgment_status": "pending_human_review",
        "human_approved": False,
        "human_approved_count": 0,
        "total_qrel_rows": len(qrels),
        "grade_counts": grade_counts,
        "review_instruction": (
            "Independently inspect every query-document pair in qrels_v1.0.csv or "
            "human_review_worksheet_v1.0.md. Correct grades where needed, record reviewer "
            "identity and timestamp, and set human_approved=true before executing the held-out test split."
        ),
        "qrels": qrels,
    }
    (OUT / "qrels_v1.0.json").write_text(json.dumps(qrel_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with (OUT / "qrels_v1.0.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=["query_id", "scenario_id", "split", "document_id", "chunk_id", "case_id", "category", "language", "relevance", "review_status", "reviewer_notes"],
        )
        writer.writeheader()
        writer.writerows(qrels)

    # Human-review worksheet (Markdown) showing actual text snippets for independent grading
    ws_lines = [
        "# ForensIQ Benchmark v1.0 — Human Qrel Review Worksheet",
        "",
        f"- **Dataset ID:** `{DATASET_ID}`",
        f"- **Status:** `pending_human_review` (`human_approved: false`)",
        f"- **Total Documents:** 100 (10 cases × 10 documents)",
        f"- **Total Queries:** {len(queries)} (25 development, 25 held-out test)",
        f"- **Total Judged Pairs:** {len(qrels)} (grades: {grade_counts})",
        "",
        "Relevance scale: `0` = Not relevant, `1` = Partially relevant, `2` = Relevant, `3` = Highly relevant.",
        "",
    ]
    for q in queries:
        scope_txt = f"`case_id={q['case_id']}`" if q["case_id"] else "`all_cases=true`"
        ws_lines.append(f"## `{q['query_id']}` [{q['split']}] — {q['query_type']} ({q['query_language']})")
        ws_lines.append(f"- **Scenario:** `{q['scenario_id']}` | **Scope:** {scope_txt}")
        ws_lines.append(f"- **Query:** {q['query']}")
        ws_lines.append(f"- **Rationale:** {q['rationale']}")
        ws_lines.append("")
        ws_lines.append("| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |")
        ws_lines.append("|---|---|---|---|---:|---|---|")
        for did, rel in sorted(q["graded_documents"].items(), key=lambda kv: (-kv[1], kv[0])):
            d = doc_by_id[did]
            snippet = d["text"].replace("\n", " ").replace("|", "/")[:140]
            ws_lines.append(f"| `{did}` | `{d['case_label']}` | `{d['category']}` | `{d['language']}` | **{rel}** | `[ ]` | {snippet}... |")
        ws_lines.append("")
    (OUT / "human_review_worksheet_v1.0.md").write_text("\n".join(ws_lines), encoding="utf-8")

    # Benchmark configuration (honest, matching actual ForensIQ source code!)
    config = {
        "dataset_id": DATASET_ID,
        "version": VERSION,
        "retrieval_engine": "Existing ForensIQ modules (backend.retrieval.lexical, backend.retrieval.semantic, backend.retrieval.hybrid)",
        "bm25_implementation": "SQLite FTS5 retrieval_fts (unicode61 remove_diacritics 0 tokenchars '@.+/#:-') + normalize_text (unicode-nfc-casefold-v1)",
        "trigram_implementation": "SQLite FTS5 retrieval_trigram_fts (tokenize='trigram', min query len 3)",
        "embedding_model": "BAAI/bge-m3",
        "embedding_revision": "5617a9f61b028005a4858fdac845db406aefb181",
        "embedding_device": "cpu",
        "embedding_use_fp16": False,
        "embedding_max_length": 8192,
        "embedding_dimensions": 1024,
        "normalization": "l2-float32-v1",
        "similarity_metric": "inner_product (cosine on L2-normalized vectors)",
        "faiss_index_type": "IndexFlatIP",
        "rrf_k": 60,
        "default_limit": 10,
        "candidate_depth_in_search_hybrid": "coupled to limit (default 10; API max 50)",
        "chunking_method": "paragraph_window",
        "chunking_version": CHUNKING_VERSION,
        "default_chunk_chars": DEFAULT_CHUNK_CHARS,
        "query_preprocessing": "normalize_text (NFC, dash/quote folding, control-char removal, edge punctuation strip, whitespace collapse, casefold)",
        "transliteration_status": "unavailable (ai4bharat-transliteration/fairseq not installed locally); Manglish triggers bounded Levenshtein fallback (threshold=0.72, max 10000 chunks)",
        "alternative_encoder_status": "multilingual-e5-large unavailable (weight file missing)",
        "offline_only": True,
        "heldout_gate": "qrels_v1.0.json human_approved must be true before test split evaluation runs",
        "query_scenario_split": "by whole case (Cases 01-05 dev; Cases 06-10 held-out test)",
        "dataset_sha256_corpus_jsonl": manifest["sha256_corpus_jsonl"],
    }
    (OUT / "benchmark_config_v1.0.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "documents": len(docs),
        "cases": len(cases),
        "documents_per_case": 10,
        "languages": lang_counts,
        "categories": cat_counts,
        "source_origins": origin_counts,
        "queries": len(queries),
        "development_queries": query_payload["development_count"],
        "test_queries": query_payload["test_count"],
        "qrel_rows": len(qrels),
        "grade_counts": grade_counts,
        "human_approved": False,
        "sha256_corpus_jsonl": manifest["sha256_corpus_jsonl"],
    }, indent=2))


if __name__ == "__main__":
    main()
