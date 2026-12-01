# CarePulse Product System Design

Status: proposed target architecture for product and engineering alignment.
Scope: product boundaries, module ownership, contracts, runtime topology, and migration of Voice intake.
This document does not claim every target capability is implemented. Use the current code and tests as the source of truth for implementation status.

## 1. Product definition

CarePulse is a clinical system of intelligence that accompanies clinicians through a patient encounter. It helps a care team assemble a reliable view of the patient, notice relevant changes and risks, prepare clinical artifacts, and coordinate the next action. The clinician remains responsible for clinical judgment and approval.

CarePulse is not defined by a single model or agent. Its intelligence comes from patient context, longitudinal events, curated clinical knowledge, deterministic checks, specialized tools, and clinician decisions. It should support a complete workflow where evidence and authority permit, and return uncertain or judgment-dependent decisions to a clinician.

The primary unit of work is the **Encounter**. A patient may have many encounters. Each encounter has its own timeline, intake, evidence, drafts, reviews, gates, and outputs. A draft from one encounter must never silently become input to another.

### Product outcomes

- Reduce time clinicians spend collecting and re-entering information.
- Give clinicians a coherent, time-aware view of relevant evidence.
- Surface risks and missing information at the point of decision.
- Prepare drafts that are easy to verify, correct, and hand to the next role.
- Preserve evidence, authorship, approval state, and auditability through the workflow.

Measure success by time to a reviewed artifact, correction and omission rates for important facts, handoff completeness, safety rule performance, and clinician workflow burden. Model accuracy alone is not a product outcome.

## 2. Product principles

1. **Encounter first.** Every workflow starts from an active encounter and carries its identity through UI, API, domain events, drafts, and audit.
2. **One clinical truth with explicit provenance.** Reported, machine-extracted, clinician-confirmed, calculated, and official facts have distinct authorship and status.
3. **Draft before authority.** AI output is proposed work. A user with the required role confirms or rejects it through the applicable gate.
4. **Deterministic rules own hard safety decisions.** Models may organize or explain evidence but cannot weaken a hard block.
5. **Unknown stays unknown.** Missing, negative, and not assessed are distinct states. No empty field silently becomes a reassuring clinical conclusion.
6. **Evidence travels with facts.** A user can inspect the source and time behind a material fact or recommendation.
7. **CarePulse supports the clinician's task.** It can coordinate a complete workflow while returning uncertain or judgment-dependent decisions to the clinician.
8. **Graceful degradation.** If speech, a model, a knowledge source, or a downstream adapter fails, completed work remains available and the UI offers a safe next action.
9. **Privacy is a data-flow constraint.** Audio and transcripts are sensitive clinical information. Processing, storage, retention, and model destinations must be explicit.
10. **One product, replaceable capabilities.** Teams improve bounded capabilities through stable contracts while users experience one CarePulse product.

## 3. Bounded contexts and ownership

Keep the existing Python monorepo and React application. Use package boundaries and contracts before introducing distributed services. A separate deployment is justified by a concrete operational need such as GPU isolation, scaling, or security isolation, and remains behind the CarePulse API contract.

| Context | Owns | Does not own |
|---|---|---|
| Patient and Encounter | Encounter identity, status, clinical timeline, canonical facts and domain events | ASR configuration or presentation state |
| Clinical Intake | Manual, imported, and speech-originated observations; provenance; draft and review lifecycle | Drug safety decisions or official order signing |
| Speech | Audio/transcription adapters, transcript normalization, field extraction and speech evaluation | Encounter authorization, diagnosis, prescribing, safety approval or signing |
| Clinical Decision Support | Deterministic scores, clinical rules, evidence assembly, recommendations and explanation | Raw audio capture or UI workflow state |
| Pharmacy Safety | Drug normalization, allergy/DDI/renal/hepatic/pregnancy checks and hard-block semantics | Model-generated overrides |
| Nursing Workflow | Nursing assessment and plan, task schedules, MAR interpretation and role-specific review | Physician-only order authoring |
| Knowledge | Curated, versioned standards and specialty content | Patient-specific facts |
| Governance | Authentication, role authorization, audit, retention, consent and release controls | Clinical inference |
| Presentation | HTTP DTOs, API routing, UI state and user interaction | Clinical policy or persistence internals |
| Infrastructure | Database, event store, FHIR/HIS adapters, model clients, file/audio storage | Domain decisions |

### Current code mapping

