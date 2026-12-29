"use strict";
const frame = document.getElementById("workspace");
const result = document.getElementById("result");
const assert = (value, message) => { if (!value) throw Error(message); };
const wait = async predicate => {
  for (let i = 0; i < 100; i++) {
    if (predicate()) return;
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  throw Error("Timed out waiting for workspace");
};
async function run() {
  const d = frame.contentDocument, w = frame.contentWindow, $ = id => d.getElementById(id);
  $("demo").focus();
  $("demo").click();
  assert(d.activeElement === $("report-title"), "demo heading did not receive focus");
  assert(!$("report").hidden, "demo not visible");
  assert($("source").textContent.includes("FABRICATED"), "demo not labelled");
  assert($("schema").textContent.includes("payload"), "schema diff absent");
  assert($("locks").querySelectorAll("meter").length === 4, "lock meters absent");
  assert($("clients").textContent.includes("Probe failed"), "client evidence absent");
  assert(d.documentElement.scrollWidth <= frame.clientWidth + 1, "mobile overflow");
  $("filter").value = "column_removed";
  $("filter").dispatchEvent(new w.Event("input"));
  assert($("finding-count").textContent.startsWith("1 of"), "filter failed");
  $("clear").focus();
  $("clear").click();
  assert(d.activeElement === $("clear"), "clear lost focus");
  assert($("report").hidden && !$("raw").textContent, "clear failed");
  function importText(text) {
    const transfer = new w.DataTransfer();
    transfer.items.add(new w.File([text], "evidence.json", {type: "application/json"}));
    $("report-file").files = transfer.files;
    $("report-file").dispatchEvent(new w.Event("change"));
  }
  const payload = "<img src=x onerror=alert(1)>";
  importText(JSON.stringify({schema_version: 1, mode: "check", status: "findings",
    findings: [{code: "column_removed", table: payload, column: "x"}],
    evidence: {lock_ms: 20, lock_budget_ms: 200}, error: null}));
  await wait(() => !$("report").hidden);
  assert(d.activeElement === $("report-title"), "import did not focus report heading");
  assert($("findings").textContent.includes(payload), "literal report content absent");
  assert(!$("findings").querySelector("img"), "untrusted markup interpreted");
  importText('{"schema_version":1,"schema_version":2}');
  await wait(() => $("message").textContent.includes("rejected"));
  assert($("report").hidden, "invalid report remained visible");
  let captured;
  w.URL.createObjectURL = blob => { captured = blob; return "blob:fixture-test"; };
  w.URL.revokeObjectURL = () => {};
  w.HTMLAnchorElement.prototype.click = function () {};
  $("fixture-form").requestSubmit();
  assert(captured instanceof w.Blob, "request download not created");
  const request = JSON.parse(await captured.text());
  assert(w.SR.validate(request, "request").input.rows === 250, "invalid downloaded request");
  assert($("builder-message").textContent.includes("Validated"), "builder did not complete");
  result.textContent = "PASS_WORKSPACE_BROWSER";
}
let started = false;
function start() {
  if (started) return;
  started = true;
  run().catch(error => { result.textContent = "FAIL: " + error.message; });
}
frame.addEventListener("load", start);
if (frame.contentDocument.readyState === "complete" &&
    frame.contentDocument.getElementById("demo")) start();
