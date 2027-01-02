# ForensIQ Benchmark v1.0 — Human Qrel Review Worksheet

- **Dataset ID:** `forensiq-research-synthetic-v1.0`
- **Status:** `pending_human_review` (`human_approved: false`)
- **Total Documents:** 100 (10 cases × 10 documents)
- **Total Queries:** 50 (25 development, 25 held-out test)
- **Total Judged Pairs:** 159 (grades: {'0': 15, '1': 34, '2': 45, '3': 65})

Relevance scale: `0` = Not relevant, `1` = Partially relevant, `2` = Relevant, `3` = Highly relevant.

## `dev-01` [development] — exact_keyword (en)
- **Scenario:** `scen-c01-laptop` | **Scope:** `all_cases=true`
- **Query:** NB-LT-044 Room B-12 missing laptop
- **Rationale:** Exact asset ID NB-LT-044 and room number.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-001` | `CASE-2027-014` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT Case: CASE-2027-014 Report ID: IR-014-A Date prepared: 2027-01-02 Reporting officer: Analyst R. Nair (fictional)  The missin... |
| `bench-v1-doc-005` | `CASE-2027-014` | `device_examination` | `en` | **2** | `[ ]` | DEVICE EXAMINATION NOTE — EV-004 Case: CASE-2027-014 Device: NB-LT-044 (reported missing; reference image and prior inventory metadata only)... |
| `bench-v1-doc-008` | `CASE-2027-014` | `analyst_note` | `en` | **2** | `[ ]` | # Analyst note — CASE-2027-014 The missing item is laptop asset NB-LT-044, serial NBX-8841. Room B-12 was found closed but not locked at 20:... |
| `bench-v1-doc-002` | `CASE-2027-014` | `witness_statement` | `en` | **1** | `[ ]` | WITNESS STATEMENT — EV-003 Case: CASE-2027-014 Witness: Mira Sen Recorded: 2027-01-02, 09:20  I left Room B-12 at about 19:10 on January 1. ... |
| `bench-v1-doc-021` | `CASE-2027-103` | `incident_report` | `en` | **0** | `[ ]` | INCIDENT REPORT — CASE-2027-103 (Kochi Infopark Payroll Office) An automated DLP alert flagged a 480 MB archive (payroll_q4_2026.tar.gz) cop... |

## `dev-02` [development] — provenance (en)
- **Scenario:** `scen-c01-seal` | **Scope:** `all_cases=true`
- **Query:** damaged outer evidence bag seal EV-004
- **Rationale:** Damaged seal provenance record for EV-004.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-006` | `CASE-2027-014` | `chain_of_custody` | `en` | **3** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes EV-001,Door access-control export,2027-01-02 08:30,K Thomas,inta... |
| `bench-v1-doc-005` | `CASE-2027-014` | `device_examination` | `en` | **1** | `[ ]` | DEVICE EXAMINATION NOTE — EV-004 Case: CASE-2027-014 Device: NB-LT-044 (reported missing; reference image and prior inventory metadata only)... |
| `bench-v1-doc-036` | `CASE-2027-104` | `chain_of_custody` | `en` | **0** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes KZ-EV-01,External drive HDD-EX-04,2027-01-14 11:55,S Joseph,dama... |

## `dev-03` [development] — contradictory_evidence (en)
- **Scenario:** `scen-c01-backpack-conflict` | **Scope:** `all_cases=true`
- **Query:** blue backpack east versus west stairwell conflict
- **Rationale:** Conflicting east (Mira) vs west (Joel) stairwell sightings.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-002` | `CASE-2027-014` | `witness_statement` | `en` | **3** | `[ ]` | WITNESS STATEMENT — EV-003 Case: CASE-2027-014 Witness: Mira Sen Recorded: 2027-01-02, 09:20  I left Room B-12 at about 19:10 on January 1. ... |
| `bench-v1-doc-009` | `CASE-2027-014` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി സംഗ്രഹം (CASE-2027-014 — സാക്ഷി ജോയൽ മാത്യു): 2027-01-01 രാത്രി 19:40 ഓടെ പട്രോളിംഗിനിടെ കിഴക്കൻ കോണിപ്പടിയിലല്ല, പടിഞ്ഞാറൻ കോണിപ്പടിയു... |
| `bench-v1-doc-010` | `CASE-2027-014` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-014 supplementary note (Manglish): Joel Mathew paranju — ente patrol note-il blue backpack west stairwell aduthu aanu kandathu, ea... |
| `bench-v1-doc-003` | `CASE-2027-014` | `cctv_summary` | `en` | **2** | `[ ]` | # CCTV Review Summary — EV-002 Case: CASE-2027-014 Camera: CAM-EAST-02 Review interval: 2027-01-01 19:00–20:10 (local time) Reviewer: Analys... |
| `bench-v1-doc-001` | `CASE-2027-014` | `incident_report` | `en` | **1** | `[ ]` | INCIDENT REPORT Case: CASE-2027-014 Report ID: IR-014-A Date prepared: 2027-01-02 Reporting officer: Analyst R. Nair (fictional)  The missin... |

## `dev-04` [development] — multilingual (ml)
- **Scenario:** `scen-c01-ml-backpack` | **Scope:** `all_cases=true`
- **Query:** പടിഞ്ഞാറൻ കോണിപ്പടിയിൽ നീല ബാക്ക്പാക്ക് കണ്ട സമയം
- **Rationale:** Malayalam query for west stairwell backpack time.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-009` | `CASE-2027-014` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി സംഗ്രഹം (CASE-2027-014 — സാക്ഷി ജോയൽ മാത്യു): 2027-01-01 രാത്രി 19:40 ഓടെ പട്രോളിംഗിനിടെ കിഴക്കൻ കോണിപ്പടിയിലല്ല, പടിഞ്ഞാറൻ കോണിപ്പടിയു... |
| `bench-v1-doc-010` | `CASE-2027-014` | `manglish_statement` | `manglish` | **2** | `[ ]` | CASE-2027-014 supplementary note (Manglish): Joel Mathew paranju — ente patrol note-il blue backpack west stairwell aduthu aanu kandathu, ea... |
| `bench-v1-doc-002` | `CASE-2027-014` | `witness_statement` | `en` | **1** | `[ ]` | WITNESS STATEMENT — EV-003 Case: CASE-2027-014 Witness: Mira Sen Recorded: 2027-01-02, 09:20  I left Room B-12 at about 19:10 on January 1. ... |
| `bench-v1-doc-003` | `CASE-2027-014` | `cctv_summary` | `en` | **1** | `[ ]` | # CCTV Review Summary — EV-002 Case: CASE-2027-014 Camera: CAM-EAST-02 Review interval: 2027-01-01 19:00–20:10 (local time) Reviewer: Analys... |

