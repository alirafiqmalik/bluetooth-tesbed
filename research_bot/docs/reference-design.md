# Bluetooth Formal-Model Security Research Bot

**Status:** revised design specification — no implementation

## 1. Mission

Given a user-approved Bluetooth protocol scope and security question, the system produces a reviewable formal-model candidate, searches for a security-property violation, and—only after formal and human review—runs a bounded experiment on an authorized Bluetooth lab setup to support or refute the candidate.

The system produces evidence, not autonomous vulnerability claims. A formal result is conditional on its model and assumptions; a lab observation is conditional on the device, firmware, test conditions, and captured evidence.

## 2. Scope and safety boundary

### In scope

- Bluetooth Classic (BR/EDR), Bluetooth Low Energy (LE), and Bluetooth Mesh protocol behavior
- Pairing, bonding, key agreement, reconnection, session lifecycle, concurrency, multipoint state, and cross-transport interactions
- Formal-model properties: secrecy, authentication, agreement, reachability, authorization/state consistency, and bounded trace equivalence
- Experiments only on user-authorized, registered lab devices and approved test adapters

### Hard exclusions

- Testing third-party or unregistered devices
- Intercepting third-party connections
- Raw packet/LMP forging or radio capabilities not present in the approved lab harness
- Arbitrary shell commands, raw opcodes, free-form filesystem access, or direct LLM control of Bluetooth services
- Unbounded retries, scanning, pairing attempts, or unattended hardware tests

## 3. System at a glance

```text
User scope + Bluetooth spec excerpts + known-attack catalog
                         |
                         v
              Model-planning agent (LLM)
      emits a structured, reviewable model request
                         |
                  [Human Gate 1]
                         |
                         v
          Model builder: constrained SAPIC+ source
                         |
                         v
      Validation: parse, translate, regress, diff assumptions
                         |
                         v
       Formal analysis: Tamarin / ProVerif / DeepSec
                         |
                         v
       Evidence classifier + known-attack comparison
                         |
                  [Human Gate 2]
                         |
                         v
   Test-plan LLM --> deterministic safety gateway --> lab harness
                         |
                         v
       captures + replay record + finding/negative-result store
```

## 4. Phase 0 — reconnaissance corpus (required first)

Build this corpus before model-generation or autonomous research workflows. It is a benchmark and retrieval source, not proof that a newly generated model is correct.

### 4.1 Sources

- Bluetooth SIG security notices and specification errata
- NVD/CVE records and vendor advisories
- Peer-reviewed papers, artifacts, and repositories containing Bluetooth formal models
- Existing Tamarin, ProVerif, SAPIC+, and DeepSec models with license and provenance recorded

### 4.2 Inclusion rule

Catalog only attacks where the root cause can plausibly be expressed in a symbolic protocol/state model. Typical examples include message-flow confusion, pairing-mode confusion, authentication/agreement failures, key/identity binding failures, state-machine authorization errors, replay, downgrade, and session confusion.

Exclude primarily implementation-only defects unless they require a protocol property violation that can be formally modeled. Examples: memory corruption, RF jamming, malformed-parser crashes, side channels, and vendor-specific logic bugs with no protocol-level abstraction.

### 4.3 Catalog record

```text
attack_id                 stable internal ID
external_ids[]            CVE, advisory, paper DOI/URL
protocol_area             BR/EDR | LE | Mesh | profile
spec_version_range        affected and fixed versions if known
root_cause_class          controlled taxonomy
formalizability           direct | partial | unsuitable
security_properties[]     secrecy | agreement | authentication | etc.
adversary_capabilities[]  declared symbolic capabilities
minimal_trace             normalized abstract attack sequence
preconditions             pairing mode, bonded state, proximity, etc.
lab_observability         yes | partial | no
model_refs[]              source, license, commit/hash, tool version
validation_status         reproduced-model | literature-only | disputed
limitations[]             what the abstraction omits
provenance                retrieval date, source hash, curator review
```

### 4.4 Corpus quality gates

```text
Discover --> de-duplicate --> classify --> source review
    --> map to spec clauses --> normalize trace
    --> map to model/property --> curator approval --> versioned release
```

A catalog item may be used as a regression fixture only after an expert has approved its trace, property mapping, and source provenance. “Not rediscovered” means only that the current model/tool/property set did not reproduce it; it does not validate the model.

## 5. User-to-model workflow

### 5.1 Required user input

