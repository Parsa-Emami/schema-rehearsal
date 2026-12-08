"use strict";
(() => {
  const schemas = globalThis.SR_SCHEMAS;
  const own = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
  const object = value => value !== null && typeof value === "object" && !Array.isArray(value);
  const limit = 2 * 1024 * 1024;
  const known = new Set(["$schema", "$id", "title", "description", "type", "const", "enum",
    "oneOf", "properties", "required", "additionalProperties", "propertyNames", "items",
    "minItems", "maxItems", "uniqueItems", "minLength", "maxLength", "pattern", "minimum", "maximum"]);

  function matches(value, spec) {
    if (Object.keys(spec).some(key => !known.has(key))) throw Error("Unsupported contract keyword");
    if (spec.oneOf && spec.oneOf.filter(branch => matches(value, branch)).length !== 1) return false;
    if (own(spec, "const") && value !== spec.const) return false;
    if (spec.enum && !spec.enum.includes(value)) return false;
    const types = {object: object(value), array: Array.isArray(value), string: typeof value === "string",
      integer: Number.isSafeInteger(value), number: typeof value === "number" && Number.isFinite(value),
      boolean: typeof value === "boolean", null: value === null};
    if (spec.type && !types[spec.type]) return false;
    if (object(value)) {
      if ((spec.required || []).some(key => !own(value, key))) return false;
      for (const [key, item] of Object.entries(value)) {
        if (spec.propertyNames && !matches(key, spec.propertyNames)) return false;
        const props = spec.properties || {};
        const child = own(props, key) ? props[key] : spec.additionalProperties;
        if (child === false || (object(child) && !matches(item, child))) return false;
      }
    } else if (Array.isArray(value)) {
      if (value.length < (spec.minItems ?? 0) || value.length > (spec.maxItems ?? Infinity)) return false;
      if (spec.uniqueItems && new Set(value.map(item => JSON.stringify(item))).size !== value.length) return false;
      if (spec.items && !value.every(item => matches(item, spec.items))) return false;
    } else if (typeof value === "string") {
      if ([...value].length < (spec.minLength ?? 0) || [...value].length > (spec.maxLength ?? Infinity)) return false;
      if (spec.pattern && !new RegExp(spec.pattern, "u").test(value)) return false;
      if (/[\uD800-\uDFFF]/u.test(value)) return false;
    } else if (typeof value === "number") {
      if (!Number.isFinite(value) || value < (spec.minimum ?? -Infinity) || value > (spec.maximum ?? Infinity)) return false;
    }
    return true;
  }

  // Parse a bounded document without silently collapsing duplicate object keys.
  // JSON.parse handles string escapes; the scanner enforces structure/depth.
  function parse(text) {
    if (typeof text !== "string" || new TextEncoder().encode(text).length > limit) throw Error("Report exceeds 2 MiB");
    let pos = 0, nodes = 0;
    const ws = () => { while (pos < text.length && /[ \t\r\n]/.test(text[pos])) pos++; };
    function fail() { throw Error("Invalid JSON"); }
    function string() {
      const start = pos++;
      while (pos < text.length) {
        const ch = text[pos++];
        if (ch === "\\") { pos++; continue; }
        if (ch === '"') return JSON.parse(text.slice(start, pos));
      }
      fail();
    }
    function value(depth) {
      if (depth > 64 || ++nodes > 100000) throw Error("JSON complexity limit exceeded");
      ws();
      const ch = text[pos];
      if (ch === '"') return string();
      if (ch === "{" || ch === "[") {
        pos++; ws();
        const isObject = ch === "{", end = isObject ? "}" : "]";
        const result = isObject ? Object.create(null) : [];
        if (text[pos] === end) { pos++; return result; }
        while (true) {
          ws();
          if (isObject) {
            if (text[pos] !== '"') fail();
            const key = string();
            if (own(result, key)) throw Error("Duplicate JSON key");
            ws(); if (text[pos++] !== ":") fail();
            result[key] = value(depth + 1);
          } else result.push(value(depth + 1));
          ws(); if (text[pos] === end) { pos++; return result; }
          if (text[pos++] !== ",") fail();
        }
      }
      const start = pos;
      while (pos < text.length && !/[ \t\r\n,\]}]/.test(text[pos])) pos++;
      if (start === pos) fail();
      const item = JSON.parse(text.slice(start, pos));
      if (typeof item === "number" && !Number.isFinite(item)) fail();
      return item;
    }
    const result = value(0); ws();
    if (pos !== text.length) fail();
    return result;
  }

  function validate(value, kind) {
    if (!own(schemas, kind) || !matches(value, schemas[kind])) throw Error("Invalid v1 " + kind + " contract");
    return value;
  }

  function difference(before, after) {
    const old = new Set(before), next = new Set(after);
    return {added: after.filter(x => !old.has(x)), removed: before.filter(x => !next.has(x)),
      retained: before.filter(x => next.has(x))};
  }

  function request(input) {
    return validate({schema_version: 1, mode: "rehearse", input}, "request");
  }

  globalThis.SR = Object.freeze({parse, validate, difference, request, limit});
})();
