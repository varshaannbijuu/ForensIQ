# Failure Analysis — ForensIQ Benchmark v1.0 (`development` split)

Total method-query rows flagged (`Recall@10 < 1.0` or `nDCG@10 < 0.85`): **52**

| Method | Query ID | Type | Lang | Recall@10 | MRR | nDCG@10 | 1st Rank | Query |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A_bm25 | dev-02 | provenance | en | 0.5000 | 1.0000 | 0.9173 | 1 | damaged outer evidence bag seal EV-004 |
| A_bm25 | dev-03 | contradictory_evidence | en | 0.8000 | 1.0000 | 0.7891 | 1 | blue backpack east versus west stairwell conflict |
| A_bm25 | dev-04 | multilingual | ml | 0.2500 | 1.0000 | 0.7126 | 1 | പടിഞ്ഞാറൻ കോണിപ്പടിയിൽ നീല ബാക്ക്പാക്ക് കണ്ട സമയം |
| A_bm25 | dev-07 | semantic | en | 0.5000 | 0.2000 | 0.0507 | 5 | Why could the camera not identify who entered the pharmacy? |
| A_bm25 | dev-10 | manglish | manglish | 0.6667 | 1.0000 | 0.6885 | 1 | arun paranju back door delivery aalu keri |
| A_bm25 | dev-11 | exact_keyword | en | 0.7500 | 1.0000 | 0.9595 | 1 | USB-17 payroll_q4_2026.tar.gz WS-ACC-09 |
| A_bm25 | dev-13 | paraphrase | en | 0.5000 | 0.2500 | 0.3563 | 4 | Who disconnected or removed the flash storage after midnight? |
| A_bm25 | dev-14 | cross_language_ml | ml | 0.2500 | 1.0000 | 0.4927 | 1 | രാത്രി പേറോൾ ഡാറ്റ പകർത്തിയ സംഭവം |
| A_bm25 | dev-19 | multilingual | ml | 0.3333 | 1.0000 | 0.7453 | 1 | പരീക്ഷാ പ്രിന്റ് റൂമിൽ രാവിലെ ശബ്ദം കേട്ട വൈരുദ്ധ്യ മൊഴി |
| A_bm25 | dev-20 | metadata_filter | en | 0.5000 | 1.0000 | 0.9173 | 1 | lanyard badge manila envelope print room |
| A_bm25 | dev-23 | contradictory_evidence | en | 0.7500 | 1.0000 | 0.6129 | 1 | KL-04-T-8821 van arrival time discrepancy bay-03 |
| A_bm25 | dev-24 | manglish | manglish | 0.6667 | 1.0000 | 0.7911 | 1 | driver sunil paranju van bay-03-il vannathu |
| B_bge_m3 | dev-02 | provenance | en | 1.0000 | 0.5000 | 0.6182 | 2 | damaged outer evidence bag seal EV-004 |
| B_bge_m3 | dev-03 | contradictory_evidence | en | 1.0000 | 1.0000 | 0.8123 | 1 | blue backpack east versus west stairwell conflict |
| B_bge_m3 | dev-04 | multilingual | ml | 0.7500 | 1.0000 | 0.9295 | 1 | പടിഞ്ഞാറൻ കോണിപ്പടിയിൽ നീല ബാക്ക്പാക്ക് കണ്ട സമയം |
| B_bge_m3 | dev-06 | exact_keyword | en | 0.5000 | 1.0000 | 0.8216 | 1 | TR-409 cabinet C-2 missing sedative vial tray |
| B_bge_m3 | dev-07 | semantic | en | 1.0000 | 0.5000 | 0.6254 | 2 | Why could the camera not identify who entered the pharmacy? |
| B_bge_m3 | dev-09 | noisy_incomplete | en | 1.0000 | 0.2500 | 0.4307 | 4 | corupt byte partial record 21:46 |
| B_bge_m3 | dev-10 | manglish | manglish | 0.6667 | 1.0000 | 0.7350 | 1 | arun paranju back door delivery aalu keri |
| B_bge_m3 | dev-11 | exact_keyword | en | 0.7500 | 1.0000 | 0.9480 | 1 | USB-17 payroll_q4_2026.tar.gz WS-ACC-09 |
| B_bge_m3 | dev-12 | timestamp | en | 0.6667 | 1.0000 | 0.9049 | 1 | 2027-01-09 00:41 bulk read payroll |
| B_bge_m3 | dev-13 | paraphrase | en | 0.0000 | 0.0000 | 0.0000 | None | Who disconnected or removed the flash storage after midnight? |
| B_bge_m3 | dev-14 | cross_language_ml | ml | 0.5000 | 1.0000 | 0.6259 | 1 | രാത്രി പേറോൾ ഡാറ്റ പകർത്തിയ സംഭവം |
| B_bge_m3 | dev-16 | provenance | en | 0.6667 | 1.0000 | 0.9468 | 1 | cracked wax tamper seal SEAL-EX-04 HDD-EX-04 |
| B_bge_m3 | dev-18 | timestamp | en | 0.6667 | 1.0000 | 0.8124 | 1 | 2027-01-14 06:21:08 print job QP-SEM6 |
| B_bge_m3 | dev-21 | semantic | en | 0.7500 | 1.0000 | 0.7425 | 1 | parcel weight increased from 4.2 kg to 6.9 kg swap |
| B_bge_m3 | dev-22 | provenance | en | 0.7500 | 1.0000 | 0.7181 | 1 | duplicate seal reprint SEAL-WH-505 |
| B_bge_m3 | dev-23 | contradictory_evidence | en | 1.0000 | 0.5000 | 0.6621 | 2 | KL-04-T-8821 van arrival time discrepancy bay-03 |
| B_bge_m3 | dev-24 | manglish | manglish | 0.6667 | 1.0000 | 0.7864 | 1 | driver sunil paranju van bay-03-il vannathu |
| C_hybrid_bm25_bge_rrf | dev-02 | provenance | en | 0.5000 | 1.0000 | 0.9173 | 1 | damaged outer evidence bag seal EV-004 |
| C_hybrid_bm25_bge_rrf | dev-04 | multilingual | ml | 0.7500 | 1.0000 | 0.8652 | 1 | പടിഞ്ഞാറൻ കോണിപ്പടിയിൽ നീല ബാക്ക്പാക്ക് കണ്ട സമയം |
| C_hybrid_bm25_bge_rrf | dev-06 | exact_keyword | en | 0.7500 | 1.0000 | 0.9288 | 1 | TR-409 cabinet C-2 missing sedative vial tray |
| C_hybrid_bm25_bge_rrf | dev-07 | semantic | en | 1.0000 | 0.5000 | 0.4094 | 2 | Why could the camera not identify who entered the pharmacy? |
| C_hybrid_bm25_bge_rrf | dev-10 | manglish | manglish | 0.6667 | 1.0000 | 0.6152 | 1 | arun paranju back door delivery aalu keri |
| C_hybrid_bm25_bge_rrf | dev-11 | exact_keyword | en | 0.7500 | 1.0000 | 0.9595 | 1 | USB-17 payroll_q4_2026.tar.gz WS-ACC-09 |
| C_hybrid_bm25_bge_rrf | dev-12 | timestamp | en | 0.6667 | 1.0000 | 0.9468 | 1 | 2027-01-09 00:41 bulk read payroll |
| C_hybrid_bm25_bge_rrf | dev-13 | paraphrase | en | 0.2500 | 0.1111 | 0.0919 | 9 | Who disconnected or removed the flash storage after midnight? |
| C_hybrid_bm25_bge_rrf | dev-14 | cross_language_ml | ml | 0.5000 | 1.0000 | 0.5982 | 1 | രാത്രി പേറോൾ ഡാറ്റ പകർത്തിയ സംഭവം |
| C_hybrid_bm25_bge_rrf | dev-23 | contradictory_evidence | en | 1.0000 | 1.0000 | 0.7239 | 1 | KL-04-T-8821 van arrival time discrepancy bay-03 |
| C_hybrid_bm25_bge_rrf | dev-24 | manglish | manglish | 0.6667 | 1.0000 | 0.7985 | 1 | driver sunil paranju van bay-03-il vannathu |
| D_full_search_hybrid | dev-02 | provenance | en | 0.5000 | 1.0000 | 0.9173 | 1 | damaged outer evidence bag seal EV-004 |
| D_full_search_hybrid | dev-04 | multilingual | ml | 0.7500 | 1.0000 | 0.8652 | 1 | പടിഞ്ഞാറൻ കോണിപ്പടിയിൽ നീല ബാക്ക്പാക്ക് കണ്ട സമയം |
| D_full_search_hybrid | dev-05 | manglish | manglish | 1.0000 | 1.0000 | 0.6831 | 1 | west stairwell blue backpack 19:40 ente patrol note |
| D_full_search_hybrid | dev-06 | exact_keyword | en | 0.7500 | 1.0000 | 0.9288 | 1 | TR-409 cabinet C-2 missing sedative vial tray |
| D_full_search_hybrid | dev-07 | semantic | en | 1.0000 | 0.5000 | 0.4094 | 2 | Why could the camera not identify who entered the pharmacy? |
| D_full_search_hybrid | dev-10 | manglish | manglish | 0.6667 | 1.0000 | 0.6247 | 1 | arun paranju back door delivery aalu keri |
| D_full_search_hybrid | dev-11 | exact_keyword | en | 0.7500 | 1.0000 | 0.9595 | 1 | USB-17 payroll_q4_2026.tar.gz WS-ACC-09 |
| D_full_search_hybrid | dev-12 | timestamp | en | 0.6667 | 1.0000 | 0.9468 | 1 | 2027-01-09 00:41 bulk read payroll |
| D_full_search_hybrid | dev-13 | paraphrase | en | 0.2500 | 0.1111 | 0.0919 | 9 | Who disconnected or removed the flash storage after midnight? |
| D_full_search_hybrid | dev-14 | cross_language_ml | ml | 0.5000 | 1.0000 | 0.5982 | 1 | രാത്രി പേറോൾ ഡാറ്റ പകർത്തിയ സംഭവം |
| D_full_search_hybrid | dev-23 | contradictory_evidence | en | 1.0000 | 1.0000 | 0.7513 | 1 | KL-04-T-8821 van arrival time discrepancy bay-03 |
| D_full_search_hybrid | dev-24 | manglish | manglish | 0.6667 | 1.0000 | 0.7788 | 1 | driver sunil paranju van bay-03-il vannathu |