## `dev-05` [development] — manglish (manglish)
- **Scenario:** `scen-c01-manglish-joel` | **Scope:** `all_cases=true`
- **Query:** west stairwell blue backpack 19:40 ente patrol note
- **Rationale:** Manglish query with patrol note phrasing.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-010` | `CASE-2027-014` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-014 supplementary note (Manglish): Joel Mathew paranju — ente patrol note-il blue backpack west stairwell aduthu aanu kandathu, ea... |
| `bench-v1-doc-009` | `CASE-2027-014` | `multilingual_statement` | `ml` | **2** | `[ ]` | മൊഴി സംഗ്രഹം (CASE-2027-014 — സാക്ഷി ജോയൽ മാത്യു): 2027-01-01 രാത്രി 19:40 ഓടെ പട്രോളിംഗിനിടെ കിഴക്കൻ കോണിപ്പടിയിലല്ല, പടിഞ്ഞാറൻ കോണിപ്പടിയു... |
| `bench-v1-doc-002` | `CASE-2027-014` | `witness_statement` | `en` | **1** | `[ ]` | WITNESS STATEMENT — EV-003 Case: CASE-2027-014 Witness: Mira Sen Recorded: 2027-01-02, 09:20  I left Room B-12 at about 19:10 on January 1. ... |

## `dev-06` [development] — exact_keyword (en)
- **Scenario:** `scen-c02-tray` | **Scope:** `all_cases=true`
- **Query:** TR-409 cabinet C-2 missing sedative vial tray
- **Rationale:** Exact controlled tray identifier TR-409.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-011` | `CASE-2027-102` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT — CASE-2027-102 (Thrissur Community Pharmacy) Missing item: sealed sedative vial tray TR-409 from locked dispensary cabinet ... |
| `bench-v1-doc-015` | `CASE-2027-102` | `device_examination` | `en` | **2** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-102 Device: handheld barcode scanner BC-884, asset tag PH-BC-884. Firmware clock drifted 6 minutes fast ... |
| `bench-v1-doc-018` | `CASE-2027-102` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-102 (near-duplicate check) Controlled tray TR-409 reported missing from cabinet C-2 at 22:15 on 2027-01-05. This su... |
| `bench-v1-doc-017` | `CASE-2027-102` | `server_access_log` | `en` | **1** | `[ ]` | # Pharmacy inventory terminal log — CASE-2027-102 / Host: PHARM-POS-02 2027-01-05 21:28:11 INFO user=kmenon action=shift_lock result=ok 2027... |
| `bench-v1-doc-041` | `CASE-2027-105` | `incident_report` | `en` | **0** | `[ ]` | INCIDENT REPORT — CASE-2027-105 (Alappuzha Medical Depot) Outbound crate intended to hold portable diagnostic scanner MED-SC-55 arrived at t... |

## `dev-07` [development] — semantic (en)
- **Scenario:** `scen-c02-glare` | **Scope:** `all_cases=true`
- **Query:** Why could the camera not identify who entered the pharmacy?
- **Rationale:** Paraphrases fluorescent glare obscuring doorway.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-013` | `CASE-2027-102` | `cctv_summary` | `en` | **3** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-102 / Camera: CAM-PH-03 Review window: 2027-01-05 21:15–22:20 (+05:30). Reviewer: Analyst S. Pillai. At 21:4... |
| `bench-v1-doc-011` | `CASE-2027-102` | `incident_report` | `en` | **1** | `[ ]` | INCIDENT REPORT — CASE-2027-102 (Thrissur Community Pharmacy) Missing item: sealed sedative vial tray TR-409 from locked dispensary cabinet ... |
| `bench-v1-doc-043` | `CASE-2027-105` | `cctv_summary` | `en` | **0** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-105 / Camera: CAM-BAY-03 Interval: 2027-01-18 14:55–15:35. Reviewer: Analyst P. George. At 15:12 a white del... |

## `dev-08` [development] — metadata_filter (en)
- **Scenario:** `scen-c02-access-scoped` | **Scope:** `case_id=bench-v1-case-02`
- **Query:** denied entry keypad PH-DISP after hours
- **Rationale:** Case-scoped access-control denied event.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-014` | `CASE-2027-102` | `access_control` | `en` | **3** | `[ ]` | timestamp,door_id,credential_id,event,result,source 2027-01-05T20:01:12+05:30,PH-DISP,CR-209,ENTRY,GRANTED,keypad-P2 2027-01-05T21:40:18+05:... |
| `bench-v1-doc-017` | `CASE-2027-102` | `server_access_log` | `en` | **1** | `[ ]` | # Pharmacy inventory terminal log — CASE-2027-102 / Host: PHARM-POS-02 2027-01-05 21:28:11 INFO user=kmenon action=shift_lock result=ok 2027... |
| `bench-v1-doc-004` | `CASE-2027-014` | `access_control` | `en` | **0** | `[ ]` | timestamp,door_id,credential_id,event,result,source 2027-01-01T18:02:11+05:30,B12,CR-118,ENTRY,GRANTED,controller-A 2027-01-01T19:16:42+05:3... |

## `dev-09` [development] — noisy_incomplete (en)
- **Scenario:** `scen-c02-noisy-log` | **Scope:** `all_cases=true`
- **Query:** corupt byte partial record 21:46
- **Rationale:** Matches misspelled 'corupt_byte_seq' and malformed timestamp.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-017` | `CASE-2027-102` | `server_access_log` | `en` | **3** | `[ ]` | # Pharmacy inventory terminal log — CASE-2027-102 / Host: PHARM-POS-02 2027-01-05 21:28:11 INFO user=kmenon action=shift_lock result=ok 2027... |
| `bench-v1-doc-007` | `CASE-2027-014` | `server_access_log` | `en` | **0** | `[ ]` | # Server access log excerpt — EV-005 # System: LAB-FS-02 # Timezone: Asia/Kolkata (+05:30) 2027-01-01 18:55:02 INFO user=msen action=login r... |

## `dev-10` [development] — manglish (manglish)
- **Scenario:** `scen-c02-manglish` | **Scope:** `all_cases=true`
- **Query:** arun paranju back door delivery aalu keri
- **Rationale:** Manglish conflicting delivery-person statement.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-019` | `CASE-2027-102` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-102 — തൃശ്ശൂർ ഫാർമസി): രാത്രി 21:50 ഓടെ പിൻവാതിൽ വഴി ഒരു മരുന്ന് വിതരണക്കാരൻ അകത്തേക്ക് കയറിയതായി സെക്യൂരിറ്റി ജീവനക്കാരൻ അര... |
| `bench-v1-doc-020` | `CASE-2027-102` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-102 Manglish note: security guard arun paranju night 21:50-nu back door vazhi delivery aalu keri ennu. pakshe kavya paranju aarum ... |
| `bench-v1-doc-012` | `CASE-2027-102` | `witness_statement` | `en` | **2** | `[ ]` | WITNESS STATEMENT — CASE-2027-102 Witness: Kavya Menon (dispensing clerk), recorded 2027-01-06 08:40. I locked cabinet C-2 before stepping o... |

