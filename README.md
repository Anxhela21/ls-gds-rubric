# Golden Dataset Rubric & Scoring Tools

This repository contains the Golden Dataset Rubric and automated scoring tools for evaluating dataset quality against standardized criteria.

## Contents

- **`golden-dataset-rubric.md`** - The complete rubric specification with scoring criteria
- **`generic_dataset_scorer.py`** - Generic scorer that automatically adapts to any YAML dataset format
- **`batch_score_all.py`** - Batch scorer that finds and evaluates all datasets in a directory

## Rubric Overview

The Golden Dataset Rubric evaluates datasets across 7 main categories with a total of 100 points:

| Section | Points | Focus Area |
|---------|--------|------------|
| **Production Fidelity** | 20 | Real-world data representation and traffic profile matching |
| **Scenario Coverage** | 20 | Balanced distribution across happy path, edge cases, negative scenarios |
| **Grounding & Response Quality** | 20 | Expected behavior completeness and source grounding |
| **Human Verification** | 15 | Domain expert validation of samples |
| **Redundancy & Dataset Variety** | 10 | Duplicate detection and complexity coverage |
| **Synthetic Data Controls** | 5 | Limits on synthetic content |
| **Regression Readiness** | 10 | Versioning, setup, and repeatability |

### Grade Assignments

- **Gold (90-100)**: Complete coverage with production fidelity and negative scenarios
- **Silver (75-89)**: Good coverage with edge cases and production fidelity ≥12/20
- **Bronze (60-74)**: Core happy-path coverage with valid expected behavior
- **Needs Remediation (0-59)**: Below minimum regression standard
- **Rejected**: Any hard acceptance gate fails

### Hard Acceptance Gates

Datasets are automatically rejected if they fail any of these gates:
- Privacy (zero unresolved PII findings)
- Schema completeness (100% required fields)
- Expected response presence (100% valid expected behavior)
- Grounding validation (100% of grounded samples have sources)
- Human verification minimum (30% verified)
- Dataset loadability (passes linter and dry run)
- Versioning (stable IDs and version tracking)
- Environment readiness (documented setup/cleanup)

## Usage

### Dataset Scorer

The scorer automatically finds evaluation data in any YAML structure and scores it:

```bash
python dataset_scorer.py path/to/dataset.yaml
```

**Example Output:**
```
Dataset: eval_data.yaml
Samples found: 126

Field Completeness:
  Sample ID           : 126/126 (100.0%)
  Input/Query         : 126/126 (100.0%)
  Expected Response   :  22/126 ( 17.5%)
  Expected Intent     : 104/126 ( 82.5%)
  ...

==================================================
GOLDEN DATASET RUBRIC SCORE
==================================================
Production Fidelity           :  5/20
Scenario Coverage             : 16/20
Grounding & Response Quality  : 14/20
Human Verification            : 15/15
Redundancy & Variety          :  6/10
Synthetic Data Controls       :  5/ 5
Regression Readiness          :  7/10
--------------------------------------------------
TOTAL SCORE                   : 68/100 ( 68.0%)
GRADE                         : Bronze

Key Issues to Address:
  1. No production-anchored samples detected
  2. Missing source grounding for retrieval scenarios
  3. 63 duplicate inputs detected

📄 Detailed results saved to: eval_data_rubric_score.json
```

## Supported Dataset Formats

The scorer automatically detects and handles multiple formats:

### 1. Conversation Groups Format
```yaml
- conversation_group: example_conv
  tags: [smoke, troubleshooting]
  conversation:
    - eval_id: sample_1
      eval_query: "User input query"
      eval_types: [response_eval:intent]
      expected_intent: "Expected response"
```

### 2. Turn-based Conversations Format
```yaml
- conversation_group_id: sc_1
  turns:
    - turn_id: turn1
      query: "User question"
      expected_response: "Expected answer"
```

### 3. Structured Evaluation Sets Format
```yaml
meta:
  category: jailbreak
evals:
- question: "User question"
  expected_answer: "Expected response"
  tier: 1
```

### 4. Simple Questions Format
```yaml
- query: "User question"  
  expected_response: "Expected answer"
  tags: [safety]
```

### Required Fields

The rubric expects these minimum fields per sample:
- `sample_id` - Unique identifier
- `input` - User query or conversation input
- Expected behavior (at least one of):
  - `expected_intent`
  - `expected_response` 
  - `expected_keywords`
  - `expected_tool_calls`

### Optional Enhancement Fields

For higher scores, include:
- `use_case` - rag, response_quality, multi_turn, agent_response
- `scenario_type` - happy_path, edge_case, negative, multi_turn
- `complexity_level` - basic, moderate, complex
- `source_type` - production_replay, production_derived, human_authored, synthetic
- `human_verified` - Boolean verification status
- `verifier_id` - Domain expert identifier

## Field Mapping Guide

| Rubric Field | YAML Field | Notes |
|--------------|------------|-------|
| sample_id | eval_id | Must be unique and stable |
| input | eval_query | User query or conversation input |
| expected_behavior | expected_intent/response/keywords/tool_calls | At least one required |
| scenario_type | Inferred from tags and content | auto-classified |
| source_type | Inferred from README or metadata | defaults to human_authored |
| human_verified | Inferred from documentation | defaults based on source |

## Scoring Logic

### Production Fidelity (20 pts)
- **Production-Anchor Rate** (10 pts): % samples from production/replay data
- **Traffic Profile Fit** (10 pts): Total variation distance from target distribution

### Scenario Coverage (20 pts)
- **Scenario Mix Fit** (14 pts): Distance from target scenario distribution (50% happy path, 15% edge, 20% negative, 15% multi-turn)
- **Failure Mode Coverage** (6 pts): Coverage of required failure modes from catalog

### Grounding & Expected Response Quality (20 pts)
- **Expected Behavior Completeness** (8 pts): % of required behavior fields populated
- **Grounded Completeness** (6 pts): % grounded samples with valid sources
- **Executable Evaluation Coverage** (6 pts): % samples with evaluation methods

## Example: Golden Dataset Analysis

```bash
$ python analyze_dataset.py golden_dataset/eval_data.yaml

Total Score: 57/100 (57.0%)
Grade: Needs Remediation

Key Issues:
- No production-anchored data (all human-authored)
- Missing source grounding for retrieval scenarios  
- Scenario distribution: 49% multi-turn vs 15% target
- No defined traffic profile for accurate scoring

Strengths:
- 100% human verification
- 96.9% expected behavior completeness
- Strong evaluation framework
- No duplicate content
```