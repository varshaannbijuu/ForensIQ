import { useCallback, useEffect, useRef, useState } from "react";
import "./App.css";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function formatDate(value) {
  if (!value) return "Not available";

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not available";

  return (
    new Intl.DateTimeFormat("en-IN", {
      day: "2-digit",
      month: "long",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: true,
      timeZone: "Asia/Kolkata",
    }).format(date) + " IST"
  );
}

function formatFileSize(bytes) {
  if (bytes === null || bytes === undefined) return "Not available";
  return `${Number(bytes).toLocaleString("en-IN")} bytes`;
}

function parseObject(value) {
  if (!value) return {};
  if (typeof value === "object") return value;

  try {
    return JSON.parse(value);
  } catch {
    return {};
  }
}

async function readUploadResponse(response, fallback) {
  const result = await response.json().catch(() => null);
  if (response.ok && result) return result;
  const detail = typeof result?.detail === "string" ? result.detail : result?.detail?.[0]?.msg;
  throw new Error(detail || `${fallback} (HTTP ${response.status})`);
}

function uploadErrorMessage(error) {
  // fetch() rejects with a bare TypeError when the connection is lost.
  return error instanceof TypeError
    ? "Lost connection to the backend during upload. Files handled before this may already be registered; check that FastAPI is running, then refresh before retrying."
    : error.message;
}

function describeUploadProgress(progress, fileCount, startedAt) {
  const elapsed = `${Math.round((Date.now() - startedAt) / 1000)}s elapsed`;
  if (progress?.phase === "extracting") {
    const current = progress.current_file ? `: ${progress.current_file}` : "";
    return `Hashing and extracting, ${progress.files_done} of ${progress.files_total} files done${current} (${elapsed})`;
  }
  if (progress?.phase === "indexing") {
    return `All ${progress.files_total} files handled. Building the search index and BGE-M3 embeddings (${elapsed})`;
  }
  if (progress?.phase === "completed") return `Finishing up (${elapsed})`;
  return `Sending ${fileCount} files to the backend (${elapsed})`;
}