## `dev-11` [development] — exact_keyword (en)
- **Scenario:** `scen-c03-usb` | **Scope:** `all_cases=true`
- **Query:** USB-17 payroll_q4_2026.tar.gz WS-ACC-09
- **Rationale:** Exact USB drive, archive, and workstation ID.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-021` | `CASE-2027-103` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT — CASE-2027-103 (Kochi Infopark Payroll Office) An automated DLP alert flagged a 480 MB archive (payroll_q4_2026.tar.gz) cop... |
| `bench-v1-doc-025` | `CASE-2027-103` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-103 Workstation WS-ACC-09 and seized companion phone IMEI 356789012345103. Windows USBSTOR registry list... |
| `bench-v1-doc-028` | `CASE-2027-103` | `analyst_note` | `en` | **1** | `[ ]` | ANALYST NOTE — CASE-2027-103 Credential CR-318 opened FIN-DOOR at 00:34:22, while the SMB session authenticated as dmenon from 10.14.8.52. D... |
| `bench-v1-doc-029` | `CASE-2027-103` | `multilingual_statement` | `ml` | **1** | `[ ]` | അനുബന്ധ മൊഴി (CASE-2027-103 — കൊച്ചി): അർദ്ധരാത്രി 12:35-ന് ശേഷം ഓഫീസിന്റെ വാതിൽ തുറന്നിട്ട നിലയിൽ കണ്ടതായി ക്ലീനിംഗ് ജീവനക്കാരൻ സന്തോഷ് പറഞ... |

## `dev-12` [development] — timestamp (en)
- **Scenario:** `scen-c03-timestamp` | **Scope:** `all_cases=true`
- **Query:** 2027-01-09 00:41 bulk read payroll
- **Rationale:** Exact date and time of SMB bulk read.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-027` | `CASE-2027-103` | `server_access_log` | `en` | **3** | `[ ]` | # Payroll file server log — CASE-2027-103 / Host: KOCHI-PAY-01 2027-01-09 00:36:04 INFO user=dmenon action=smb_login src=10.14.8.52 result=s... |
| `bench-v1-doc-021` | `CASE-2027-103` | `incident_report` | `en` | **2** | `[ ]` | INCIDENT REPORT — CASE-2027-103 (Kochi Infopark Payroll Office) An automated DLP alert flagged a 480 MB archive (payroll_q4_2026.tar.gz) cop... |
| `bench-v1-doc-025` | `CASE-2027-103` | `device_examination` | `en` | **1** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-103 Workstation WS-ACC-09 and seized companion phone IMEI 356789012345103. Windows USBSTOR registry list... |

## `dev-13` [development] — paraphrase (en)
- **Scenario:** `scen-c03-paraphrase` | **Scope:** `all_cases=true`
- **Query:** Who disconnected or removed the flash storage after midnight?
- **Rationale:** Paraphrases USBSTOR mount window without naming USB-17.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-025` | `CASE-2027-103` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-103 Workstation WS-ACC-09 and seized companion phone IMEI 356789012345103. Windows USBSTOR registry list... |
| `bench-v1-doc-021` | `CASE-2027-103` | `incident_report` | `en` | **2** | `[ ]` | INCIDENT REPORT — CASE-2027-103 (Kochi Infopark Payroll Office) An automated DLP alert flagged a 480 MB archive (payroll_q4_2026.tar.gz) cop... |
| `bench-v1-doc-023` | `CASE-2027-103` | `cctv_summary` | `en` | **1** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-103 / Camera: CAM-FIN-01 Interval: 2027-01-09 00:20–01:05. Reviewer: Analyst R. Devi. At 00:38 a person wear... |
| `bench-v1-doc-024` | `CASE-2027-103` | `access_control` | `en` | **1** | `[ ]` | timestamp,door_id,credential_id,event,result,source 2027-01-08T18:32:10+05:30,FIN-DOOR,CR-305,EXIT,GRANTED,ctrl-kochi-1 2027-01-09T00:34:22+... |

## `dev-14` [development] — cross_language_ml (ml)
- **Scenario:** `scen-c03-ml-cross` | **Scope:** `all_cases=true`
- **Query:** രാത്രി പേറോൾ ഡാറ്റ പകർത്തിയ സംഭവം
- **Rationale:** Malayalam query retrieving English and Malayalam payroll theft records.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-021` | `CASE-2027-103` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT — CASE-2027-103 (Kochi Infopark Payroll Office) An automated DLP alert flagged a 480 MB archive (payroll_q4_2026.tar.gz) cop... |
| `bench-v1-doc-029` | `CASE-2027-103` | `multilingual_statement` | `ml` | **3** | `[ ]` | അനുബന്ധ മൊഴി (CASE-2027-103 — കൊച്ചി): അർദ്ധരാത്രി 12:35-ന് ശേഷം ഓഫീസിന്റെ വാതിൽ തുറന്നിട്ട നിലയിൽ കണ്ടതായി ക്ലീനിംഗ് ജീവനക്കാരൻ സന്തോഷ് പറഞ... |
| `bench-v1-doc-027` | `CASE-2027-103` | `server_access_log` | `en` | **2** | `[ ]` | # Payroll file server log — CASE-2027-103 / Host: KOCHI-PAY-01 2027-01-09 00:36:04 INFO user=dmenon action=smb_login src=10.14.8.52 result=s... |
| `bench-v1-doc-030` | `CASE-2027-103` | `manglish_statement` | `manglish` | **2** | `[ ]` | CASE-2027-103 chat excerpt (Manglish): kochi office-il midnight 00:40-nu computer fan odunnathu kettirunnu. payroll file usb-17-il copy chey... |

## `dev-15` [development] — provenance (en)
- **Scenario:** `scen-c03-custody` | **Scope:** `all_cases=true`
- **Query:** Faraday bag FB-12 phone IMEI 356789012345103
- **Rationale:** Custody entry for Faraday-bagged phone.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-026` | `CASE-2027-103` | `chain_of_custody` | `en` | **3** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes KC-EV-01,Bit-stream image of WS-ACC-09 NVMe,2027-01-09 10:30,V K... |
| `bench-v1-doc-025` | `CASE-2027-103` | `device_examination` | `en` | **2** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-103 Workstation WS-ACC-09 and seized companion phone IMEI 356789012345103. Windows USBSTOR registry list... |
| `bench-v1-doc-055` | `CASE-2027-106` | `device_examination` | `en` | **0** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-106 Missing tablet TAB-HOSP-62, cellular IMEI 356789012345106. Last MDM beacon checked in from Ward-B AP... |

## `dev-16` [development] — provenance (en)
- **Scenario:** `scen-c04-seal` | **Scope:** `all_cases=true`
- **Query:** cracked wax tamper seal SEAL-EX-04 HDD-EX-04
- **Rationale:** Broken wax seal custody record.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-036` | `CASE-2027-104` | `chain_of_custody` | `en` | **3** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes KZ-EV-01,External drive HDD-EX-04,2027-01-14 11:55,S Joseph,dama... |
| `bench-v1-doc-031` | `CASE-2027-104` | `incident_report` | `en` | **2** | `[ ]` | INCIDENT REPORT — CASE-2027-104 (Kozhikode Engineering College Exam Cell) Sealed external drive HDD-EX-04 containing encrypted semester ques... |
| `bench-v1-doc-040` | `CASE-2027-104` | `manglish_statement` | `manglish` | **1** | `[ ]` | CASE-2027-104 Manglish note: exam cell print room-il morning 06:20-nu copier sound kettu ennu watcher rajesh paranju. SEAL-EX-04 broken aayi... |