- Domain and contracts: `core/domain/`
- Clinical application and orchestration: `core/agents/`
- Bounded clinical modules: `core/clinical_domains/`
- Adapters and technical services: `core/infrastructure/`
- API: `backend/app/presentation/`
- Web application: `frontend/src/`
- Curated medical content: `knowledge/`
- Speech currently lives under `voiceform/src/v2t/` and its UI under `frontend/src/voice/`
- Speech-to-safety handoff currently lives under `core/agents/intake_review.py`

The Speech code's package path is a migration boundary, not a reason to duplicate it. Preserve its pipeline and tests while moving ownership and application wiring into CarePulse.

## 4. OOP and dependency design

Use objects where they represent a domain concept, policy, or replaceable adapter. Keep data-transfer models explicit and immutable where appropriate. Do not create a class solely to wrap a function or add a generic framework without a product need.

### Domain objects

- **Encounter aggregate** owns encounter-scoped state and validates legal changes.
- **ClinicalFact** is a value with code/name, value and unit, clinical time, recorded time, status, provenance, and optional evidence references.
- **EvidenceReference** points to a transcript segment, source document, observation, or imported resource.
- **IntakeDraft** is untrusted, machine-assisted or manually entered proposed information.
- **ReviewedIntake** is the clinician-confirmed subset of an intake draft, with reviewer, time, and revision.
- **ClinicalProposal** is a recommendation or artifact in draft state with evidence, rule/knowledge versions, and review state.
- **DomainEvent** records a meaningful state transition and its actor and cause.
- **GateDecision** records approval, rejection, permitted override, required role, and reason.

Domain entities do not depend on FastAPI, React, SQLAlchemy, ASR libraries, LLM SDKs, or a specific database.

### Application services

Application services coordinate a use case and depend on domain ports. They own transaction boundaries and idempotency.

- `CreateEncounterIntake`
- `SubmitTranscript`
- `BuildIntakeDraft`
- `ReviewIntakeField`
- `RunSafetyReview`
- `ApproveClinicalArtifact`

Each use case accepts a typed command and returns a typed result. Avoid passing arbitrary dictionaries through multiple layers.

### Ports and adapters

Define ports at application/domain boundaries and implement them in infrastructure or capability packages.

- `SpeechRecognizer`: audio → transcript segments
- `TranscriptNormalizer`: raw transcript → normalized transcript with reversible mappings
- `IntakeExtractor`: transcript + form definition → grounded draft
- `EncounterRepository`: load and save encounter state
- `KnowledgeRepository`: retrieve versioned approved knowledge
- `SafetyReview`: evaluate an approved bundle using deterministic checks
- `AuditWriter`: append actor and state transitions
- `AudioStore`: optional encrypted, consent-bound temporary audio storage

The composition root wires adapters. Domain code never discovers implementations through hidden imports. Migrate dynamic service lookup gradually to constructor injection at use-case boundaries.

### Dependency direction

```text
frontend → presentation API → application use cases → domain contracts
                                      ↓
                                ports/interfaces
                                      ↑
                         infrastructure adapters
                                      ↓
                       external models, databases, HIS
```

Clinical policy modules may implement domain services or ports. Infrastructure depends inward on domain contracts. Domain code does not import outward.

## 5. Canonical intake and evidence contracts

Use one versioned contract for speech drafts and a separate contract for clinician-reviewed input. The contracts represent different authority states.

### Speech Intake Draft v1

Top-level fields:

- `schema_version`, `draft_id`, `encounter_id`, `form_id`, `form_version`
- `transcript`: language, segments, timing, speaker when known, recognizer metadata
- `facts[]`: field key, typed value, unit, status, confidence, evidence references, extraction provenance
- `warnings[]`: ambiguous spans, unsupported fields, low confidence, partial processing
- `processing`: stage completion and correlation/idempotency identifiers

A fact carries status such as `present`, `negative`, `unknown`, or `not_assessed` where relevant. Allergy and medication history use `unknown`, `none_confirmed`, or `present`. These meanings must not be inferred from an empty list.

Every extracted positive or negative claim cites transcript spans. Quotes are verifiable against the referenced segment. Preserve raw transcript and any normalized text relationship so a correction can be traced. Confidence is a review signal, never proof of correctness.

Clinical vocabularies and forms are versioned. Common intake contains shared facts. Specialty fields are selected by `form_id` and schema version instead of embedding one specialty's assumptions into the common contract.

### Reviewed Intake v1

A review command references `draft_id` and `draft_revision`, then records per-field decision, edited value, reviewer identity/role, timestamp, and required reason. The server verifies authorization and that the reviewed revision is current.