function App() {
  const [activeTab, setActiveTab] = useState("Extract");
  const [evidence, setEvidence] = useState([]);
  const [history, setHistory] = useState([]);
  const [cases, setCases] = useState([]);
  const [evidenceFolders, setEvidenceFolders] = useState([]);
  const [retrievalScope, setRetrievalScope] = useState("legacy");
  const [selected, setSelected] = useState(null);
  const [folderEvidenceIds, setFolderEvidenceIds] = useState([]);
  const [loading, setLoading] = useState(false);
  const uploadMenuRef = useRef(null);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [search, setSearch] = useState("");
  const [retrievalQuery, setRetrievalQuery] = useState("");
  const [retrievalResponse, setRetrievalResponse] = useState(null);
  const [retrievalLoading, setRetrievalLoading] = useState(false);
  const [indexLoading, setIndexLoading] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [evidenceResponse, historyResponse, casesResponse, foldersResponse] = await Promise.all([
        fetch(`${API}/api/evidence`),
        fetch(`${API}/api/history`),
        fetch(`${API}/api/cases`),
        fetch(`${API}/api/folders`),
      ]);

      if (!evidenceResponse.ok || !historyResponse.ok || !casesResponse.ok || !foldersResponse.ok) {
        throw new Error("Could not load backend data.");
      }

      const evidenceData = await evidenceResponse.json();
      const historyData = await historyResponse.json();
      const caseData = await casesResponse.json();
      const folderData = await foldersResponse.json();

      const records = Array.isArray(evidenceData)
        ? evidenceData
        : evidenceData.evidence || [];

      const historyRecords = Array.isArray(historyData)
        ? historyData
        : historyData.history || [];

      setEvidence(records);
      setHistory(historyRecords);
      setCases(Array.isArray(caseData) ? caseData : []);
      setEvidenceFolders(Array.isArray(folderData) ? folderData : []);

      setSelected((previous) => {
        if (!previous?.evidence_id) return previous;

        return (
          records.find(
            (item) => item.evidence_id === previous.evidence_id
          ) || previous
        );
      });
    } catch {
      setMessage("Cannot connect to backend. Check that FastAPI is running.");
      setMessageType("error");
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) return loadData();
      return undefined;
    });
    return () => {
      active = false;
    };
  }, [loadData]);

  function closeUploadMenu() {
    if (uploadMenuRef.current) uploadMenuRef.current.open = false;
  }

  async function uploadFile(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    setLoading(true);
    setMessage("Processing evidence file...");
    setMessageType("info");

    try {
      const formData = new FormData();
      formData.append("file", file);
      if (retrievalScope !== "legacy" && retrievalScope !== "all") formData.append("case_id", retrievalScope);

      const response = await fetch(`${API}/api/upload`, {
        method: "POST",
        body: formData,
      });

      const result = await readUploadResponse(response, "Upload failed.");

      if (result.duplicate_detected) {
        const existing = result.existing_records?.[0];

        setMessage(
          `Duplicate evidence detected: ${file.name}. ` +
          (existing ? `Existing evidence ID: ${existing.evidence_id}` : "")
        );
        setMessageType("warning");
      } else {
        setMessage(`Successfully processed ${result.file_name}.`);
        setMessageType("success");
      }

      await loadData();

      if (!result.duplicate_detected) {
        setSelected({
          ...result,
          extracted_content: result.extraction?.content || "",
        });
        setActiveTab("Extract");
      }
    } catch (error) {
      setMessage(uploadErrorMessage(error));
      setMessageType("error");
    } finally {
      setLoading(false);
      closeUploadMenu();
      event.target.value = "";
    }
  }

  async function uploadFolder(event) {
    const files = Array.from(event.target.files || []);

    if (files.length === 0) return;

    setLoading(true);
    setMessageType("info");

    const uploadId = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    const startedAt = Date.now();
    let progress = null;
    let polling = false;
    let finished = false;
    setMessage(describeUploadProgress(progress, files.length, startedAt));
    const timer = window.setInterval(async () => {
      setMessage(describeUploadProgress(progress, files.length, startedAt));
      if (polling) return;
      polling = true;
      try {
        // 404 until the backend has received the whole request body.
        const response = await fetch(`${API}/api/upload-progress/${uploadId}`);
        if (response.ok && !finished) progress = await response.json();
      } catch {
        // Progress is advisory; the upload request reports real failures.
      } finally {
        polling = false;
      }
    }, 1000);
    const stopProgress = () => {
      finished = true;
      window.clearInterval(timer);
    };

    try {
      const formData = new FormData();

      files.forEach((file) => {
        formData.append("files", file);

        formData.append(
          "relative_paths",
          file.webkitRelativePath || file.name
        );
      });
      if (retrievalScope !== "legacy" && retrievalScope !== "all") formData.append("case_id", retrievalScope);

      formData.append("upload_id", uploadId);

      const response = await fetch(`${API}/api/upload-folder`, {
        method: "POST",
        body: formData,
      });

      const result = await readUploadResponse(response, "Folder upload failed.");
      stopProgress();

      const uploadedIds = (result.processed_files || [])
        .map((file) => file.evidence_id)
        .filter(Boolean);

      setFolderEvidenceIds((previous) => [...previous, ...uploadedIds]);

      const notSearchable = (result.processed_files || [])
        .filter((file) => file.extraction?.extraction_status !== "success");
      const indexing = result.retrieval_indexing;
      const indexProblems = ["lexical", "dense"]
        .filter((branch) => indexing?.[branch]?.startsWith("unavailable"))
        .map((branch) => `${branch} index ${indexing[branch]}`);
      const failures = (result.failed_files || [])
        .map((file) => `${file.relative_path || file.file_name}: ${file.error}`);

      setMessage([
        `Folder upload complete. Files checked: ${result.files_processed + result.duplicates_detected + result.files_failed} · ` +
          `Newly processed: ${result.files_processed} · Duplicates detected: ${result.duplicates_detected} · Failed: ${result.files_failed}.`,
        result.duplicates_detected > 0 && "Duplicates are already registered as evidence and were not imported again.",
        failures.length && `Failed files: ${failures.join("; ")}`,
        notSearchable.length && `Stored but not searchable (no text extracted): ${notSearchable
          .map((file) => `${file.file_name} (${file.extraction?.error || "unknown reason"})`).join(", ")}.`,
        indexProblems.length && `Indexing problem: ${indexProblems.join("; ")}. Evidence is safe; retry with the index rebuild.`,
      ].filter(Boolean).join(" "));

      setMessageType(
        failures.length || notSearchable.length || indexProblems.length || result.duplicates_detected > 0
          ? "warning"
          : "success"
      );

      await loadData();

      if (uploadedIds.length > 0) {
        const refreshed = await fetch(`${API}/api/evidence`);
        const records = await refreshed.json();

        const firstFile = records.find(
          (item) => item.evidence_id === uploadedIds[0]
        );

        if (firstFile) {
          setSelected(firstFile);
          setActiveTab("Extract");
        }
      }

      if (result.failed_files?.length > 0) {
        console.error("Files that failed processing:", result.failed_files);
      }
    } catch (error) {
      setMessage(uploadErrorMessage(error));
      setMessageType("error");
    } finally {
      stopProgress();
      setLoading(false);
      closeUploadMenu();
      event.target.value = "";
    }
  }

  async function verifyEvidence(item) {
    if (!item?.evidence_id) return;

    setLoading(true);
    setMessage("Verifying evidence integrity...");
    setMessageType("info");

    try {
      const response = await fetch(
        `${API}/api/evidence/${item.evidence_id}/verify`,
        { method: "POST" }
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Verification failed.");
      }

      setSelected((previous) => ({
        ...previous,
        verification: result,
      }));

      setMessage(`Integrity status: ${result.integrity_status}`);
      setMessageType(
        result.integrity_status === "unchanged" ? "success" : "warning"
      );

      await loadData();
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    } finally {
      setLoading(false);
    }
  }

  async function scanFolder() {
    const folderPath = window.prompt(
      "Enter the full path of the evidence folder on this computer:"
    );

    if (!folderPath) return;

    setLoading(true);
    setMessage("Scanning evidence folder...");
    setMessageType("info");

    try {
      const response = await fetch(
        `${API}/api/scan?folder_path=${encodeURIComponent(folderPath)}`,
        { method: "POST" }
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Folder scan failed.");
      }

      setMessage(
        `Scan complete: ${result.files_processed} processed, ` +
        `${result.files_failed} failed.`
      );

      setMessageType("success");

      await loadData();
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    } finally {
      setLoading(false);
    }
  }

  async function rebuildSearchIndex() {
    setIndexLoading(true);
    setMessage("Building the local lexical index and BGE dense index...");
    setMessageType("info");
    try {
      const lexicalResponse = await fetch(`${API}/api/search/rebuild`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const lexical = await lexicalResponse.json();
      if (!lexicalResponse.ok) throw new Error(lexical.detail || "Could not build the lexical index.");

      let denseStatus = "unavailable";
      try {
        const denseResponse = await fetch(`${API}/api/search/rebuild-vectors`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ model: "bge-m3" }),
        });
        const dense = await denseResponse.json();
        denseStatus = denseResponse.ok
          ? `${dense.indexed_chunks} vectors (${dense.dimensions} dimensions)`
          : `unavailable: ${dense.detail || "model/index build failed"}`;
      } catch (error) {
        denseStatus = `unavailable: ${error.message}`;
      }

      setMessage(`Lexical: ${lexical.indexed_chunks} chunks. BGE-M3 dense: ${denseStatus}. IndicXlit availability is shown for Manglish queries.`);
      setMessageType(denseStatus.startsWith("unavailable") ? "warning" : "success");
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    } finally {
      setIndexLoading(false);
    }
  }

  async function createSearchCase() {
    const caseName = window.prompt("Name the new case:");
    if (!caseName?.trim()) return;
    try {
      const response = await fetch(`${API}/api/cases`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ case_name: caseName.trim() }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Could not create case.");
      setCases((previous) => [result, ...previous]);
      setRetrievalScope(result.case_id);
      setMessage(`Created case ${result.case_name}. New evidence will be assigned to it while selected.`);
      setMessageType("success");
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    }
  }

  async function deleteFolder(folder) {
    const relatedCases = (folder.case_ids || "").split(",").filter(Boolean)
      .map((id) => cases.find((item) => item.case_id === id)?.case_name || id);
    const warning = `Delete the complete folder “${folder.folder_name}” and all ${folder.evidence_count} evidence documents? This affects every document in the folder${relatedCases.length ? `, across cases: ${relatedCases.join(", ")}` : ""}. Original source files will be preserved.`;
    if (!window.confirm(warning)) return;
    const confirm = window.prompt(`Type exactly to continue: DELETE FOLDER ${folder.folder_id} (${folder.evidence_count})`);
    if (confirm == null) return;
    try {
      const response = await fetch(`${API}/api/folders/${encodeURIComponent(folder.folder_id)}/delete`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirm }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : result.detail?.message || "Folder deletion needs index repair.");
      setSelected(null);
      setMessage(`Removed ${result.deleted_count} evidence records from the complete folder. Original source files were preserved.`);
      setMessageType("success");
      await loadData();
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    }
  }

  async function clearAllEvidence() {
    const count = evidence.length;
    if (!window.confirm(`Clear all ${count} imported evidence documents and derived retrieval data? Cases, application configuration, audit history, and original source files will be preserved.`)) return;
    const confirm = window.prompt(`Type exactly to continue: CLEAR ALL EVIDENCE (${count})`);
    if (confirm == null) return;
    try {
      const response = await fetch(`${API}/api/evidence/clear`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirm }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : result.detail?.message || "Clear all needs index repair.");
      setSelected(null);
      setMessage(`Cleared ${result.deleted_count} evidence records. Original source files and audit history were preserved.`);
      setMessageType("success");
      await loadData();
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    }
  }

  async function deleteSelectedEvidence() {
    if (!selected?.evidence_id) return;
    const evidenceId = selected.evidence_id;
    if (!window.confirm(`Delete this evidence document from ForensIQ? Its original source file will be preserved.`)) return;
    const confirm = window.prompt(`Type exactly to continue: DELETE EVIDENCE ${evidenceId}`);
    if (confirm == null) return;
    try {
      const response = await fetch(`${API}/api/evidence/${encodeURIComponent(evidenceId)}/delete`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirm }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : result.detail?.message || "Evidence deletion needs index repair.");
      setSelected(null);
      setMessage("Evidence record removed and retrieval indexes repaired. Original source file was preserved.");
      setMessageType("success");
      await loadData();
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    }
  }

  async function runEvidenceSearch(event) {
    event.preventDefault();
    if (!retrievalQuery.trim()) return;
    setRetrievalLoading(true);
    setRetrievalResponse(null);
    try {
      const response = await fetch(`${API}/api/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: retrievalQuery, limit: 10, ...(retrievalScope === "all" ? { all_cases: true } : retrievalScope === "legacy" ? {} : { case_id: retrievalScope }) }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Evidence search failed.");
      setRetrievalResponse(result);
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    } finally {
      setRetrievalLoading(false);
    }
  }

  function selectEvidence(item) {
    setSelected(item);
    setActiveTab("Extract");
  }

  const visibleEvidence = evidence.filter((item) => {
    const matchesScope = retrievalScope === "all"
      || (retrievalScope === "legacy" ? item.case_id == null : item.case_id === retrievalScope);
    return matchesScope && item.file_name?.toLowerCase().includes(search.toLowerCase());
  });

  const folderEvidence = evidence.filter((item) =>
    folderEvidenceIds.includes(item.evidence_id)
  );

  const storedFolderCount = evidenceFolders.reduce(
    (total, folder) => total + folder.evidence_count, 0
  );

  const extracted = selected?.extracted_content;
  const extractionObject = parseObject(extracted);

  const extractionText =
    typeof extracted === "string"
      ? extracted
      : extractionObject.content || selected?.extraction?.content || "";

  const metadata = parseObject(
    selected?.metadata || selected?.metadata_json
  );

  const classification = parseObject(
    selected?.classification || selected?.file_type
  );

  return (
    <div className="app-shell">

      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">F</div>
          <div>
            <h1>ForensIQ</h1>
            <span>Digital Forensics Intelligence Platform</span>
          </div>
        </div>

        <div className="system-status">
          <span className="status-dot"></span>
          LOCAL SYSTEM
        </div>
      </header>

      <div className="workspace">

        <aside className="sidebar">
          <div className="evidence-heading">
            <div className="section-heading">EVIDENCE EXPLORER</div>
            <button className="verify-button" onClick={clearAllEvidence} disabled={!evidence.length}>Clear all</button>
          </div>

          <input
            className="search-input"
            placeholder="Search evidence files..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />

          <div className="file-list">
            {visibleEvidence.map((item) => (
              <button
                key={item.evidence_id}
                className={`file-item ${
                  selected?.evidence_id === item.evidence_id
                    ? "selected"
                    : ""
                }`}
                onClick={() => selectEvidence(item)}
              >
                <span className="file-icon">▤</span>
                <span className="file-name">{item.file_name}</span>
              </button>
            ))}

            {visibleEvidence.length === 0 && (
              <p className="empty-text">No evidence files found.</p>
            )}
          </div>

          <div className="sidebar-bottom">
            <div className="section-heading">CASE OVERVIEW</div>

            <div className="stat-card">
              <span>Registered evidence</span>
              <strong>{evidence.length}</strong>
            </div>

            <div className="stat-card">
              <span>Audit events</span>
              <strong>{history.length}</strong>
            </div>
          </div>
        </aside>

        <main className="main-panel">

          <div className="page-heading">
            <div>
              <h2>Evidence Workspace</h2>
              <p>Manage, inspect and analyse digital evidence locally.</p>
            </div>

            <div className="upload-actions">
              <button className="scan-button" onClick={() => setActiveTab("Search")}>Search evidence</button>
              <button className="scan-button" onClick={scanFolder} disabled={loading}>↻ Scan folder</button>
            </div>
          </div>

          <section className="upload-panel">
            <div className="upload-symbol">↑</div>

            <div className="upload-description">
              <h3>Import Evidence</h3>
              <p>
                Upload an individual file or an entire evidence folder.
              </p>
            </div>

            <div className="upload-actions">
              <details className="upload-dropdown" ref={uploadMenuRef}>
                <summary className="upload-dropdown-trigger">
                  <span>
                    {loading ? "Processing..." : "Upload Evidence"}
                  </span>

                  <svg
                    className="upload-chevron"
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="m6 9 6 6 6-6" />
                  </svg>
                </summary>

                <div className="upload-dropdown-menu">

                  <label className="upload-dropdown-option">
                    <span>Upload Folder</span>

                    <input
                      type="file"
                      hidden
                      multiple
                      webkitdirectory=""
                      directory=""
                      onClick={closeUploadMenu}
                      onChange={uploadFolder}
                      disabled={loading}
                    />
                  </label>

                  <div className="upload-dropdown-divider"></div>

                  <label className="upload-dropdown-option">
                    <span>Upload Single File</span>

                    <input
                      type="file"
                      hidden
                      onClick={closeUploadMenu}
                      onChange={uploadFile}
                      disabled={loading}
                    />
                  </label>

                </div>
              </details>
            </div>
          </section>

          {message && (
            <div className={`message ${messageType}`}>
              {message}
            </div>
          )}

          <nav className="tabs">
            {["Extract", "Metadata", "Search", "Query", "Summary"].map(
              (tab) => (
                <button
                  key={tab}
                  className={activeTab === tab ? "tab active" : "tab"}
                  onClick={() => setActiveTab(tab)}
                >
                  {tab}
                </button>
              )
            )}
          </nav>

          <section className="content-panel">

            {activeTab === "Search" ? (
              <div className="result-block">
                <div className="evidence-heading">
                  <div>
                    <span className="eyebrow">LOCAL RETRIEVAL</span>
                    <h3>Search evidence</h3>
                    <label className="muted" htmlFor="retrieval-scope">Search scope</label>
                    <select id="retrieval-scope" value={retrievalScope} onChange={(event) => setRetrievalScope(event.target.value)}>
                      <option value="legacy">Legacy unassigned evidence</option>
                      {cases.map((item) => <option key={item.case_id} value={item.case_id}>{item.case_name}</option>)}
                      <option value="all">All cases (cross-case)</option>
                    </select>
                    <button className="verify-button" onClick={createSearchCase}>Create case</button>
                  </div>
                  <button className="verify-button" onClick={rebuildSearchIndex} disabled={indexLoading}>
                    {indexLoading ? "Building index..." : "Build / rebuild index"}
                  </button>
                </div>
                <form onSubmit={runEvidenceSearch} className="search-form">
                  <input
                    className="search-input"
                    aria-label="Evidence query"
                    placeholder="English, Malayalam, Manglish, or an identifier"
                    value={retrievalQuery}
                    onChange={(event) => setRetrievalQuery(event.target.value)}
                  />
                  <button className="verify-button" disabled={retrievalLoading || !retrievalQuery.trim()}>
                    {retrievalLoading ? "Searching..." : "Search"}
                  </button>
                </form>
                {retrievalResponse && (
                  <>
                    <p>Classified as <strong>{retrievalResponse.classification?.query_class}</strong>. Ranking: {retrievalResponse.ranking}.</p>
                    <p className="muted">Retrieval branches: {Object.entries(retrievalResponse.branches || {}).map(([branch, status]) => `${branch}: ${status}`).join(" · ") || "none"}</p>
                    {retrievalResponse.transliteration_candidates?.length > 1 && (
                      <p className="muted">Transliteration candidates: {retrievalResponse.transliteration_candidates.slice(1).map((candidate) => candidate.text).join(" · ")}</p>
                    )}
                    {retrievalResponse.results?.length ? retrievalResponse.results.map((result) => (
                      <article className="metadata-item" key={result.chunk_id}>
                        <div className="evidence-heading">
                          <strong>{result.file_name}</strong>
                          <button
                            className="verify-button"
                            onClick={() => {
                              const record = evidence.find((item) => item.evidence_id === result.evidence_id);
                              if (record) selectEvidence(record);
                            }}
                          >Open evidence</button>
                        </div>
                        <p>{result.chunk_text}</p>
                        <small>
                          Evidence {result.evidence_id} · Chunk {result.chunk_id} · SHA-256 {result.file_sha256}
                          {result.page_number ? ` · Page ${result.page_number}` : ""}
                          {result.message_number ? ` · Message ${result.message_number}` : ""}
                        </small>
                        <p className="muted">Method: {result.retrieval_method} · Branch ranks: {Object.entries(result.branch_ranks || {}).map(([branch, rank]) => `${branch} #${rank}`).join(", ")} · Final score: {Number(result.final_score).toFixed(4)} · Character offsets: {result.char_offset_start}–{result.char_offset_end}</p>
                        {result.embedding_model && <p className="muted">Semantic model: {result.embedding_model} · revision {result.embedding_model_version} · index {result.index_version}</p>}
                      </article>
                    )) : <p className="muted">No matching evidence chunks. Build or rebuild the index after importing evidence.</p>}
                  </>
                )}
              </div>
            ) : !selected ? (
              <div className="welcome">
                <div className="welcome-icon">⌕</div>
                <h3>Select evidence to begin</h3>
                <p>
                  Upload a folder or choose a file from the evidence explorer.
                </p>
              </div>
            ) : (
              <>
                <div className="evidence-heading">
                  <div>
                    <span className="eyebrow">SELECTED EVIDENCE</span>
                    <h3>{selected.file_name}</h3>
                  </div>

                  <button
                    className="verify-button"
                    onClick={() => verifyEvidence(selected)}
                    disabled={loading}
                  >
                    Verify integrity
                  </button>
                  <button className="verify-button" onClick={deleteSelectedEvidence}>Delete document</button>
                </div>

                {activeTab === "Extract" && (
                  <div className="result-block">
                    <h4>Extracted Content</h4>

                    <pre>
                      {extractionText || "No extracted text available for this file."}
                    </pre>

                    {selected.sha256 && (
                      <>
                        <h4>SHA-256</h4>
                        <code className="hash">{selected.sha256}</code>
                      </>
                    )}

                    {selected.verification && (
                      <div className="verification-result">
                        <strong>
                          Integrity: {selected.verification.integrity_status}
                        </strong>
                        <p>{selected.verification.note}</p>
                      </div>
                    )}
                  </div>
                )}

                {activeTab === "Metadata" && (
                  <div className="metadata-section">

                    <h4 className="metadata-title">FILE CLASSIFICATION</h4>

                    <div className="metadata-grid">
                      <div className="metadata-item">
                        <span>Filename Extension</span>
                        <strong>
                          {classification.extension || metadata.extension || "N/A"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>Detected Extension</span>
                        <strong>
                          {classification.actual_extension || "N/A"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>MIME Type</span>
                        <strong>
                          {classification.mime_type || metadata.mime_type_guess || "N/A"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>Detection Method</span>
                        <strong>
                          {classification.detection_method || "N/A"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>Classification Confidence</span>
                        <strong>
                          {classification.classification_confidence || "N/A"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>Extension Mismatch</span>
                        <strong
                          className={
                            classification.extension_mismatch
                              ? "warning-text"
                              : "success-text"
                          }
                        >
                          {classification.extension_mismatch === true
                            ? "Yes - Mismatch detected"
                            : classification.extension_mismatch === false
                              ? "No mismatch detected"
                              : "Not available"}
                        </strong>
                      </div>
                    </div>

                    <h4 className="metadata-title">FILE INFORMATION</h4>

                    <div className="metadata-grid">
                      <div className="metadata-item">
                        <span>File Name</span>
                        <strong>
                          {metadata.file_name || selected.file_name || "N/A"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>File Path</span>
                        <strong>
                          {metadata.file_path || metadata.resolved_path || "N/A"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>File Size</span>
                        <strong>
                          {formatFileSize(metadata.file_size_bytes)}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>Operating System</span>
                        <strong>
                          {metadata.operating_system || "N/A"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>Is Empty</span>
                        <strong>
                          {metadata.is_empty === undefined
                            ? "N/A"
                            : metadata.is_empty ? "Yes" : "No"}
                        </strong>
                      </div>

                      <div className="metadata-item">
                        <span>Is File</span>
                        <strong>
                          {metadata.is_file === undefined
                            ? "N/A"
                            : metadata.is_file ? "Yes" : "No"}
                        </strong>
                      </div>
                    </div>

                    <h4 className="metadata-title">FILE TIMESTAMPS</h4>

                    <div className="metadata-grid">
                      <div className="metadata-item">
                        <span>Created Time</span>
                        <strong>{formatDate(metadata.created_time)}</strong>
                      </div>

                      <div className="metadata-item">
                        <span>Modified Time</span>
                        <strong>{formatDate(metadata.modified_time)}</strong>
                      </div>

                      <div className="metadata-item">
                        <span>Last Accessed Time</span>
                        <strong>{formatDate(metadata.accessed_time)}</strong>
                      </div>

                      <div className="metadata-item">
                        <span>Metadata Changed Time</span>
                        <strong>{formatDate(metadata.metadata_changed_time)}</strong>
                      </div>
                    </div>

                    <details className="technical-details">
                      <summary>Advanced forensic metadata</summary>

                      <div className="metadata-grid">
                        <div className="metadata-item">
                          <span>Creation Time Source</span>
                          <strong>
                            {metadata.creation_time_source || "Not available"}
                          </strong>
                        </div>

                        <div className="metadata-item">
                          <span>Permissions</span>
                          <strong>
                            {metadata.permissions || "Not available"}
                          </strong>
                        </div>

                        <div className="metadata-item">
                          <span>Created Unix Timestamp</span>
                          <strong>
                            {metadata.created_timestamp ?? "Not available"}
                          </strong>
                        </div>

                        <div className="metadata-item">
                          <span>Modified Unix Timestamp</span>
                          <strong>
                            {metadata.modified_timestamp ?? "Not available"}
                          </strong>
                        </div>

                        <div className="metadata-item">
                          <span>Accessed Unix Timestamp</span>
                          <strong>
                            {metadata.accessed_timestamp ?? "Not available"}
                          </strong>
                        </div>
                      </div>

                      <p className="metadata-note">
                        Filesystem timestamps and permissions provide
                        contextual information. They may be affected by
                        copying, restoration, operating-system behaviour
                        or deliberate modification. They do not independently
                        establish when an event occurred.
                      </p>
                    </details>
                  </div>
                )}

                {["Query", "Summary"].includes(activeTab) && (
                  <div className="welcome">
                    <h3>{activeTab} module</h3>
                    <p>
                      This workspace is ready for integration with the
                      team's retrieval and forensic intelligence modules.
                    </p>
                    <p className="muted">
                      No search results or AI-generated summaries are
                      being simulated.
                    </p>
                  </div>
                )}
              </>
            )}
          </section>

          <section className="content-panel folder-files-panel">
            <div className="evidence-heading">
              <div>
                <span className="eyebrow">FOLDER EVIDENCE</span>
                <h3>Managed Evidence Folders</h3>
              </div>

              <span>{storedFolderCount} documents stored in {evidenceFolders.length} folder{evidenceFolders.length === 1 ? "" : "s"}</span>
            </div>

            {evidenceFolders.length === 0 ? <p className="empty-text">No imported evidence folders.</p> : evidenceFolders.map((folder) => (
              <article className="metadata-item" key={folder.folder_id}>
                <div className="evidence-heading">
                  <strong>{folder.folder_name}</strong>
                  <button className="verify-button" onClick={() => deleteFolder(folder)}>Delete entire folder</button>
                </div>
                <small>{folder.evidence_count} documents · {folder.case_count} case associations · {folder.ingestion_type}</small>
                <p className="muted">This removes every evidence record in the folder. Individual files cannot be excluded. Original source files are preserved.</p>
              </article>
            ))}

            <h4>New folder files added this session: {folderEvidence.length}</h4>
            {folderEvidence.length === 0 ? (
              <p className="empty-text">
                No new folder files added since this page was opened. Duplicates are not counted here.
              </p>
            ) : (
              <div className="file-list folder-file-list">
                {folderEvidence.map((item) => (
                  <button
                    key={item.evidence_id}
                    className={`file-item ${
                      selected?.evidence_id === item.evidence_id
                        ? "selected"
                        : ""
                    }`}
                    onClick={() => selectEvidence(item)}
                  >
                    <span className="file-icon">▤</span>
                    <span className="file-name">{item.file_name}</span>
                    <span className="folder-file-status">
                      {item.integrity_status || "Registered"}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>

        </main>

        <aside className="history-panel">
          <div className="section-heading">ACTIVITY HISTORY</div>

          <div className="history-list">
            {history.map((entry) => (
              <div className="history-item" key={entry.log_id}>
                <span className="history-dot"></span>

                <div>
                  <strong>{entry.action?.replaceAll("_", " ")}</strong>
                  <p>{entry.details}</p>
                  <time>{formatDate(entry.timestamp)}</time>
                </div>
              </div>
            ))}

            {history.length === 0 && (
              <p className="empty-text">No activity recorded yet.</p>
            )}
          </div>
        </aside>

      </div>

      <footer className="footer">
        ForensIQ · Local evidence processing · SHA-256 integrity checking
      </footer>

    </div>
  );
}

export default App;
