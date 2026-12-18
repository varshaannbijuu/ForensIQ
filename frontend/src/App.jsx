
import { useEffect, useState } from "react";
import "./App.css";

const API = "http://127.0.0.1:8000";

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
  if (bytes === null || bytes === undefined) {
    return "Not available";
  }

  return `${Number(bytes).toLocaleString("en-IN")} bytes`;
}

function parseClassification(value) {
  if (!value) return {};

  if (typeof value === "object") return value;

  try {
    return JSON.parse(value);
  } catch {
    return {};
  }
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

function App() {
  const [activeTab, setActiveTab] = useState("Extract");
  const [evidence, setEvidence] = useState([]);
  const [history, setHistory] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [search, setSearch] = useState("");

  async function loadData() {
    try {
      const [evidenceResponse, historyResponse] = await Promise.all([
        fetch(`${API}/api/evidence`),
        fetch(`${API}/api/history`),
      ]);

      if (!evidenceResponse.ok || !historyResponse.ok) {
        throw new Error("Could not load backend data");
      }

      const evidenceData = await evidenceResponse.json();
      const historyData = await historyResponse.json();

      // The backend endpoints return arrays directly.
      const records = Array.isArray(evidenceData)
        ? evidenceData
        : evidenceData.evidence || [];

      const historyRecords = Array.isArray(historyData)
        ? historyData
        : historyData.history || [];

      setEvidence(records);
      setHistory(historyRecords);

      setSelected((previous) => {
        if (!previous?.evidence_id) return previous;

        const updated = records.find(
          (item) => item.evidence_id === previous.evidence_id
        );

        return updated || previous;
      });
    } catch (error) {
      setMessage(
        "Cannot connect to backend. Check that FastAPI is running."
      );
      setMessageType("error");
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  async function uploadFile(event) {
    const file = event.target.files?.[0];

    if (!file) return;

    setLoading(true);
    setMessage("Processing evidence file...");
    setMessageType("info");

    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await fetch(`${API}/api/upload`, {
        method: "POST",
        body: formData,
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Upload failed");
      }

      // Handle duplicate upload separately.
      if (result.duplicate_detected === true) {
        const existing = result.existing_records?.[0];

        setMessage(
          `DUPLICATE EVIDENCE DETECTED: ${file.name}. ` +
          `Identical content already exists in the database.` +
          (existing
            ? ` Existing evidence ID: ${existing.evidence_id}`
            : "")
        );

        setMessageType("warning");

        // Do not select or register the duplicate as new evidence.
        await loadData();
        return;
      }

      setMessage(`Successfully processed ${result.file_name}`);
      setMessageType("success");

      setSelected({
        ...result,
        metadata: result.metadata,
        classification: result.classification,
        extraction: result.extraction,
      });

      setActiveTab("Extract");

      await loadData();
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    } finally {
      setLoading(false);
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
        throw new Error(result.detail || "Verification failed");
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
        throw new Error(result.detail || "Folder scan failed");
      }

      setMessage(
        `Scan complete: ${result.files_processed} processed, ` +
        `${result.files_failed} failed`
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

  const visibleEvidence = evidence.filter((item) =>
    item.file_name?.toLowerCase().includes(search.toLowerCase())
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

  const classification = parseClassification(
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
          <div className="section-heading">EVIDENCE EXPLORER</div>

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
                onClick={() => setSelected(item)}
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

            <button
              className="scan-button"
              onClick={scanFolder}
              disabled={loading}
            >
              ↻ Scan folder
            </button>
          </div>

          <section className="upload-panel">
            <div className="upload-symbol">↑</div>

            <div>
              <h3>Import Evidence</h3>
              <p>
                Select a file to calculate its hash, extract metadata and
                content.
              </p>
            </div>

            <label className="upload-button">
              {loading ? "Processing..." : "Choose file"}

              <input
                type="file"
                hidden
                onChange={uploadFile}
                disabled={loading}
              />
            </label>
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

            {!selected ? (
              <div className="welcome">
                <div className="welcome-icon">⌕</div>
                <h3>Select evidence to begin</h3>
                <p>
                  Choose a file from the explorer or import new evidence.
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
                </div>

                {activeTab === "Extract" && (
                  <div className="result-block">
                    <h4>Extracted Content</h4>

                    <pre>
                      {extractionText || "No extracted text available."}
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

                    <h4 className="metadata-title">
                      FILE CLASSIFICATION
                    </h4>

                    <div className="metadata-grid">

                      <div className="metadata-item">
                        <span>Filename Extension</span>
                        <strong>
                          {classification.extension ||
                            metadata.extension || "N/A"}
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
                          {classification.mime_type ||
                            metadata.mime_type_guess || "N/A"}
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
                          {classification.extension_mismatch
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
                        <strong>
                          {formatDate(metadata.metadata_changed_time)}
                        </strong>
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

                {["Search", "Query", "Summary"].includes(activeTab) && (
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
        </main>

        <aside className="history-panel">
          <div className="section-heading">ACTIVITY HISTORY</div>

          <div className="history-list">
            {history.map((entry) => (
              <div className="history-item" key={entry.log_id}>
                <span className="history-dot"></span>

                <div>
                  <strong>
                    {entry.action?.replaceAll("_", " ")}
                  </strong>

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
