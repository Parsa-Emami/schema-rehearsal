# ADR 0002 · Local contract and isolated synthetic execution

**Status:** Implemented in the development candidate; external acceptance pending.

**Context:** R07–R13 require reproducible database change evidence without production credentials or a paid service.

**Decision:** Retain the Python standard-library runtime; use the versioned JSON contract as the public boundary. Run only fixed SQL in a disposable, network-isolated, digest-pinned PostgreSQL container. Separate bootstrap, migration owner and reader roles. Keep the web workspace static and experimental. The restricted adapter maps supported file contents to internal SQL constants; it is not a general migration executor.

**Alternatives:** A network API, arbitrary SQL, full third-party migration runtime, and a Java/Spring implementation would increase operational and dependency surface. Revisit them only after independent demand, architecture and security evidence.

**Consequences:** Reproducible and free local execution; limited schema and migration coverage; Docker is trusted; observations are synthetic and unauthenticated. Contract changes require explicit versioning and coordinated tests. No production readiness or stable API guarantee is implied.

Related: [ADR 0001](0001-local-evidence.md), [architecture](../architecture.md), [threat model](../threat-model.md).