## `dev-17` [development] — noisy_incomplete (en)
- **Scenario:** `scen-c04-ocr-noise` | **Scope:** `all_cases=true`
- **Query:** HDD-EX-O4 PRINT-SRV-O4 thermal sticker
- **Rationale:** O/0 optical ambiguity on smudged thermal label.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-035` | `CASE-2027-104` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-104 Encrypted external drive HDD-EX-04 (label reads HDD-EX-O4 on smudged thermal sticker). SMART power-o... |
| `bench-v1-doc-038` | `CASE-2027-104` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-104 Thermal label shows O/0 visual confusion on HDD-EX-04. Spool job QP-SEM6 (14 pages) corresponds chronologically... |
| `bench-v1-doc-005` | `CASE-2027-014` | `device_examination` | `en` | **0** | `[ ]` | DEVICE EXAMINATION NOTE — EV-004 Case: CASE-2027-014 Device: NB-LT-044 (reported missing; reference image and prior inventory metadata only)... |

## `dev-18` [development] — timestamp (en)
- **Scenario:** `scen-c04-print-time` | **Scope:** `all_cases=true`
- **Query:** 2027-01-14 06:21:08 print job QP-SEM6
- **Rationale:** Timestamp of unauthorized exam paper printing.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-037` | `CASE-2027-104` | `server_access_log` | `en` | **3** | `[ ]` | # Exam print server log — CASE-2027-104 / Host: PRINT-SRV-04 2027-01-14 06:19:41 INFO user=exam_ops action=unlock_spooler 2027-01-14 06:21:0... |
| `bench-v1-doc-035` | `CASE-2027-104` | `device_examination` | `en` | **2** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-104 Encrypted external drive HDD-EX-04 (label reads HDD-EX-O4 on smudged thermal sticker). SMART power-o... |
| `bench-v1-doc-038` | `CASE-2027-104` | `analyst_note` | `en` | **1** | `[ ]` | ANALYST NOTE — CASE-2027-104 Thermal label shows O/0 visual confusion on HDD-EX-04. Spool job QP-SEM6 (14 pages) corresponds chronologically... |

## `dev-19` [development] — multilingual (ml)
- **Scenario:** `scen-c04-ml-conflict` | **Scope:** `all_cases=true`
- **Query:** പരീക്ഷാ പ്രിന്റ് റൂമിൽ രാവിലെ ശബ്ദം കേട്ട വൈരുദ്ധ്യ മൊഴി
- **Rationale:** Conflicting morning copier sound accounts in Malayalam.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-039` | `CASE-2027-104` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-104 — കോഴിക്കോട്): പരീക്ഷാ പ്രിന്റ് റൂമിലെ ഫോട്ടോകോപ്പി മെഷീൻ രാവിലെ 6:20-ന് പ്രവർത്തിച്ചതിന്റെ ശബ്ദം കേട്ടതായി ഹോസ്റ്റൽ വാച... |
| `bench-v1-doc-040` | `CASE-2027-104` | `manglish_statement` | `manglish` | **2** | `[ ]` | CASE-2027-104 Manglish note: exam cell print room-il morning 06:20-nu copier sound kettu ennu watcher rajesh paranju. SEAL-EX-04 broken aayi... |
| `bench-v1-doc-032` | `CASE-2027-104` | `witness_statement` | `en` | **1** | `[ ]` | WITNESS STATEMENT — CASE-2027-104 Witness: Dr. Priya Krishnan (exam superintendent), recorded 2027-01-14 10:00. The print room safe was lock... |

## `dev-20` [development] — metadata_filter (en)
- **Scenario:** `scen-c04-scoped` | **Scope:** `case_id=bench-v1-case-04`
- **Query:** lanyard badge manila envelope print room
- **Rationale:** Case-scoped CCTV summary lookup.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-033` | `CASE-2027-104` | `cctv_summary` | `en` | **3** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-104 / Camera: CAM-EXAM-02 Window: 2027-01-14 06:00–07:00. Reviewer: Analyst T. Mathew. At 06:18 a person app... |
| `bench-v1-doc-034` | `CASE-2027-104` | `access_control` | `en` | **1** | `[ ]` | timestamp,door_id,credential_id,event,result,source 2027-01-13T20:02:14+05:30,EXAM-PRINT,CR-401,EXIT,GRANTED,exam-ctrl 2027-01-14T06:14:55+0... |
| `bench-v1-doc-013` | `CASE-2027-102` | `cctv_summary` | `en` | **0** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-102 / Camera: CAM-PH-03 Review window: 2027-01-05 21:15–22:20 (+05:30). Reviewer: Analyst S. Pillai. At 21:4... |

## `dev-21` [development] — semantic (en)
- **Scenario:** `scen-c05-weight` | **Scope:** `all_cases=true`
- **Query:** parcel weight increased from 4.2 kg to 6.9 kg swap
- **Rationale:** Evidence of parcel substitution via weigh-scale jump.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-045` | `CASE-2027-105` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-105 Weigh-scale terminal WS-DOCK-3 log shows parcel gross weight 4.2 kg at 14:42 and re-weighed manifest... |
| `bench-v1-doc-047` | `CASE-2027-105` | `server_access_log` | `en` | **3** | `[ ]` | # Depot WMS server log — CASE-2027-105 / Host: ALP-WMS-01 2027-01-18 14:42:15 INFO user=hbabu action=label_print id=SEAL-WH-505 weight_kg=4.... |
| `bench-v1-doc-048` | `CASE-2027-105` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-105 Duplicate reprint of SEAL-WH-505 explains how the outer cardboard appeared intact despite content substitution.... |
| `bench-v1-doc-041` | `CASE-2027-105` | `incident_report` | `en` | **1** | `[ ]` | INCIDENT REPORT — CASE-2027-105 (Alappuzha Medical Depot) Outbound crate intended to hold portable diagnostic scanner MED-SC-55 arrived at t... |

## `dev-22` [development] — provenance (en)
- **Scenario:** `scen-c05-reprint` | **Scope:** `all_cases=true`
- **Query:** duplicate seal reprint SEAL-WH-505
- **Rationale:** Explains how outer seal looked intact.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-048` | `CASE-2027-105` | `analyst_note` | `en` | **3** | `[ ]` | ANALYST NOTE — CASE-2027-105 Duplicate reprint of SEAL-WH-505 explains how the outer cardboard appeared intact despite content substitution.... |
| `bench-v1-doc-045` | `CASE-2027-105` | `device_examination` | `en` | **2** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-105 Weigh-scale terminal WS-DOCK-3 log shows parcel gross weight 4.2 kg at 14:42 and re-weighed manifest... |
| `bench-v1-doc-047` | `CASE-2027-105` | `server_access_log` | `en` | **2** | `[ ]` | # Depot WMS server log — CASE-2027-105 / Host: ALP-WMS-01 2027-01-18 14:42:15 INFO user=hbabu action=label_print id=SEAL-WH-505 weight_kg=4.... |
| `bench-v1-doc-046` | `CASE-2027-105` | `chain_of_custody` | `en` | **1** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes AL-EV-01,Returned crate and scrap tiles,2027-01-18 18:10,J Thoma... |

