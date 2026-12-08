"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "..");
require("../docs/workspace/schemas.js");
require("../docs/workspace/core.js");

test("embedded schemas match canonical contracts", () => {
  for (const kind of ["request", "report"]) {
    assert.deepEqual(SR_SCHEMAS[kind], JSON.parse(fs.readFileSync(path.join(root, "schemas", kind + "-v1.json"))));
  }
});
test("strict JSON parsing rejects duplicate keys, malformed and bounded data", () => {
  for (const input of ['{"a":1,"\\u0061":2}', '{"a":1,}', '[1,]', '1e999', 'true false',
    "[".repeat(66) + "0" + "]".repeat(66), " ".repeat(SR.limit + 1)]) {
    assert.throws(() => SR.parse(input));
  }
  const value = SR.parse('{"__proto__":{"polluted":true},"emoji":"😀","n":1}');
  assert.equal(Object.getPrototypeOf(value), null);
  assert.equal({}.polluted, undefined);
  assert.equal(value.emoji, "😀");
});
test("fixture validation rejects invalid bounds, fields and types", () => {
  const input = JSON.parse(fs.readFileSync(path.join(root, "examples/rehearsal.json")));
  assert.equal(SR.request(input).mode, "rehearse");
  for (const change of [{rows: 0}, {workers: 5}, {rows: true}, {scenario: "SQL"}, {sql: "SELECT 1"}]) {
    assert.throws(() => SR.request({...input, ...change}));
  }
});
test("offline and error report contracts", () => {
  const good = {schema_version: 1, mode: "check", status: "ok", findings: [],
    evidence: {lock_ms: 20, lock_budget_ms: 200}, error: null};
  assert.equal(SR.validate(good, "report"), good);
  for (const change of [{schema_version: 2}, {status: "findings"}, {extra: 1},
    {evidence: {lock_ms: -1, lock_budget_ms: 200}}]) {
    assert.throws(() => SR.validate({...good, ...change}, "report"));
  }
  const error = {schema_version: 1, mode: null, status: "error", findings: [],
    evidence: null, error: {code: "invalid_json"}};
  assert.equal(SR.validate(error, "report"), error);
});
test("schema diff preserves order", () => {
  assert.deepEqual(SR.difference(["id", "payload"], ["id", "note"]),
    {added: ["note"], removed: ["payload"], retained: ["id"]});
});

test("R16 golden reports preserve v1 compatibility", () => {
  const baseline = JSON.parse(fs.readFileSync(path.join(root, "tests/fixtures/r16-contract-baseline.json")));
  for (const item of baseline.offline_cases) assert.equal(SR.validate(item.report, "report"), item.report);
  const legacy = baseline.illustrative_live_report;
  assert.equal(SR.validate(legacy, "report"), legacy);
  const current = {...legacy, evidence: {...legacy.evidence, image: "sha256:" + "1".repeat(64)}};
  assert.equal(SR.validate(current, "report"), current);
  assert.throws(() => SR.validate({...current, evidence: {...current.evidence, image: "postgres:latest"}}, "report"));
});