```text
Protocol scope:          e.g., LE Secure Connections pairing
Spec version:            exact Core Spec/profile version
Roles and assets:        initiator, responder, bond, session key, identity
Security question:       e.g., can an unauthenticated peer gain agreement?
Allowed adversary:       selected from an explicit capability list
Target evidence:         formal-only | lab-observable | both
Authorized lab setup:    registry IDs only; optional until Gate 2
```

### 5.2 Model-planning output

The LLM does **not** directly author an accepted model. It creates a typed `ModelPlan` containing:

- exact spec clauses and quoted semantic notes stored as citations
- entities, long-lived state, messages, events, and trust boundaries
- adversary capabilities and prohibited capabilities
- selected property templates and their informal meaning
- mapping to prior catalog items and existing-model fragments
- proposed SAPIC+ profile and supported backend targets
- explicit abstraction ledger: omitted details, bounds, and expected impact
- expected lab observation if the user requests lab confirmation

A reviewer approves, edits, or rejects this plan at Gate 1.

### 5.3 Constrained model construction

```text
Approved ModelPlan
       |
       +--> reuse reviewed fragment where available
       +--> apply approved modeling templates / mutation operators
       +--> generate SAPIC+ candidate
       +--> semantic diff + abstraction ledger update
       +--> deterministic syntax and translation checks
```

Free-form model generation cannot bypass this path. Any new modeling primitive, cryptographic assumption, event, or attacker action requires a reviewer decision and a new regression fixture.

## 6. Formal-analysis contract

### 6.1 Backend responsibilities

| Property question | Primary backend | Output meaning |
|---|---|---|
| Can a bad state or trace occur? | Tamarin | Constructive trace or no violation found in the stated model |
| Does secrecy/authentication hold in supported translated fragment? | ProVerif / GSVerif profile | Backend-specific result; abstractions and translation limits recorded |
| Can two bounded behaviors be distinguished? | DeepSec | Bounded-session equivalence result or inconclusive |

SAPIC+ is a common input only for a documented supported subset. Each run must record the source hash, translation profile, backend version, warnings, property encoding, and applicable bounds.

### 6.2 Mandatory validation sequence

```text
1. Parse and type-check SAPIC+ candidate
2. Verify allowed language/profile subset
3. Translate to each selected backend
4. Reject unexpected warnings or unsupported constructs
5. Re-run frozen baseline regression properties
6. Run mutation/model-specific preservation obligations
7. Run target property
8. Save model, translation, logs, trace/proof artifact, and assumptions
```

A translation failure is `unsupported-under-profile`, not evidence for or against the property. A timeout is `inconclusive`, never `secure`.

### 6.3 Evidence labels

```text
E0  Invalid, unsupported, or backend error
E1  Structurally valid model candidate
E2  Formal candidate under explicit model assumptions
E3  Independently reviewed or cross-checked formal candidate
E4  Lab-observed candidate on authorized equipment
E5  Reproduced result with preserved evidence and known version scope
E6  Expert-reviewed research finding; novelty/disclosure reviewed
```

Use these result labels:

```text
no-violation-found-in-model
formal-candidate
model-or-encoding-artifact
backend-specific-candidate
inconclusive
lab-observed
refuted-in-lab
reproduced-research-finding
```

## 7. Known-attack regression use

```text
Known attack catalog + existing formal models
                |
                v
      Select fixture matching user scope
                |
                v
  Run model/property/trace regression suite
                |
     +----------+-----------+
     |                      |
expected behavior      unexpected behavior
     |                      |
retain fixture       block autonomous escalation;
                    open model-review task
```

Regression fixtures test that a model family and property encoding continue to reproduce known behavior. They do not prove completeness and must not cause the system to force a new hypothesis to match a known attack.

## 8. Formal-to-lab bridge

A formal candidate may proceed to lab review only if all fields below are present:

```text
- Exact model and property hashes
- Explicit attacker capabilities and assumptions
- Minimal formal trace
- Capability mapping: formal action -> permitted harness action
- Expected observable signal in capture/parser terms
- Authorized device/firmware and test-adapter registry IDs
- Bounded plan, stop conditions, rollback/restoration steps
- Gate 2 approval token
```

If a formal action cannot be mapped to a permitted harness action, classify it as `formal-only` or `not-lab-observable`; do not substitute a stronger real-world capability.

## 9. Lab-execution architecture

```text
A4 test-plan LLM (untrusted JSON only)
                 |
                 v
      Deterministic policy gateway
  schema + signed approval + device registry
  rate limits + session interlock + mutex
                 |
                 v
       Fixed dispatch-table executor
                 |
                 v
  approved lab device + capture collection
                 |
                 v
     parser + result validator + evidence store
```

The gateway rejects unknown fields, devices, verbs, approval tokens, policy violations, or missing capture requirements. The executor has no shell evaluation and exposes only explicitly approved harness functions.

