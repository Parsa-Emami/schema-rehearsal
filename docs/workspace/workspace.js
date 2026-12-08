"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const make = (tag, value, className) => {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = String(value);
    if (className) node.className = className;
    return node;
  };
  const sections = ["metrics", "schema", "integrity", "locks", "clients", "findings", "raw"];
  let current = null, generation = 0;
  const unavailable = node => node.append(make("p", "Not available in this report."));
  function pairs(node, values) {
    const dl = make("dl");
    for (const [key, value] of Object.entries(values)) {
      dl.append(make("dt", key), make("dd", value === null ? "Not measured" : value));
    }
    node.append(dl);
  }
  function list(node, label, items) {
    node.append(make("p", label + " (" + items.length + ")", "diff-label"));
    if (!items.length) { node.append(make("p", "None")); return; }
    const ul = make("ul");
    for (const item of items.slice(0, 100)) ul.append(make("li", item));
    if (items.length > 100) ul.append(make("li", "Additional entries in raw report."));
    node.append(ul);
  }
  function delta(node, name, before, after) {
    node.append(make("h4", name));
    const diff = SR.difference(before, after);
    list(node, "Added", diff.added); list(node, "Removed", diff.removed);
    list(node, "Retained", diff.retained);
  }
  function metric(label, value) {
    const card = make("div", undefined, "metric");
    card.append(make("span", label), make("strong", value));
    $("metrics").append(card);
  }
  function lockMeter(label, lower, upper, budget) {
    $("locks").append(make("h4", label));
    pairs($("locks"), {"Lower (ms)": lower, "Upper (ms)": upper});
    if (lower === null || upper === null || lower > upper) {
      $("locks").append(make("p", "Incomplete or inconsistent interval; no pass inferred."));
      return;
    }
    const max = Math.max(upper, budget ?? 0, 1);
    for (const [name, value] of [["Lower bound", lower], ["Upper bound", upper]]) {
      const meter = make("meter"); meter.min = 0; meter.max = max; meter.value = value;
      meter.setAttribute("aria-label", label + " " + name + ": " + value + " ms");
      const row = make("div", undefined, "meter-row");
      row.append(make("span", name), meter); $("locks").append(row);
    }
    if (budget !== null) $("locks").append(make("p", "Budget: " + budget + " ms — " +
      (lower > budget ? "Exceeded" : upper > budget ? "Uncertain" : "Within observed bounds")));
  }
  function renderFindings() {
    const target = $("findings"); target.replaceChildren();
    if (!current) return;
    const query = $("filter").value.trim().toLowerCase();
    const items = current.findings.filter(item => item.code.toLowerCase().includes(query));
    $("finding-count").textContent = items.length + " of " + current.findings.length + " findings";
    if (!items.length) target.append(make("p", "No matching findings."));
    for (const finding of items.slice(0, 200)) {
      const card = make("article", undefined, "finding");
      card.append(make("code", finding.code));
      const detail = Object.fromEntries(Object.entries(finding).filter(([k]) => k !== "code"));
      if (Object.keys(detail).length) pairs(card, detail);
      target.append(card);
    }
    if (items.length > 200) target.append(make("p", "Showing the first 200; see raw report for all findings."));
  }
  function reset(message) {
    current = null; $("report").hidden = true;
    for (const id of sections) $(id).replaceChildren();
    $("source").textContent = ""; $("status").textContent = "";
    $("finding-count").textContent = ""; $("filter").value = "";
    $("message").textContent = message;
  }
  function render(report, source) {
    reset("Report loaded. Imported values are not independently authenticated.");
    current = SR.validate(report, "report");
    $("source").textContent = source;
    $("status").textContent = report.status === "ok" ? "No findings reported" :
      report.status === "findings" ? "Findings reported" : "Execution error";
    $("status").dataset.state = report.status;
    metric("Mode", report.mode ?? "Unknown"); metric("Findings", report.findings.length);
    metric("Contract", "v" + report.schema_version);
    if (report.status === "error") {
      metric("Error", report.error.code);
      for (const id of ["schema", "integrity", "locks", "clients"]) unavailable($(id));
    } else if (report.mode === "check") {
      for (const id of ["schema", "integrity", "clients"]) unavailable($(id));
      pairs($("locks"), {"Supplied lock time (ms)": report.evidence.lock_ms,
        "Budget (ms)": report.evidence.lock_budget_ms});
      $("locks").append(make("p", "Offline supplied values; not independently measured."));
    } else {
      const e = report.evidence;
      metric("Migration", e.migration.outcome); metric("PostgreSQL", e.postgres_version);
      for (const field of ["columns", "indexes", "constraints"]) {
        delta($("schema"), field[0].toUpperCase() + field.slice(1), e.before[field], e.after[field]);
      }
      const integrity = {};
      for (const field of ["row_count", "id_digest", "payload_digest", "details_count", "details_digest"]) {
        const before = e.before[field], after = e.after[field];
        integrity[field] = before === null || after === null ? "Missing digest / review" :
          before === after ? "Unchanged" : "Changed";
      }
      pairs($("integrity"), integrity);
      pairs($("integrity"), {"Items before / after": e.before.row_count + " / " + e.after.row_count,
        "Details before / after": e.before.details_count + " / " + e.after.details_count});
      lockMeter("Lock hold", e.lock.hold_lower_ms, e.lock.hold_upper_ms, e.lock.budget_ms);
      lockMeter("Lock wait", e.lock.wait_lower_ms, e.lock.wait_upper_ms, null);
      pairs($("locks"), {"Samples": e.workload.lock_wait_samples, "Max query (ms)": e.workload.max_query_ms,
        "Queries": e.workload.queries, "Query errors": e.workload.errors});
      pairs($("clients"), {"Old client": e.clients.old ? "Probe passed" : "Probe failed",
        "New client": e.clients.new ? "Probe passed" : "Probe failed"});
    }
    $("raw").textContent = JSON.stringify(report, null, 2);
    renderFindings(); $("report").hidden = false; $("report-title").focus();
  }
  // Fabricated example, not output from a database or benchmark.
  function demo() {
    const snapshot = {columns: ["id", "payload"], row_count: 100, id_digest: "a".repeat(32),
      payload_digest: "b".repeat(32), details_count: 100, details_digest: "c".repeat(32),
      indexes: ["CREATE UNIQUE INDEX items_pkey ON items (id)"], constraints: ["items_pkey:PRIMARY KEY (id)"]};
    return {schema_version: 1, mode: "rehearse", status: "findings", error: null,
      findings: [{code: "column_removed", column: "payload"}, {code: "client_incompatible", client: "old"},
        {code: "data_preservation_changed", field: "payload_digest"}],
      evidence: {scenario: "destructive", postgres_version: "16 (illustrative)", image: "postgres@sha256:" + "0".repeat(64),
        fixture: {rows: 100, workers: 1, hold_ms: 2000, query_budget_ms: 5000, lock_budget_ms: 3000},
        before: snapshot, after: {...snapshot, columns: ["id"], payload_digest: null},
        migration: {outcome: "committed", elapsed_ms: 2200, exit_code: 0, expected_error_sqlstate: null},
        clients: {old: false, new: true}, lock: {budget_ms: 3000, hold_lower_ms: 1850, hold_upper_ms: 2201,
          wait_lower_ms: 1800, wait_upper_ms: 2050, held_samples: 20},
        workload: {queries: 8, errors: 1, baseline_workers: 1, max_query_ms: 2049,
          lock_wait_samples: 19, observed_wait_span_ms: 1800}}};
  }
  $("demo").addEventListener("click", () => {
    generation++; $("report-file").value = ""; render(demo(), "ILLUSTRATIVE DEMO — FABRICATED VALUES");
  });
  $("clear").addEventListener("click", () => {
    generation++; $("report-file").value = ""; reset("Workspace cleared.");
  });
  $("filter").addEventListener("input", renderFindings);
  $("report-file").addEventListener("change", async () => {
    const token = ++generation, file = $("report-file").files[0];
    reset("Reading report…");
    if (!file) { reset("No report selected."); return; }
    try {
      if (file.size > SR.limit) throw Error("Report exceeds 2 MiB");
      const text = new TextDecoder("utf-8", {fatal: true}).decode(await file.arrayBuffer());
      if (token !== generation) return;
      render(SR.validate(SR.parse(text), "report"), "IMPORTED LOCAL REPORT");
    } catch (_) {
      if (token === generation) reset("Report rejected: invalid UTF-8, JSON, size or v1 contract.");
    }
  });
  $("fixture-form").addEventListener("submit", event => {
    event.preventDefault();
    try {
      const input = {scenario: $("scenario").value};
      for (const name of ["rows", "workers", "hold_ms", "query_budget_ms", "lock_budget_ms"]) input[name] = $(name).valueAsNumber;
      const request = SR.request(input);
      const url = URL.createObjectURL(new Blob([JSON.stringify(request, null, 2) + "\n"], {type: "application/json"}));
      const link = make("a"); link.href = url; link.download = "request.json";
      document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      $("builder-message").textContent = "Validated request prepared for local CLI execution.";
    } catch (_) {
      $("builder-message").textContent = "Invalid configuration. Check the bounded numeric inputs.";
    }
  });
})();
