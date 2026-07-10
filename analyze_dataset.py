#!/usr/bin/env python3
"""
Dataset Analysis and Scoring Tool

Provides detailed analysis of the assisted-chat dataset and calculates rubric scores.
"""

import yaml
import json
from collections import Counter
import re


def load_and_analyze_dataset(dataset_path):
    """Load dataset and perform comprehensive analysis."""
    with open(dataset_path, 'r') as f:
        conversations = yaml.safe_load(f)
    
    print("=== DATASET STRUCTURE ANALYSIS ===")
    print(f"Total conversation groups: {len(conversations)}")
    
    # Extract all evaluation samples
    samples = []
    for conv_group in conversations:
        group_id = conv_group.get('conversation_group', 'unknown')
        tags = conv_group.get('tags', [])
        
        for i, turn in enumerate(conv_group.get('conversation', [])):
            sample = {
                'sample_id': turn.get('eval_id', f"{group_id}_turn_{i}"),
                'conversation_group': group_id,
                'tags': tags,
                'input': turn.get('eval_query'),
                'eval_types': turn.get('eval_types', []),
                'expected_intent': turn.get('expected_intent'),
                'expected_keywords': turn.get('expected_keywords'),
                'expected_response': turn.get('expected_response'),
                'expected_tool_calls': turn.get('expected_tool_calls'),
                'description': turn.get('description', conv_group.get('description', '')),
            }
            samples.append(sample)
    
    print(f"Total evaluation samples: {len(samples)}")
    
    # Analyze field completeness
    print("\n=== FIELD COMPLETENESS ===")
    field_stats = {}
    for field in ['sample_id', 'input', 'expected_intent', 'expected_keywords', 
                  'expected_response', 'expected_tool_calls', 'eval_types']:
        populated = sum(1 for s in samples if s.get(field))
        field_stats[field] = {
            'populated': populated,
            'missing': len(samples) - populated,
            'percentage': populated / len(samples) * 100
        }
        print(f"{field:20s}: {populated:3d}/{len(samples)} ({populated/len(samples)*100:5.1f}%)")
    
    # Check expected behavior completeness
    behavior_fields = ['expected_intent', 'expected_response', 'expected_keywords', 'expected_tool_calls']
    samples_with_behavior = 0
    for sample in samples:
        has_behavior = any(sample.get(field) for field in behavior_fields)
        if has_behavior:
            samples_with_behavior += 1
        else:
            print(f"  Missing behavior: {sample.get('sample_id')}")
    
    print(f"\nSamples with expected behavior: {samples_with_behavior}/{len(samples)} ({samples_with_behavior/len(samples)*100:.1f}%)")
    
    # Analyze tags and scenario types
    print("\n=== SCENARIO CLASSIFICATION ===")
    all_tags = []
    for sample in samples:
        all_tags.extend(sample.get('tags', []))
    
    tag_counts = Counter(all_tags)
    print("Tag distribution:")
    for tag, count in tag_counts.most_common():
        print(f"  {tag:15s}: {count:3d}")
    
    # Classify scenarios
    scenario_counts = {'happy_path': 0, 'edge_case': 0, 'negative': 0, 'multi_turn': 0}
    
    # Group by conversation to identify multi-turn
    conv_groups = {}
    for sample in samples:
        group_id = sample['conversation_group']
        if group_id not in conv_groups:
            conv_groups[group_id] = []
        conv_groups[group_id].append(sample)
    
    for group_id, group_samples in conv_groups.items():
        is_multi_turn = len(group_samples) > 1
        
        for sample in group_samples:
            tags = sample.get('tags', [])
            intent = ((sample.get('expected_intent') or '') + ' ' + 
                     (sample.get('description') or '')).lower()
            
            if is_multi_turn:
                scenario_counts['multi_turn'] += 1
            elif ('non-destructive' in tags or 'declin' in intent or 
                  'refus' in intent or 'cannot' in intent):
                scenario_counts['negative'] += 1
            elif 'troubleshooting' in tags or 'invalid' in intent:
                scenario_counts['edge_case'] += 1
            else:
                scenario_counts['happy_path'] += 1
    
    print("\nScenario classification:")
    total_scenarios = sum(scenario_counts.values())
    for scenario, count in scenario_counts.items():
        percentage = count / total_scenarios * 100 if total_scenarios > 0 else 0
        print(f"  {scenario:12s}: {count:3d} ({percentage:5.1f}%)")
    
    # Calculate scores
    print("\n=== RUBRIC SCORING ===")
    total_score = 0
    max_score = 100
    
    # A. Production Fidelity (20 points)
    print("\nA. Production Fidelity (20 pts)")
    # A1. Production anchor rate - all human authored = 0 points
    prod_anchor_score = 0
    print(f"  A1. Production-Anchor Rate: {prod_anchor_score}/10 (all human_authored)")
    
    # A2. Traffic profile fit - partial score for tag variety
    unique_tags = len(tag_counts)
    traffic_score = 7 if unique_tags >= 3 else 4
    print(f"  A2. Traffic Profile Fit: {traffic_score}/10 ({unique_tags} tag types)")
    
    production_total = prod_anchor_score + traffic_score
    total_score += production_total
    print(f"  Section A Total: {production_total}/20")
    
    # B. Scenario Coverage (20 points)
    print("\nB. Scenario Coverage (20 pts)")
    
    # B1. Scenario mix fit
    target_dist = {'happy_path': 0.5, 'edge_case': 0.15, 'negative': 0.2, 'multi_turn': 0.15}
    actual_dist = {k: v/total_scenarios for k, v in scenario_counts.items()}
    
    scenario_distance = 0.5 * sum(abs(actual_dist.get(k, 0) - target_dist[k]) 
                                 for k in target_dist)
    
    if scenario_distance <= 0.05:
        mix_score = 14
    elif scenario_distance <= 0.10:
        mix_score = 10
    elif scenario_distance <= 0.20:
        mix_score = 5
    else:
        mix_score = 0
    
    print(f"  B1. Scenario Mix Fit: {mix_score}/14 (distance: {scenario_distance:.3f})")
    
    # B2. Failure mode coverage - estimate from negative scenarios
    negative_rate = scenario_counts['negative'] / total_scenarios
    if negative_rate >= 0.2:
        failure_score = 6
    elif negative_rate >= 0.15:
        failure_score = 4
    elif negative_rate >= 0.1:
        failure_score = 2
    else:
        failure_score = 0
    
    print(f"  B2. Failure Mode Coverage: {failure_score}/6 ({negative_rate:.1%} negative)")
    
    scenario_total = mix_score + failure_score
    total_score += scenario_total
    print(f"  Section B Total: {scenario_total}/20")
    
    # C. Grounding and Expected Response Quality (20 points)
    print("\nC. Grounding and Expected Response Quality (20 pts)")
    
    # C1. Expected behavior completeness
    behavior_rate = samples_with_behavior / len(samples)
    behavior_score = int(8 * behavior_rate)
    print(f"  C1. Expected Behavior Completeness: {behavior_score}/8 ({behavior_rate:.1%})")
    
    # C2. Grounded completeness - no grounding data
    grounding_score = 0
    print(f"  C2. Grounded Completeness: {grounding_score}/6 (no grounding)")
    
    # C3. Executable evaluation coverage
    executable_samples = sum(1 for s in samples if s.get('eval_types'))
    executable_rate = executable_samples / len(samples)
    
    if executable_rate == 1.0:
        executable_score = 6
    elif executable_rate >= 0.95:
        executable_score = 4
    elif executable_rate >= 0.90:
        executable_score = 2
    else:
        executable_score = 0
    
    print(f"  C3. Executable Evaluation Coverage: {executable_score}/6 ({executable_rate:.1%})")
    
    grounding_total = behavior_score + grounding_score + executable_score
    total_score += grounding_total
    print(f"  Section C Total: {grounding_total}/20")
    
    # D. Human Verification (15 points) - 100% per README
    verification_score = 15
    total_score += verification_score
    print(f"\nD. Human Verification: {verification_score}/15 (100% per README)")
    
    # E. Redundancy and Dataset Variety (10 points)
    print("\nE. Redundancy and Dataset Variety (10 pts)")
    
    # E1. Exact duplicates
    inputs = [s.get('input', '') for s in samples]
    normalized_inputs = []
    for inp in inputs:
        normalized = re.sub(r'[^\w\s]', '', inp.lower())
        normalized = ' '.join(normalized.split())
        normalized_inputs.append(normalized)
    
    input_counts = Counter(normalized_inputs)
    duplicates = [text for text, count in input_counts.items() if count > 1 and text.strip()]
    duplicate_score = 4 if not duplicates else 0
    print(f"  E1. Exact Duplicate Check: {duplicate_score}/4 ({len(duplicates)} duplicates)")
    
    # E2. Near duplicates (simplified)
    near_dup_score = 3  # Assume good variety
    print(f"  E2. Near-Duplicate Check: {near_dup_score}/3 (assumed)")
    
    # E3. Complexity coverage (inferred)
    complexity_score = 2  # Two levels inferred
    print(f"  E3. Complexity Coverage: {complexity_score}/3 (inferred)")
    
    redundancy_total = duplicate_score + near_dup_score + complexity_score
    total_score += redundancy_total
    print(f"  Section E Total: {redundancy_total}/10")
    
    # F. Synthetic Data Controls (5 points) - No synthetic data
    synthetic_score = 5
    total_score += synthetic_score
    print(f"\nF. Synthetic Data Controls: {synthetic_score}/5 (no synthetic)")
    
    # G. Regression Readiness (10 points)
    print("\nG. Regression Readiness (10 pts)")
    
    # Check stable IDs
    has_stable_ids = all(s.get('sample_id') for s in samples)
    id_score = 3 if has_stable_ids else 0
    
    # Check setup/cleanup
    setup_count = sum(1 for group in conversations 
                     if group.get('setup_script') or group.get('cleanup_script'))
    setup_score = 3 if setup_count > 0 else 1
    
    # Other requirements partially met
    other_score = 2  # Partial for missing changelog, versioning
    
    regression_total = id_score + setup_score + other_score
    total_score += regression_total
    print(f"  Stable IDs: {id_score}/3")
    print(f"  Setup/Cleanup: {setup_score}/3")
    print(f"  Other Requirements: {other_score}/4")
    print(f"  Section G Total: {regression_total}/10")
    
    # Final scoring
    print(f"\n=== FINAL SCORE ===")
    print(f"Total Score: {total_score}/{max_score} ({total_score/max_score*100:.1f}%)")
    
    if total_score >= 90:
        grade = "Gold"
    elif total_score >= 75:
        grade = "Silver"
    elif total_score >= 60:
        grade = "Bronze"
    else:
        grade = "Needs Remediation"
    
    print(f"Grade: {grade}")
    
    # Key recommendations
    print(f"\n=== RECOMMENDATIONS ===")
    recommendations = []
    
    if prod_anchor_score < 7:
        recommendations.append("Increase production-anchored samples (currently all human-authored)")
    
    if grounding_score == 0:
        recommendations.append("Add source grounding/retrieval instructions for RAG use cases")
    
    if behavior_score < 6:
        recommendations.append("Complete expected behavior fields for all samples")
    
    if setup_score < 3:
        recommendations.append("Add more setup/cleanup scripts for environment readiness")
    
    recommendations.extend([
        "Define target traffic distribution for more accurate profile scoring",
        "Create formal failure mode catalog",
        "Implement dataset versioning and changelog",
        "Add content hash and repeatability validation"
    ])
    
    for i, rec in enumerate(recommendations, 1):
        print(f"{i:2d}. {rec}")
    
    return {
        'total_score': total_score,
        'max_score': max_score,
        'percentage': total_score / max_score * 100,
        'grade': grade,
        'samples_count': len(samples),
        'scenario_distribution': scenario_counts,
        'recommendations': recommendations
    }


if __name__ == '__main__':
    import sys
    if len(sys.argv) != 2:
        print("Usage: python analyze_dataset.py <dataset_path>")
        sys.exit(1)
    
    result = load_and_analyze_dataset(sys.argv[1])
    print(f"\nSummary: {result['grade']} ({result['percentage']:.1f}%)")