Only reviewed facts may be mapped into the existing `ApprovedIntakeBundle` accepted by `review_intake()`. Map allergy status, medication status, eGFR and source facts explicitly. A Speech draft must never be passed directly to deterministic safety review.

### Idempotency and concurrency

- Every mutating command carries an idempotency key scoped to encounter and operation.
- Repeating a command returns the prior result.
- Reviews and safety results are bound to an encounter revision and input hash.
- Any relevant fact edit invalidates downstream results tied to the old revision.
- A worker result for a superseded draft is marked stale or discarded, never applied to the current encounter.

## 6. Speech processing design

Speech owns the transformation from audio to a grounded, editable draft:

```text
Audio capture
  → format and size checks
  → on-prem SpeechRecognizer
  → timestamped Transcript
  → normalization with source mapping
  → IntakeExtractor
  → evidence and schema validation
  → IntakeDraft
  → clinician field review
  → ReviewedIntake
  → CarePulse application use cases
```

Speech may use rules, local models, or approved model adapters behind ports. It does not choose treatment, validate drug interactions, generate authoritative orders, sign an artifact, or declare a clinician-confirmed fact true.

Audio and transcript handling require explicit consent and retention policy. For real clinical use, raw audio and transcript stay within the approved hospital boundary. Cloud processing is disabled unless governance approves that destination and data class. Logs contain tracing identifiers, timings, counts, and error codes, never transcript text, audio bytes, or field values.

An unavailable model must not erase transcript or draft state. Retry only the failed stage with the same idempotency key. If transcript exists but extraction failed, allow transcript review or re-extraction. If ASR failed, offer retry or manual entry.

## 7. API and product workflow

The active encounter is selected in the CarePulse workspace. Speech is an intake mode within that encounter, not a separate patient workflow.

Suggested API surface under the existing API prefix:

- `POST /encounters/{encounter_id}/intake-sessions`
- `POST /encounters/{encounter_id}/intake-sessions/{session_id}/audio`
- `POST /encounters/{encounter_id}/intake-sessions/{session_id}/transcript`
- `POST /encounters/{encounter_id}/intake-drafts/{draft_id}/reviews`
- `GET /encounters/{encounter_id}/intake-drafts/{draft_id}`
- `POST /encounters/{encounter_id}/intake-drafts/{draft_id}/safety-review`

The current `/vf` API can remain as a compatibility adapter while clients migrate. It must be authenticated and authorize against the encounter. Same-origin routing alone does not provide authentication, encounter authorization, idempotency, or audit.

UI sequence:

1. Open a patient encounter and see current context.
2. Choose voice or manual intake without leaving the encounter.
3. Record and see recording state, consent state, and processing progress.
4. Review a draft grouped by clinical section, with missing and uncertain items surfaced.
5. Select a fact to inspect transcript evidence and edit or reject it.
6. Confirm reviewed intake. Display facts that remain unknown or not assessed.
7. Run deterministic review on the reviewed revision and show blocks, cautions, and missing prerequisites.
8. Route resulting artifacts to role-appropriate gates. Keep export, signature, and order activation as distinct actions.

Color is supplemental. Status uses text, icon/shape, accessible labels, keyboard operation, and screen-reader announcements. Service errors preserve completed steps and offer contextual retry.

## 8. Repository structure target

Adopt this target incrementally. Avoid moving all code in one change.

```text
CarePulse/
├── backend/
│   └── app/
│       ├── presentation/            # FastAPI routers, auth and HTTP DTO mapping
│       └── application/             # Use cases, commands, transactions
├── core/
│   ├── domain/                      # Encounter, facts, events, gates, ports
│   ├── clinical_domains/            # Doctor, pharmacy, nursing policies
│   ├── agents/                      # AI orchestration and tool composition
│   └── infrastructure/              # Persistence and external adapters
├── capabilities/
│   └── speech/
│       ├── domain/                  # Transcript, Draft, Evidence, form contracts
│       ├── application/             # transcribe, normalize, extract use cases
│       ├── adapters/                # local ASR and extraction implementations
│       └── evaluation/              # synthetic fixtures and metrics
├── frontend/src/
│   ├── encounter/                   # active encounter shell and navigation
│   ├── intake/                      # common intake UI, voice/manual modes
│   ├── ward/                        # role workflows and clinical artifacts
│   └── chat/                        # secondary read-only assistance surface
├── knowledge/                       # approved, versioned clinical knowledge
├── tests/
│   ├── architecture/                # import-direction and contract checks
│   ├── application/
│   ├── clinical/
│   └── presentation/
└── docs/
```

