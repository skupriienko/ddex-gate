"""Zero-build strict-CSP Web UI (HTML5 + CSS + vanilla JS with zero innerHTML/inline scripts)."""

CSP_HEADER = (
    "default-src 'self'; "
    "style-src 'self'; "
    "script-src 'self'; "
    "img-src 'self' data:; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'"
)

UI_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>DDEX ERN 4.3 &amp; CISAC CWR Validator</title>
  <link rel="stylesheet" href="/ui.css">
</head>
<body>
  <header class="site-header">
    <div class="container">
      <h1>DDEX ERN 4.3 &amp; CISAC CWR Validator</h1>
      <p class="subtitle">Industrial pre-flight checks for DSP release feeds, CWR v2.1/v2.2 royalty splits, and society ACK/MSG files.</p>
    </div>
  </header>

  <main class="container">
    <section class="card" aria-labelledby="input-heading">
      <h2 id="input-heading">Payload Input</h2>
      <div class="toolbar">
        <button type="button" id="btn-sample-ern" class="btn btn-secondary">Load Sample ERN 4.3</button>
        <button type="button" id="btn-sample-cwr" class="btn btn-secondary">Load Sample CWR 2.1</button>
        <button type="button" id="btn-sample-ack" class="btn btn-secondary">Load Sample ACK/MSG</button>
        <label class="file-label" for="file-input">Upload File</label>
        <input type="file" id="file-input" class="visually-hidden" accept=".xml,.v21,.v22,.cwr,.ack,.txt">
      </div>
      <div id="drop-zone" class="drop-zone" tabindex="0">
        <label for="payload-input" class="field-label">Paste XML, CWR, or ACK content (or drag &amp; drop a file here):</label>
        <textarea id="payload-input" rows="12" spellcheck="false" placeholder="Paste DDEX ERN 4.3 XML or CISAC CWR v2.1/v2.2 fixed-width ASCII..."></textarea>
      </div>
      <div class="actions">
        <button type="button" id="btn-validate" class="btn btn-primary">Validate Payload</button>
        <span id="detected-mode" class="badge">Auto-detect: Ready</span>
      </div>
    </section>

    <section class="card" aria-labelledby="results-heading">
      <h2 id="results-heading">Validation Results</h2>
      <div id="status-banner" class="status-banner status-idle">Waiting for input.</div>
      <div id="pain-box" class="pain-box" hidden>
        <h3>Royalty &amp; Release Pain Prevented</h3>
        <ul id="pain-list"></ul>
      </div>
      <div class="table-wrap">
        <table id="issues-table">
          <thead>
            <tr>
              <th>Severity</th>
              <th>Code</th>
              <th>Location</th>
              <th>Message &amp; Remediation</th>
            </tr>
          </thead>
          <tbody id="issues-body"></tbody>
        </table>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p>DDEX ERN 4.3/4.3.2 &amp; CISAC CWR v2.1/v2.2 Validator &middot; Strict CSP &middot; Zero External CDN</p>
    </div>
  </footer>

  <script src="/ui.js" defer></script>
</body>
</html>
"""

UI_CSS = """:root {
  --bg: #f8fafc;
  --surface: #ffffff;
  --text: #0f172a;
  --muted: #475569;
  --border: #cbd5e1;
  --primary: #1d4ed8;
  --primary-text: #ffffff;
  --secondary-bg: #e2e8f0;
  --pass-bg: #dcfce7;
  --pass-text: #14532d;
  --fail-bg: #fee2e2;
  --fail-text: #7f1d1d;
  --idle-bg: #f1f5f9;
  --radius: 8px;
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
}

.container {
  max-width: 1080px;
  margin: 0 auto;
  padding: 1rem 1.25rem;
}

.site-header {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
}

.site-header h1 {
  margin: 0 0 0.25rem 0;
  font-size: 1.5rem;
}

.subtitle {
  margin: 0;
  color: var(--muted);
  font-size: 0.95rem;
}

.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1.25rem;
  margin-top: 1.25rem;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 0.75rem;
}

.btn, .file-label {
  display: inline-block;
  padding: 0.5rem 0.9rem;
  border-radius: 6px;
  border: 1px solid transparent;
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
}

.btn-primary {
  background: var(--primary);
  color: var(--primary-text);
}

.btn-secondary, .file-label {
  background: var(--secondary-bg);
  color: var(--text);
}

.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}

.field-label {
  display: block;
  font-weight: 600;
  margin-bottom: 0.4rem;
}

textarea {
  width: 100%;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.85rem;
  padding: 0.75rem;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: #ffffff;
  color: var(--text);
}

.actions {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-top: 0.75rem;
}

.badge {
  font-size: 0.85rem;
  color: var(--muted);
}

