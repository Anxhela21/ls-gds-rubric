# Golden Dataset Rubric & Scorecard

## Hard Acceptance Gates

A dataset is **rejected** if any required gate fails.

| Gate | Deterministic check | Pass condition |
|------|-------------------|----------------|
| **Privacy** | PII scan and review | Zero unresolved PII findings |
| **Schema completeness** | Required-field validation | 100% of samples contain required fields |
| **Expected response presence** | Expected response or behavior object exists | 100% of samples contain valid expected behavior |
| **Grounding** | Source reference validation | 100% of grounded samples include valid source references or source retrieval instructions |
| **Human verification** | Verified sample count | At least 30% of total samples are human verified |
| **Verification distribution** | Category-level verification | At least 30% of samples in each populated category are human verified |
| **Dataset loadability** | Linter and dry run | Dataset loads and executes without validation failures |
| **Versioning** | Manifest validation | Dataset version, content hash, and stable sample IDs are present |
| **Environment readiness** | Setup validation | Preconditions, setup, cleanup, and execution instructions are documented |

## Required Sample Fields

### Base Fields (All Samples)

| Field | Requirement |
|-------|-------------|
| `sample_id` | Unique and stable identifier |
| `use_case` | rag, response_quality, multi_turn, or agent_response |
| `scenario_type` | happy_path, edge_case, negative, or multi_turn |
| `complexity_level` | basic, moderate, or complex |
| `input` | User query or conversation turns |
| `expected_behavior` | Structured expected output, response criteria, or abstention behavior |
| `source_type` | production_replay, production_derived, human_authored, or synthetic |
| `source_evidence_id` | Source document, production trace, support issue, workflow, or reference ID |
| `human_verified` | Boolean |
| `verifier_id` | Identifier for domain expert or QE verifier |
| `verification_date` | Verification date |
| `dataset_version` | Version in which the sample was created or modified |

### Additional Fields for RAG Samples

| Field | Requirement |
|-------|-------------|
| `expected_source_ids` | Source documents, chunks, or retrieval criteria |
| `answer_criteria` | Required facts, constraints, or acceptable answer conditions |
| `abstain_criteria` | Required behavior when sufficient context is unavailable |

### Additional Fields for Multi-turn Samples

| Field | Requirement |
|-------|-------------|
| `turn_id` | Stable turn identifier |
| `expected_behavior_per_turn` | Expected behavior for every user turn |
| `context_dependencies` | Prior turns or information required to answer correctly |

## Core Dataset Score: 100 Points

### A. Production Fidelity - 20 Points

#### A1. Production-Anchor Rate - 10 Points

A sample is production anchored when it comes from production/transcripts conversations, support case tickets, etc.

**Formula:**
```
Production anchor rate = Production-anchored samples / total samples
```

| Production-anchor rate | Points |
|----------------------|---------|
| >70% | 10 |
| 50-69% | 7 |
| 30-49% | 4 |
| <30% | 0 |

#### A2. Declared Traffic Profile Fit - 10 Points

Teams must define a target distribution across applicable dimensions:
- topic or feature area
- user persona
- complexity level
- scenario type

**Formula:**
```
TVD = 0.5 × ∑ |actual % of samples - target % of samples|
```

| Total variation distance | Points |
|-------------------------|---------|
| < 0.10 | 10 |
| > 0.10 and < 0.20 | 7 |
| > 0.20 and < 0.30 | 4 |
| > 0.30 | 0 |

### B. Scenario Coverage - 20 Points

#### Target Distribution

| Category | Target |
|----------|---------|
| Core / Happy Path | 50% |
| Edge Cases / Domain Boundaries | 15% |
| Negative Scenarios | 20% |
| Multi-turn, when applicable | 15% |

> **Note:** If no multi-turn exists, redistribute the 15% across other scenarios

#### B1. Scenario Mix Fit - 14 Points

**Formula:**
```
Scenario Mix Distance = 0.5 × ∑ |actual scenario % of samples - target scenario % of samples|
```

| Scenario mix distance | Points |
|----------------------|---------|
| ≤ 0.05 | 14 |
| > 0.05 and ≤ 0.10 | 10 |
| > 0.10 and ≤ 0.20 | 5 |
| > 0.20 | 0 |

#### B2. Failure Mode Coverage - 6 Points

The team needs to maintain a failure mode catalog for its domain.