Keep `voiceform/src/v2t` temporarily as the implementation package. Move it into `capabilities/speech` only after import boundaries, package tests, and deployment wiring are explicit. This avoids a risky bulk move while setting clear ownership.

## 9. UI/UX direction

CarePulse is an operational clinical workspace. Its visual hierarchy prioritizes patient/encounter identity, current clinical state, pending clinician decisions, and the next safe action.

- Put voice intake inside the active encounter and carry encounter context through every route and request.
- Make primary actions specific to their outcome: start recording, stop and review, confirm facts, inspect safety review, approve through gate.
- Separate reported, extracted, edited, clinician-confirmed, and official states in labels and audit history.
- Show transcript evidence on demand beside the field, not as a second competing workflow.
- Surface unresolved or safety-relevant work before routine sections. Low confidence must not be the only route to review.
- Keep safety blocks visually persistent and readable. Keep lower-priority notices quiet.
- Remove demo-only controls and timing comparisons from production clinician views.
- Support keyboard-first field review, narrow screens, reduced motion, and assistive technology.
- Keep chat secondary and context-aware. The primary workspace is structured clinical work.

Validate with observed tasks: create/review intake, correct a negated symptom, verify allergy state, resolve a safety warning, and hand off to pharmacy or nursing. Measure time, correction rate, missed facts, and navigation errors.

## 10. Testing and quality gates

- Domain tests cover state transitions, tri-state semantics, provenance, gate permissions, and revision invalidation.
- Contract tests validate schema evolution, evidence references, units, and specialty catalogs.
- Adapter tests use fake recognizers and extractors. Default tests never call cloud models or access real audio.
- Use synthetic conversations as a baseline only. Add tests by error category and report per-field precision/recall, hallucinations, dangerous polarity errors, and confidence calibration.
- Application tests cover idempotent retries, concurrent review, stale model responses, authorization, and failed dependencies.
- UI tests cover recording states, transcript-to-field navigation, keyboard review, encounter switching, and recovery.
- Architecture checks prohibit inward imports from domain to application/presentation/infrastructure and prevent Speech modules from importing clinical safety internals.
- Root test discovery includes Voice tests and does not need a second project root.

No clinical threshold, model accuracy, workflow time saving, or production readiness is assumed from synthetic tests. Report measurements with dataset and conditions.

## 11. Migration plan

### Phase 0: Align
- Treat this document as the proposed target and review it with product, engineering, and clinical owners.
- Mark current, proposed, and clinically unapproved behavior in product docs.
- Agree the intake contract and privacy boundary before real-patient audio.

### Phase 1: One environment, one deployment entry point
- Keep Voice source in its current package.
- Add Voice dependencies to the root lockfile and root test discovery.
- Serve compatibility routes through CarePulse or an authenticated gateway.
- Ensure local/on-prem is the default for clinical audio.
- Add endpoint tests for authorization, synthetic guard, and encounter binding.

### Phase 2: Encounter-bound intake vertical slice
- Add an intake-session use case bound to an existing encounter.
- Adapt the current draft into the versioned intake contract.
- Add review commands and persist review/audit state under the existing storage policy.
- Map only reviewed facts to `ApprovedIntakeBundle`.
- Put the UI inside `PatientWorkspace` and cover encounter switching and recovery.

### Phase 3: Ownership cleanup
- Move speech core behind `capabilities/speech` ports without changing the public contract.
- Keep specialty treatment content and generation in clinical decision support.
- Retire duplicate logic only after callers move and parity checks pass.
- Remove compatibility routes and configuration after frontend and deployment consumers migrate.

### Phase 4: Clinical pilot
- Complete security, consent, retention, threat, and clinical safety review.
- Pilot on approved synthetic or consented data in the approved environment.
- Compare against manual workflow and establish acceptance thresholds with clinical owners.
- Expand specialties through versioned form packs and review.

## 12. Decisions with named owners

- Which roles may record, review, edit, and approve each intake field.
- Whether transcript text is retained after review and for how long.
- Whether raw audio is retained, where it is encrypted, and how consent is recorded.
- Which ASR/extraction models are approved for each data class and hospital environment.
- Which review events must be written to the immutable audit trail.
- Which specialty form is the first supported CarePulse intake form.
- What safety review result is required before a proposed artifact enters a signature gate.

Until an owner approves these decisions, use synthetic data and local processing defaults. Keep code fail-closed at the boundary where approval is required.