## `dev-23` [development] — contradictory_evidence (en)
- **Scenario:** `scen-c05-van-conflict` | **Scope:** `all_cases=true`
- **Query:** KL-04-T-8821 van arrival time discrepancy bay-03
- **Rationale:** Driver claims 15:30 vs dock log 15:09.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-049` | `CASE-2027-105` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-105 — ആലപ്പുഴ): വാൻ KL-04-T-8821 മൂന്നു മണിക്ക് ശേഷം ബേ-03-ലേക്ക് വന്നതായി ഡ്രൈവർ സുനിൽ പറയുന്നു. എന്നാൽ ഹരീഷ് ബാബു 15:05-നാ... |
| `bench-v1-doc-050` | `CASE-2027-105` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-105 Manglish note: driver sunil paranju van KL-04-T-8821 15:30-nu aanu bay-03-il vannathu. pakshe dock record 15:09 kaanikkunnu. w... |
| `bench-v1-doc-042` | `CASE-2027-105` | `witness_statement` | `en` | **2** | `[ ]` | WITNESS STATEMENT — CASE-2027-105 Witness: Harish Babu (dispatch supervisor), recorded 2027-01-18 17:10. I verified scanner MED-SC-55 inside... |
| `bench-v1-doc-044` | `CASE-2027-105` | `access_control` | `en` | **2** | `[ ]` | timestamp,door_id,credential_id,event,result,source 2027-01-18T14:41:02+05:30,BAY-03,CR-501,EXIT,GRANTED,dock-ctrl 2027-01-18T15:09:44+05:30... |

## `dev-24` [development] — manglish (manglish)
- **Scenario:** `scen-c05-manglish` | **Scope:** `all_cases=true`
- **Query:** driver sunil paranju van bay-03-il vannathu
- **Rationale:** Manglish witness statement about van arrival.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-050` | `CASE-2027-105` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-105 Manglish note: driver sunil paranju van KL-04-T-8821 15:30-nu aanu bay-03-il vannathu. pakshe dock record 15:09 kaanikkunnu. w... |
| `bench-v1-doc-049` | `CASE-2027-105` | `multilingual_statement` | `ml` | **2** | `[ ]` | മൊഴി (CASE-2027-105 — ആലപ്പുഴ): വാൻ KL-04-T-8821 മൂന്നു മണിക്ക് ശേഷം ബേ-03-ലേക്ക് വന്നതായി ഡ്രൈവർ സുനിൽ പറയുന്നു. എന്നാൽ ഹരീഷ് ബാബു 15:05-നാ... |
| `bench-v1-doc-042` | `CASE-2027-105` | `witness_statement` | `en` | **1** | `[ ]` | WITNESS STATEMENT — CASE-2027-105 Witness: Harish Babu (dispatch supervisor), recorded 2027-01-18 17:10. I verified scanner MED-SC-55 inside... |

## `dev-25` [development] — noisy_incomplete (en)
- **Scenario:** `scen-c05-noisy` | **Scope:** `all_cases=true`
- **Query:** wms sync timeout 15:20 scanner MED-SC-55
- **Rationale:** Truncated WMS sync timeout log line.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-047` | `CASE-2027-105` | `server_access_log` | `en` | **3** | `[ ]` | # Depot WMS server log — CASE-2027-105 / Host: ALP-WMS-01 2027-01-18 14:42:15 INFO user=hbabu action=label_print id=SEAL-WH-505 weight_kg=4.... |
| `bench-v1-doc-041` | `CASE-2027-105` | `incident_report` | `en` | **1** | `[ ]` | INCIDENT REPORT — CASE-2027-105 (Alappuzha Medical Depot) Outbound crate intended to hold portable diagnostic scanner MED-SC-55 arrived at t... |

## `test-01` [test] — exact_keyword (en)
- **Scenario:** `scen-c06-imei` | **Scope:** `all_cases=true`
- **Query:** TAB-HOSP-62 IMEI 356789012345106
- **Rationale:** Exact tablet ID and cellular IMEI.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-055` | `CASE-2027-106` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-106 Missing tablet TAB-HOSP-62, cellular IMEI 356789012345106. Last MDM beacon checked in from Ward-B AP... |
| `bench-v1-doc-051` | `CASE-2027-106` | `incident_report` | `en` | **2** | `[ ]` | INCIDENT REPORT — CASE-2027-106 (Kollam District Hospital) Encrypted clinical triage tablet TAB-HOSP-62 disappeared from records room MED-RE... |
| `bench-v1-doc-057` | `CASE-2027-106` | `server_access_log` | `en` | **1** | `[ ]` | # Hospital EMR sync log — CASE-2027-106 / Host: KLM-EMR-02 2027-01-22 02:15:12 INFO device=TAB-HOSP-62 action=sync_start patients=14 2027-01... |
| `bench-v1-doc-025` | `CASE-2027-103` | `device_examination` | `en` | **0** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-103 Workstation WS-ACC-09 and seized companion phone IMEI 356789012345103. Windows USBSTOR registry list... |

## `test-02` [test] — provenance (en)
- **Scenario:** `scen-c06-seal` | **Scope:** `all_cases=true`
- **Query:** torn evidence pouch seal SEAL-HO-606
- **Rationale:** Torn evidence pouch seal on KL-EV-03.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-056` | `CASE-2027-106` | `chain_of_custody` | `en` | **3** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes KL-EV-01,Charging dock and USB-C lead,2027-01-22 09:10,M Thomas,... |
| `bench-v1-doc-058` | `CASE-2027-106` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-106 This summary mirrors the missing-device facts of the incident report and must not be treated as independent evi... |
| `bench-v1-doc-006` | `CASE-2027-014` | `chain_of_custody` | `en` | **0** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes EV-001,Door access-control export,2027-01-02 08:30,K Thomas,inta... |

## `test-03` [test] — multilingual (ml)
- **Scenario:** `scen-c06-ml-light` | **Scope:** `all_cases=true`
- **Query:** രാത്രി റെക്കോർഡ്സ് റൂമിൽ ലൈറ്റ് കണ്ട മൊഴി
- **Rationale:** Ward boy vs nurse conflicting recollections in Malayalam.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-059` | `CASE-2027-106` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-106 — കൊല്ലം ആശുപത്രി): രാത്രി 2:15-ന് റെക്കോർഡ്സ് റൂമിൽ ലൈറ്റ് തെളിഞ്ഞിരുന്നതായി വാർഡ് ബോയ് ബിനു പറഞ്ഞു. എന്നാൽ നഴ്സ് ലത വർ... |
| `bench-v1-doc-060` | `CASE-2027-106` | `manglish_statement` | `manglish` | **2** | `[ ]` | CASE-2027-106 Manglish note: ward boy binu paranju 02:15-nu MED-REC-2 room-il light kandu, laundry bag vechu oraal nadannu. pakshe nurse lat... |
| `bench-v1-doc-052` | `CASE-2027-106` | `witness_statement` | `en` | **1** | `[ ]` | WITNESS STATEMENT — CASE-2027-106 Witness: Nurse Latha Varma, recorded 2027-01-22 07:15. I docked TAB-HOSP-62 at 22:55 and double-checked th... |

## `test-04` [test] — manglish (manglish)
- **Scenario:** `scen-c06-manglish` | **Scope:** `all_cases=true`
- **Query:** binu paranju MED-REC-2 light kandu laundry bag
- **Rationale:** Manglish statement about laundry bag and light.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-060` | `CASE-2027-106` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-106 Manglish note: ward boy binu paranju 02:15-nu MED-REC-2 room-il light kandu, laundry bag vechu oraal nadannu. pakshe nurse lat... |
| `bench-v1-doc-053` | `CASE-2027-106` | `cctv_summary` | `en` | **2** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-106 / Camera: CAM-REC-06 Review window: 2027-01-22 02:00–02:45. Reviewer: Analyst A. Roy. At 02:14 a scrub-c... |
| `bench-v1-doc-059` | `CASE-2027-106` | `multilingual_statement` | `ml` | **2** | `[ ]` | മൊഴി (CASE-2027-106 — കൊല്ലം ആശുപത്രി): രാത്രി 2:15-ന് റെക്കോർഡ്സ് റൂമിൽ ലൈറ്റ് തെളിഞ്ഞിരുന്നതായി വാർഡ് ബോയ് ബിനു പറഞ്ഞു. എന്നാൽ നഴ്സ് ലത വർ... |

## `test-05` [test] — timestamp (en)
- **Scenario:** `scen-c06-timestamp` | **Scope:** `all_cases=true`
- **Query:** 2027-01-22 02:19:52 unexpected disconnect
- **Rationale:** Exact timestamp of tablet MDM disconnect.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-057` | `CASE-2027-106` | `server_access_log` | `en` | **3** | `[ ]` | # Hospital EMR sync log — CASE-2027-106 / Host: KLM-EMR-02 2027-01-22 02:15:12 INFO device=TAB-HOSP-62 action=sync_start patients=14 2027-01... |
| `bench-v1-doc-055` | `CASE-2027-106` | `device_examination` | `en` | **2** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-106 Missing tablet TAB-HOSP-62, cellular IMEI 356789012345106. Last MDM beacon checked in from Ward-B AP... |