**Formula:**
```
Failure-Mode Coverage = covered required failure modes / total required failure modes
```

| Coverage | Points |
|----------|---------|
| 100% | 6 |
| 80–99% | 4 |
| 60–79% | 2 |
| < 60% | 0 |

### C. Grounding and Expected Response Quality - 20 Points

#### C1. Expected Behavior Completeness - 8 Points

**Formula:**
```
Expected behavior completeness = Populated required behavior fields / total required behavior fields
Points = 8 × expected behavior completeness
```

#### C2. Grounded Completeness - 6 Points

**Formula:**
```
Grounded Completeness = Samples with valid source context or source retrieval instructions / grounded samples
```

| Grounding completeness | Points |
|-----------------------|---------|
| 100% | 6 |
| 95–99% | 4 |
| 90–94% | 2 |
| < 90% | 0 |

#### C3. Executable Evaluation Coverage - 6 Points

**Formula:**
```
Executable Coverage = samples successfully evaluated in dry-run / total samples
```

| Executable coverage | Points |
|--------------------|---------|
| 100% | 6 |
| 95–99% | 4 |
| 90–94% | 2 |
| < 90% | 0 |

### D. Human Verification - 15 Points

A sample counts as fully verified only if domain expert or QE has verified:
- The query or user input
- The scenario label
- The expected response or expected behavior

**Formula:**
```
Verification rate = Fully verified samples / total samples
```

| Verification rate | Points |
|------------------|---------|
| ≥ 80% | 15 |
| 60–79% | 12 |
| 50–59% | 9 |
| 30–49% | 5 |
| < 30% | 0 |

### E. Redundancy and Dataset Variety - 10 Points

This section checks whether the dataset contains repeated samples or too little variation.

#### E1. Exact Duplicate Check - 4 Points

Normalize each input by lowercasing text, removing extra whitespace, and removing punctuation. Then check whether any two samples have the same normalized input.

| Result | Points |
|--------|---------|
| No exact duplicates | 4 |
| Exact duplicates exist, but all are intentionally documented | 2 |
| Undocumented exact duplicates exist | 0 |

#### E2. Near-Duplicate Check - 3 Points

Near duplicates are samples that are not exactly the same but test almost the same thing.

**Example:**
- How do I reset my password?
- How can I reset my password?
- What steps do I follow to reset my password?

These may be valid, but too many of them can make the dataset look larger than it really is.

Use a fixed duplicate-detection method selected by the evaluation team.

**Formula:**
```
Near-duplicate percentage = near-duplicate samples / total samples
```

| Near-duplicate percentage | Points |
|--------------------------|---------|
| 0–5% | 3 |
| >5% and ≤10% | 2 |
| >10% and ≤15% | 1 |
| >15% | 0 |

> **Note:** If the team does not yet have a deterministic near-duplicate detector, this check should be omitted from scoring and replaced with exact duplicate detection only.

#### E3. Complexity Coverage - 3 Points

The dataset should include more than one complexity level when the product supports more than one complexity level.

| Result | Points |
|--------|---------|
| Basic, moderate, and complex samples are represented | 3 |
| Two complexity levels are represented | 2 |
| Only one complexity level is represented | 0 |

> **Note:** This check is not required for datasets where the feature only supports one narrow task type.

### F. Synthetic Data Controls - 5 Points

Award all 5 points when either:
- The dataset contains no synthetic samples

Otherwise, award 0 points.

### G. Regression Readiness - 10 Points

| Requirement | Points |
|-------------|---------|
| Stable sample IDs, dataset version, and content hash | 3 |
| Additions, removals, and label changes recorded in changelog | 2 |
| Setup, execution, and cleanup validated in dry run | 3 |
| Two identical runs generate comparable valid outputs | 2 |

## Core Dataset Grade Assignment

| Grade | Score | Additional requirements |
|-------|-------|------------------------|
| **Rejected** | Any hard gate fails | Cannot be used for regression evaluation |
| **Needs remediation** | 0–59 | Gates pass, but quality is below minimum regression standard |
| **Bronze** | 60–74 | Core happy-path coverage and valid expected behavior for all samples |
| **Silver** | 75–89 | Bronze plus edge-case coverage and Production Fidelity score of at least 12/20 |
| **Gold** | 90–100 | Silver plus negative-scenario coverage, complete required failure-mode coverage, and multi-turn coverage when applicable |