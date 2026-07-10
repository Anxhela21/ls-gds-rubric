# Golden Dataset Rubric & Scoring Tools

This repository contains the Golden Dataset Rubric and automated scoring tools for evaluating dataset quality against standardized criteria.

## Contents

- **`golden-dataset-rubric.md`** - The complete rubric specification with scoring criteria
- **`dataset_scorer.py`** - Comprehensive Python scorer with detailed analysis
- **`analyze_dataset.py`** - Simplified analysis tool with human-readable output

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

### Quick Analysis

For a human-readable analysis with recommendations:

```bash
python analyze_dataset.py path/to/dataset.yaml
```

**Example Output:**
```
=== FINAL SCORE ===
Total Score: 57/100 (57.0%)
Grade: Needs Remediation

=== RECOMMENDATIONS ===
1. Increase production-anchored samples
2. Add source grounding/retrieval instructions
3. Define target traffic distribution
```

### Detailed Scoring

For comprehensive JSON output with all scoring details:

```bash
python dataset_scorer.py path/to/dataset.yaml
```

**Example Output:**
```json
{
  "status": "SCORED",
  "total_score": 57,
  "max_score": 100,
  "grade": "Needs Remediation",
  "section_scores": {
    "Production Fidelity": {
      "score": 7,
      "max_score": 20,
      "details": "Production rate: 0.0%"
    }
  }
}
```

## Supported Dataset Formats

### YAML Conversation Format

The tools currently support YAML datasets with conversation group structure:

```yaml
- conversation_group: example_conv
  tags: [smoke, troubleshooting]
  description: "Test description"
  setup_script: "optional setup"
  cleanup_script: "optional cleanup"
  conversation:
    - eval_id: sample_1
      eval_query: "User input query"
      eval_types: [response_eval:intent, tool_eval]
      expected_intent: "Expected response intent"
      expected_keywords: ["key", "words"]
      expected_tool_calls:
        - tool_name: api_call
          arguments: {param: value}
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

## Customization

### Extending for New Dataset Formats

1. Add format detection in `_load_dataset()`
2. Implement field extraction in `_extract_samples()`
3. Update field mapping logic

### Modifying Scoring Criteria

1. Update target distributions in scoring methods
2. Adjust point allocations in section scorers
3. Modify grade thresholds in `generate_full_report()`

### Adding New Checks

1. Implement new scoring method following pattern:
   ```python
   def score_new_section(self) -> List[ScoringResult]:
       # Scoring logic here
       return [ScoringResult(...)]
   ```
2. Add to `generate_full_report()` method
3. Update total point calculations

## Dependencies

```bash
# Required
pip install pyyaml

# Optional for enhanced duplicate detection
pip install sentence-transformers
pip install scikit-learn
```

## Contributing

1. Follow the rubric specification in `golden-dataset-rubric.md`
2. Add test cases for new dataset formats
3. Update documentation when adding features
4. Ensure scoring logic matches rubric calculations

## Contact

For questions about the rubric or scoring tools:
- Review the detailed rubric: `golden-dataset-rubric.md`
- Check example analysis: `analyze_dataset.py` output
- Submit issues for bugs or enhancement requests