## `test-06` [test] — exact_keyword (en)
- **Scenario:** `scen-c07-key` | **Scope:** `all_cases=true`
- **Query:** KEY-ATM-07 missing dual-custody key VV-01
- **Rationale:** Exact missing ATM fascia key.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-061` | `CASE-2027-107` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT — CASE-2027-107 (Kannur Branch ATM Vestibule) Dual-custody fascia key KEY-ATM-07 was reported missing after morning vendor s... |
| `bench-v1-doc-062` | `CASE-2027-107` | `witness_statement` | `en` | **2** | `[ ]` | WITNESS STATEMENT — CASE-2027-107 Witness: Manoj K (branch teller), recorded 2027-01-25 11:55. I handed the sealed key envelope to the techn... |
| `bench-v1-doc-070` | `CASE-2027-107` | `manglish_statement` | `manglish` | **1** | `[ ]` | CASE-2027-107 Manglish note: technician paranju KEY-ATM-07 return cheythu ennu, pakshe teller manoj paranju safe-il illa. 08:47 muthal 08:51... |

## `test-07` [test] — provenance (en)
- **Scenario:** `scen-c07-hash` | **Scope:** `all_cases=true`
- **Query:** SHA-256 mismatch diagnostic export KN-EV-02
- **Rationale:** Actual one-nibble SHA-256 mismatch.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-065` | `CASE-2027-107` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-107 ATM service laptop SVC-KNR-07 examined offline. Exported diagnostic log SHA-256 differs from the ema... |
| `bench-v1-doc-068` | `CASE-2027-107` | `analyst_note` | `en` | **3** | `[ ]` | ANALYST NOTE — CASE-2027-107 One-nibble SHA-256 mismatch (...def vs ...dee) on KN-EV-02 diagnostic manifest indicates either transcription t... |
| `bench-v1-doc-066` | `CASE-2027-107` | `chain_of_custody` | `en` | **1** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes KN-EV-01,Key register paper ledger,2027-01-25 13:20,S Menon,inta... |
| `bench-v1-doc-005` | `CASE-2027-014` | `device_examination` | `en` | **0** | `[ ]` | DEVICE EXAMINATION NOTE — EV-004 Case: CASE-2027-014 Device: NB-LT-044 (reported missing; reference image and prior inventory metadata only)... |

## `test-08` [test] — paraphrase (en)
- **Scenario:** `scen-c07-blackout` | **Scope:** `all_cases=true`
- **Query:** Why is there a gap in vestibule video recording?
- **Rationale:** Paraphrases UPS failover camera blackout.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-063` | `CASE-2027-107` | `cctv_summary` | `en` | **3** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-107 / Camera: CAM-VB-01 Interval: 2027-01-25 08:30–09:15. Reviewer: Analyst D. Nair. Camera feed suffered a ... |
| `bench-v1-doc-067` | `CASE-2027-107` | `server_access_log` | `en` | **2** | `[ ]` | # ATM telemetry gateway log — CASE-2027-107 / Host: KNR-ATM-GW 2027-01-25 08:44:02 INFO atm=VV-01 event=fascia_open sensor=door_1 2027-01-25... |
| `bench-v1-doc-066` | `CASE-2027-107` | `chain_of_custody` | `en` | **1** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes KN-EV-01,Key register paper ledger,2027-01-25 13:20,S Menon,inta... |

## `test-09` [test] — contradictory_evidence (en)
- **Scenario:** `scen-c07-conflict` | **Scope:** `all_cases=true`
- **Query:** technician says ATM key returned teller disagrees
- **Rationale:** Contradiction between technician and teller.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-069` | `CASE-2027-107` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-107 — കണ്ണൂർ എടിഎം): സർവീസ് ടെക്നീഷ്യൻ താക്കോൽ KEY-ATM-07 8:55-ന് കൗണ്ടറിൽ തിരികെ വെച്ചതായി അയാൾ അവകാശപ്പെട്ടു. എന്നാൽ ടെല്ല... |
| `bench-v1-doc-070` | `CASE-2027-107` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-107 Manglish note: technician paranju KEY-ATM-07 return cheythu ennu, pakshe teller manoj paranju safe-il illa. 08:47 muthal 08:51... |
| `bench-v1-doc-062` | `CASE-2027-107` | `witness_statement` | `en` | **2** | `[ ]` | WITNESS STATEMENT — CASE-2027-107 Witness: Manoj K (branch teller), recorded 2027-01-25 11:55. I handed the sealed key envelope to the techn... |

## `test-10` [test] — metadata_filter (en)
- **Scenario:** `scen-c07-scoped` | **Scope:** `case_id=bench-v1-case-07`
- **Query:** denied entry VV-01 CR-712
- **Rationale:** Case-scoped denied vestibule badge event.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-064` | `CASE-2027-107` | `access_control` | `en` | **3** | `[ ]` | timestamp,door_id,credential_id,event,result,source 2027-01-25T08:43:19+05:30,VV-01,CR-707,ENTRY,GRANTED,bank-ctrl-7 2027-01-25T08:52:06+05:... |
| `bench-v1-doc-014` | `CASE-2027-102` | `access_control` | `en` | **0** | `[ ]` | timestamp,door_id,credential_id,event,result,source 2027-01-05T20:01:12+05:30,PH-DISP,CR-209,ENTRY,GRANTED,keypad-P2 2027-01-05T21:40:18+05:... |

## `test-11` [test] — exact_keyword (en)
- **Scenario:** `scen-c08-rfid` | **Scope:** `all_cases=true`
- **Query:** CNTR-PK-88 fake RFID tag 0000-88-FAKE
- **Rationale:** Exact counterfeit RFID tag EPC.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-075` | `CASE-2027-108` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-108 Handheld RFID seal reader RF-PK-08. Stored tag dump lists SEAL-ICD-808 scanned at 10:31, followed by... |
| `bench-v1-doc-077` | `CASE-2027-108` | `server_access_log` | `en` | **3** | `[ ]` | # ICD weigh-bridge server log — CASE-2027-108 / Host: PKD-WB-04 2027-01-29 10:32:08 INFO cntr=CNTR-PK-88 seal=SEAL-ICD-808 tons=18.4 2027-01... |
| `bench-v1-doc-078` | `CASE-2027-108` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-108 RFID read at 11:26:49 confirms tag swap happened while container CNTR-PK-88 was hidden by the utility tractor. ... |