### 9.1 Lab authorization record

```text
device_registry_id
owner and authorization scope
physical lab location
firmware/build identity
permitted transports and operations
approved adapter binding
validity window and revocation status
operator/session attestation
```

### 9.2 Required controls

- One live plan per adapter
- Mandatory capture start/stop and evidence hashing
- Per-device and per-campaign attempt/time budgets
- Immediate stop on unexpected behavior, policy breach, or capture failure
- Device-state restoration procedure after every run
- Immutable evidence upload before a result may be labeled `lab-observed`

## 10. Human gates

### Gate 1 — model and research approval

Approve only when scope, user intent, formalizability, source clauses, model plan, attacker capabilities, property meaning, abstraction ledger, and relevant regression fixtures are reviewed.

### Gate 2 — experiment authorization

Approve only when the formal candidate is adequately evidenced, the proposed test is minimally sufficient, the target is authorized, the expected signal is measurable, and stop/rollback controls are complete.

## 11. Deterministic orchestration

```text
IDLE -> RECON-CORPUS -> MODEL-PLAN -> GATE1
     -> BUILD -> VALIDATE -> PROVE -> CLASSIFY
     -> NOVELTY/PRIOR-ART -> GATE2 -> TEST-GATEWAY
     -> EXECUTE -> STORE -> FEEDBACK -> IDLE
```

The state machine—not prompts—controls retries, concurrency, budgets, idempotency, and transitions. Persist every state transition; re-entry with the same input hashes must be a no-op. In-flight proofs may be requeued after a crash, but never treated as completed.

## 12. Storage and reproducibility

```text
campaign/
  manifest.json             scope, gates, budgets, status, tool pins
  model-plan/               user request, citations, abstraction ledger
  corpus-snapshot/          catalog release and source hashes
  models/                   SAPIC+, generated targets, semantic diffs
  proofs/                   queries, logs, traces, verdict records
  tests/                    approved plans, captures, parser output
  results/                  evidence-level records and decisions
  regressions/              known-attack fixtures
  audit/                    hash-chained transition log
  toolchain.lock            tool/prompt/schema/profile versions
```

Store text in version control and large captures through content-addressed storage. Audit entries should be hash-chained, periodically signed, and replicated to an immutable/off-host location. Corrections are new records, never edits.

## 13. Failure handling

| Failure | Required result |
|---|---|
| Unsupported translation | `unsupported-under-profile`; retain artifacts |
| Backend error | `backend-error`; retry only under deterministic policy |
| Timeout | `inconclusive`; do not infer security |
| Known attack not reproduced | block escalation; model-review task |
| Formal trace needs unavailable capability | `formal-only` / not lab observable |
| Lab capture mismatch | `refuted-in-lab` or `inconclusive`, with assumptions reviewed |
| Hardware/capture anomaly | stop, preserve evidence, restore state, human review |

## 14. Build sequence (design roadmap)

1. Define taxonomy, provenance rules, and the known-attack/model corpus.
2. Create the formalization profile contract and curated regression fixtures.
3. Specify the user input schema, ModelPlan schema, abstraction ledger, and review UI/workflow.
4. Define the constrained SAPIC+ model-template library and semantic-diff requirements.
5. Specify per-backend translators, validation gates, result records, and evidence labels.
6. Specify the deterministic test gateway, device registry, and manual lab procedure.
7. Specify the orchestration state machine and campaign store.
8. Only then design autonomous proposal, retrieval, and novelty-ranking agents.

## 15. Acceptance criteria

The design is ready for implementation planning only when it can demonstrate, on a reviewed corpus release:

- provenance and formalizability classification for every catalog fixture
- at least one curated formal model per supported protocol area or an explicit coverage gap
- reproducible baseline runs with pinned toolchains
- a documented expected result for every regression fixture
- a blocked escalation when a regression fails or a translation profile is unsupported
- a complete formal-to-lab mapping for every proposed live experiment
- a gateway rejection test for unauthorized device, missing approval, unknown verb, malformed plan, exceeded budget, and missing capture
- end-to-end reconstruction of one campaign from hashes and audit records

## 16. Decisions still needed

- Which Bluetooth areas form the first release: BR/EDR pairing, LE pairing, Mesh, or a single narrow subset?
- What exact lab harness capabilities are approved and stable enough to be part of the formal-to-lab mapping?
- Who acts as the required model reviewer and Gate 2 experiment authorizer?
- Which licenses are acceptable for importing model repositories and paper artifacts?
- What standard defines independent reproduction for an E5 result?