.status-banner {
  padding: 0.75rem 1rem;
  border-radius: 6px;
  font-weight: 600;
  margin-bottom: 1rem;
}

.status-idle { background: var(--idle-bg); color: var(--text); }
.status-pass { background: var(--pass-bg); color: var(--pass-text); }
.status-fail { background: var(--fail-bg); color: var(--fail-text); }

.pain-box {
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 6px;
  padding: 0.75rem 1rem;
  margin-bottom: 1rem;
}

.pain-box h3 {
  margin: 0 0 0.4rem 0;
  font-size: 0.95rem;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
}

th, td {
  text-align: left;
  padding: 0.6rem 0.5rem;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}

.site-footer {
  color: var(--muted);
  font-size: 0.85rem;
  margin: 1.5rem 0;
}
"""

UI_JS = """(function () {
  "use strict";

  const textarea = document.getElementById("payload-input");
  const modeBadge = document.getElementById("detected-mode");
  const statusBanner = document.getElementById("status-banner");
  const painBox = document.getElementById("pain-box");
  const painList = document.getElementById("pain-list");
  const issuesBody = document.getElementById("issues-body");
  const fileInput = document.getElementById("file-input");
  const dropZone = document.getElementById("drop-zone");

  function clearChildren(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function detectEndpoint(text) {
    const trimmed = text.trim();
    if (trimmed.startsWith("<")) {
      return { endpoint: "/v1/validate/ern43", label: "DDEX ERN 4.3 XML" };
    }
    if (trimmed.includes("\nACK") || trimmed.startsWith("ACK")) {
      return { endpoint: "/v1/explain/ack", label: "CISAC CWR ACK/MSG" };
    }
    return { endpoint: "/v1/validate/cwr", label: "CISAC CWR v2.1/v2.2" };
  }

  function appendIssueRow(sev, code, loc, msg) {
    const tr = document.createElement("tr");
    const cells = [sev, code, loc, msg];
    for (const val of cells) {
      const td = document.createElement("td");
      td.textContent = val;
      tr.appendChild(td);
    }
    issuesBody.appendChild(tr);
  }

  async function loadSample(kind) {
    const res = await fetch("/v1/samples/" + kind);
    if (res.ok) {
      const data = await res.json();
      textarea.value = data.content || "";
      const detected = detectEndpoint(textarea.value);
      modeBadge.textContent = "Auto-detect: " + detected.label;
    }
  }

  async function runValidation() {
    const text = textarea.value;
    const detected = detectEndpoint(text);
    modeBadge.textContent = "Auto-detect: " + detected.label;

    clearChildren(issuesBody);
    clearChildren(painList);
    painBox.hidden = true;

    const res = await fetch(detected.endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content: text })
    });
    const data = await res.json();

    if (detected.endpoint === "/v1/explain/ack") {
      statusBanner.className = "status-banner status-pass";
      statusBanner.textContent = "Parsed " + (data.total_acks || 0) + " ACK record(s).";
      for (const ack of data.acks || []) {
        const details = ack.status_label + " - " + ack.remediation;
        appendIssueRow(ack.status_code, ack.submitter_work_id, ack.work_title, details);
      }
      return;
    }

    if (data.valid) {
      statusBanner.className = "status-banner status-pass";
      statusBanner.textContent = "PASS: " + (data.summary || "Valid");
    } else {
      statusBanner.className = "status-banner status-fail";
      statusBanner.textContent = "FAIL: " + (data.summary || "Invalid");
    }

    const pains = data.pain_prevented_summary || [];
    if (pains.length > 0) {
      painBox.hidden = false;
      for (const p of pains) {
        const li = document.createElement("li");
        li.textContent = p;
        painList.appendChild(li);
      }
    }

    for (const issue of data.issues || []) {
      const textMsg = issue.message + (issue.remediation ? " Remediation: " + issue.remediation : "");
      appendIssueRow(issue.severity, issue.code, issue.location || "-", textMsg);
    }
  }

  document.getElementById("btn-sample-ern").addEventListener("click", function () { loadSample("ern43"); });
  document.getElementById("btn-sample-cwr").addEventListener("click", function () { loadSample("cwr"); });
  document.getElementById("btn-sample-ack").addEventListener("click", function () { loadSample("ack"); });
  document.getElementById("btn-validate").addEventListener("click", runValidation);

  fileInput.addEventListener("change", async function (ev) {
    const file = ev.target.files && ev.target.files[0];
    if (file) {
      textarea.value = await file.text();
    }
  });

  dropZone.addEventListener("dragover", function (ev) { ev.preventDefault(); });
  dropZone.addEventListener("drop", async function (ev) {
    ev.preventDefault();
    const file = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
    if (file) {
      textarea.value = await file.text();
    }
  });
})();
"""