## `test-12` [test] — semantic (en)
- **Scenario:** `scen-c08-sightline` | **Scope:** `all_cases=true`
- **Query:** What blocked the rear doors during container stop?
- **Rationale:** Utility tractor obscuring rear container doors.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-073` | `CASE-2027-108` | `cctv_summary` | `en` | **3** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-108 / Camera: CAM-GT-04 Window: 2027-01-29 11:00–11:45. Reviewer: Analyst H. Iqbal. Container CNTR-PK-88 sta... |
| `bench-v1-doc-078` | `CASE-2027-108` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-108 RFID read at 11:26:49 confirms tag swap happened while container CNTR-PK-88 was hidden by the utility tractor. ... |
| `bench-v1-doc-043` | `CASE-2027-105` | `cctv_summary` | `en` | **0** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-105 / Camera: CAM-BAY-03 Interval: 2027-01-18 14:55–15:35. Reviewer: Analyst P. George. At 15:12 a white del... |

## `test-13` [test] — noisy_incomplete (en)
- **Scenario:** `scen-c08-noisy` | **Scope:** `all_cases=true`
- **Query:** serial bridge garbled 11:31 weigh-bridge
- **Rationale:** Garbled weigh-bridge timestamp log line.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-077` | `CASE-2027-108` | `server_access_log` | `en` | **3** | `[ ]` | # ICD weigh-bridge server log — CASE-2027-108 / Host: PKD-WB-04 2027-01-29 10:32:08 INFO cntr=CNTR-PK-88 seal=SEAL-ICD-808 tons=18.4 2027-01... |
| `bench-v1-doc-076` | `CASE-2027-108` | `chain_of_custody` | `en` | **1** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes PK-EV-01,Counterfeit plastic seal tag,2027-01-29 15:35,G Menon,i... |

## `test-14` [test] — cross_language_ml (ml)
- **Scenario:** `scen-c08-ml-cross` | **Scope:** `all_cases=true`
- **Query:** കണ്ടെയ്നർ വ്യാജ സീൽ മാറ്റിയ വിവരം
- **Rationale:** Malayalam query matching English and Malayalam seal-swap records.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-071` | `CASE-2027-108` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT — CASE-2027-108 (Palakkad Inland Container Depot) High-security bolt seal SEAL-ICD-808 on freight container CNTR-PK-88 was f... |
| `bench-v1-doc-079` | `CASE-2027-108` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-108 — പാലക്കാട് ഐസിഡി): കണ്ടെയ്നർ CNTR-PK-88 ലെയ്ൻ 3-ൽ നിർത്തിയ സമയത്ത് ആരും പിൻവാതിൽ തുറന്നില്ലെന്ന് ഡ്രൈവർ മാർട്ടിൻ പറയുന്... |
| `bench-v1-doc-072` | `CASE-2027-108` | `witness_statement` | `en` | **2** | `[ ]` | WITNESS STATEMENT — CASE-2027-108 Witness: Inspector Fathima Rahman, recorded 2027-01-29 14:40. The bolt seal matched manifest number SEAL-I... |
| `bench-v1-doc-080` | `CASE-2027-108` | `manglish_statement` | `manglish` | **2** | `[ ]` | CASE-2027-108 Manglish note: driver martin paranju lane 3-il aarum container door thurannilla. pakshe RFID log 11:26-nu fake tag kaanikkunnu... |

## `test-15` [test] — provenance (en)
- **Scenario:** `scen-c08-custody` | **Scope:** `all_cases=true`
- **Query:** counterfeit plastic seal tag tamper-evident sleeve
- **Rationale:** Custody entry for recovered fake seal.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-076` | `CASE-2027-108` | `chain_of_custody` | `en` | **3** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes PK-EV-01,Counterfeit plastic seal tag,2027-01-29 15:35,G Menon,i... |
| `bench-v1-doc-071` | `CASE-2027-108` | `incident_report` | `en` | **1** | `[ ]` | INCIDENT REPORT — CASE-2027-108 (Palakkad Inland Container Depot) High-security bolt seal SEAL-ICD-808 on freight container CNTR-PK-88 was f... |

## `test-16` [test] — exact_keyword (en)
- **Scenario:** `scen-c09-patch` | **Scope:** `all_cases=true`
- **Query:** PP-KT-09 CAB-F-09 cut fiber jumpers
- **Rationale:** Exact fiber patch panel and cabinet.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-081` | `CASE-2027-109` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT — CASE-2027-109 (Kottayam Municipal Network Hub) Six uplink jumpers on fiber patch panel PP-KT-09 inside cabinet CAB-F-09 we... |
| `bench-v1-doc-085` | `CASE-2027-109` | `device_examination` | `en` | **2** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-109 Severed LC-duplex patch cords from panel PP-KT-09 show 45-degree clean blade cuts, inconsistent with... |
| `bench-v1-doc-086` | `CASE-2027-109` | `chain_of_custody` | `en` | **1** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes KT-EV-01,Six cut fiber jumpers from PP-KT-09,2027-02-03 08:25,S ... |

## `test-17` [test] — timestamp (en)
- **Scenario:** `scen-c09-timestamp` | **Scope:** `all_cases=true`
- **Query:** 2027-02-03 03:11:28 link_down SFP-12
- **Rationale:** Exact timestamp of SNMP loss-of-signal trap.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-087` | `CASE-2027-109` | `server_access_log` | `en` | **3** | `[ ]` | # Municipal SNMP trap log — CASE-2027-109 / Host: KTM-NMS-01 2027-02-03 03:11:28 CRIT node=CAB-F-09 port=SFP-12 trap=link_down reason=los 20... |
| `bench-v1-doc-088` | `CASE-2027-109` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-109 Time alignment between badge CR-909 entry (03:04:11) and SNMP loss-of-signal (03:11:28) is exact. Evidence pouc... |
| `bench-v1-doc-083` | `CASE-2027-109` | `cctv_summary` | `en` | **1** | `[ ]` | CCTV REVIEW SUMMARY — CASE-2027-109 / Camera: CAM-HUB-09 Interval: 2027-02-03 02:55–03:30. Reviewer: Analyst K. Nair. At 03:08 a figure wear... |

## `test-18` [test] — manglish (manglish)
- **Scenario:** `scen-c09-manglish` | **Scope:** `all_cases=true`
- **Query:** jose paranju white car 03:00 muni hub
- **Rationale:** Manglish neighbor sighting contradicting contractor.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-089` | `CASE-2027-109` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-109 — കോട്ടയം): പുലർച്ചെ 3 മണിക്ക് ഒരു വെളുത്ത കാർ കെട്ടിടത്തിന് പുറത്ത് നിർത്തിയതായി അയൽവാസി ജോസ് പറഞ്ഞു. എന്നാൽ കരാറുകാരൻ ... |
| `bench-v1-doc-090` | `CASE-2027-109` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-109 Manglish note: neighbor jose paranju 03:00-nu white car muni hub munpil ninnu. pakshe contractor vineeth paranju night avide a... |
| `bench-v1-doc-082` | `CASE-2027-109` | `witness_statement` | `en` | **1** | `[ ]` | WITNESS STATEMENT — CASE-2027-109 Witness: Vineeth Thomas (contractor), recorded 2027-02-03 06:40. I left the municipal fiber hub at 21:00 o... |

## `test-19` [test] — provenance (en)
- **Scenario:** `scen-c09-seal` | **Scope:** `all_cases=true`
- **Query:** SEAL-KT-909 peeled pouch latent lift
- **Rationale:** Chain-of-custody defect on peeled seal pouch.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-086` | `CASE-2027-109` | `chain_of_custody` | `en` | **3** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes KT-EV-01,Six cut fiber jumpers from PP-KT-09,2027-02-03 08:25,S ... |
| `bench-v1-doc-088` | `CASE-2027-109` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-109 Time alignment between badge CR-909 entry (03:04:11) and SNMP loss-of-signal (03:11:28) is exact. Evidence pouc... |

## `test-20` [test] — paraphrase (en)
- **Scenario:** `scen-c09-paraphrase` | **Scope:** `all_cases=true`
- **Query:** Were the optical cables damaged deliberately or by bending?
- **Rationale:** Paraphrases 45-degree clean blade cuts vs accidental bending.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-085` | `CASE-2027-109` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-109 Severed LC-duplex patch cords from panel PP-KT-09 show 45-degree clean blade cuts, inconsistent with... |
| `bench-v1-doc-081` | `CASE-2027-109` | `incident_report` | `en` | **1** | `[ ]` | INCIDENT REPORT — CASE-2027-109 (Kottayam Municipal Network Hub) Six uplink jumpers on fiber patch panel PP-KT-09 inside cabinet CAB-F-09 we... |

## `test-21` [test] — exact_keyword (en)
- **Scenario:** `scen-c10-logger` | **Scope:** `all_cases=true`
- **Query:** TMP-LG-10 swapped with TMP-LG-99 CR-C3
- **Rationale:** Exact logger serial swap.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-091` | `CASE-2027-110` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT — CASE-2027-110 (Malappuram Cold-Storage Annex) Cold room CR-C3 temperature logger TMP-LG-10 was swapped with an uncalibrate... |
| `bench-v1-doc-095` | `CASE-2027-110` | `device_examination` | `en` | **3** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-110 Seized substitute logger reports serial TMP-LG-99 instead of registered TMP-LG-10. Internal EEPROM h... |
| `bench-v1-doc-097` | `CASE-2027-110` | `server_access_log` | `en` | **2** | `[ ]` | # Cold-chain telemetry log — CASE-2027-110 / Host: MLP-COLD-01 2027-02-07 04:10:00 INFO room=CR-C3 sensor=TMP-LG-10 temp_c=3.9 2027-02-07 04... |
| `bench-v1-doc-098` | `CASE-2027-110` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-110 Analog recorder (MP-EV-02) shows temperature rising to 11.5 C after 04:15 while telemetry switched from TMP-LG-... |

## `test-22` [test] — contradictory_evidence (en)
- **Scenario:** `scen-c10-alarm-conflict` | **Scope:** `all_cases=true`
- **Query:** guard heard compressor alarm supervisor denies
- **Rationale:** Conflicting compressor alarm accounts.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-099` | `CASE-2027-110` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-110 — മലപ്പുറം കോൾഡ് സ്റ്റോറേജ്): പുലർച്ചെ 4:15-ന് കംപ്രസർ അലാറം കേട്ടതായി ഗാർഡ് മുഹമ്മദ് പറഞ്ഞു. എന്നാൽ ഷിഫ്റ്റ് സൂപ്പർവൈസർ... |
| `bench-v1-doc-100` | `CASE-2027-110` | `manglish_statement` | `manglish` | **3** | `[ ]` | CASE-2027-110 Manglish note: guard muhammed paranju 04:15-nu compressor alarm kettu ennu. pakshe razak ali paranju alarm undayilla. CR-C3 te... |
| `bench-v1-doc-092` | `CASE-2027-110` | `witness_statement` | `en` | **2** | `[ ]` | WITNESS STATEMENT — CASE-2027-110 Witness: Shift Supervisor Razak Ali, recorded 2027-02-07 09:00. The analog thermometer read 3.8 C during m... |

## `test-23` [test] — cross_language_ml (ml)
- **Scenario:** `scen-c10-ml-temp` | **Scope:** `all_cases=true`
- **Query:** വാക്സിൻ കോൾഡ് റൂമിലെ താപനില ലോഗർ മാറ്റിയത്
- **Rationale:** Malayalam cross-language query for cold-storage logger swap.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-091` | `CASE-2027-110` | `incident_report` | `en` | **3** | `[ ]` | INCIDENT REPORT — CASE-2027-110 (Malappuram Cold-Storage Annex) Cold room CR-C3 temperature logger TMP-LG-10 was swapped with an uncalibrate... |
| `bench-v1-doc-099` | `CASE-2027-110` | `multilingual_statement` | `ml` | **3** | `[ ]` | മൊഴി (CASE-2027-110 — മലപ്പുറം കോൾഡ് സ്റ്റോറേജ്): പുലർച്ചെ 4:15-ന് കംപ്രസർ അലാറം കേട്ടതായി ഗാർഡ് മുഹമ്മദ് പറഞ്ഞു. എന്നാൽ ഷിഫ്റ്റ് സൂപ്പർവൈസർ... |
| `bench-v1-doc-095` | `CASE-2027-110` | `device_examination` | `en` | **2** | `[ ]` | DEVICE EXAMINATION NOTE — CASE-2027-110 Seized substitute logger reports serial TMP-LG-99 instead of registered TMP-LG-10. Internal EEPROM h... |
| `bench-v1-doc-100` | `CASE-2027-110` | `manglish_statement` | `manglish` | **2** | `[ ]` | CASE-2027-110 Manglish note: guard muhammed paranju 04:15-nu compressor alarm kettu ennu. pakshe razak ali paranju alarm undayilla. CR-C3 te... |

## `test-24` [test] — noisy_incomplete (en)
- **Scenario:** `scen-c10-noisy` | **Scope:** `all_cases=true`
- **Query:** csv row truncated sensor 04:25
- **Rationale:** Malformed truncated CSV telemetry line.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-097` | `CASE-2027-110` | `server_access_log` | `en` | **3** | `[ ]` | # Cold-chain telemetry log — CASE-2027-110 / Host: MLP-COLD-01 2027-02-07 04:10:00 INFO room=CR-C3 sensor=TMP-LG-10 temp_c=3.9 2027-02-07 04... |
| `bench-v1-doc-017` | `CASE-2027-102` | `server_access_log` | `en` | **0** | `[ ]` | # Pharmacy inventory terminal log — CASE-2027-102 / Host: PHARM-POS-02 2027-01-05 21:28:11 INFO user=kmenon action=shift_lock result=ok 2027... |

## `test-25` [test] — metadata_filter (en)
- **Scenario:** `scen-c10-scoped` | **Scope:** `case_id=bench-v1-case-10`
- **Query:** analog chart recorder spikes 11.5 C
- **Rationale:** Case-scoped custody & analyst record for temperature spike.

| Document | Case | Category | Lang | Proposed Grade | Approved? | Snippet |
|---|---|---|---|---:|---|---|
| `bench-v1-doc-096` | `CASE-2027-110` | `chain_of_custody` | `en` | **3** | `[ ]` | evidence_id,description,collected_or_received,received_by,seal_status,notes MP-EV-01,Substitute logger TMP-LG-99,2027-02-07 10:40,S Nair,int... |
| `bench-v1-doc-098` | `CASE-2027-110` | `analyst_note` | `en` | **2** | `[ ]` | ANALYST NOTE — CASE-2027-110 Analog recorder (MP-EV-02) shows temperature rising to 11.5 C after 04:15 while telemetry switched from TMP-LG-... |
| `bench-v1-doc-091` | `CASE-2027-110` | `incident_report` | `en` | **1** | `[ ]` | INCIDENT REPORT — CASE-2027-110 (Malappuram Cold-Storage Annex) Cold room CR-C3 temperature logger TMP-LG-10 was swapped with an uncalibrate... |
