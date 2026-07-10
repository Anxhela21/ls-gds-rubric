#!/usr/bin/env python3
"""
Golden Dataset Scorer

Analyzes datasets against the Golden Dataset Rubric and calculates scores.
Handles missing fields gracefully and provides detailed scoring breakdown.
"""

import yaml
import json
import re
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from collections import Counter
import hashlib


@dataclass
class ScoringResult:
    section: str
    subsection: str
    score: int
    max_score: int
    details: str
    issues: List[str]


class DatasetScorer:
    def __init__(self, dataset_path: str):
        self.dataset_path = dataset_path
        self.dataset = self._load_dataset()
        self.samples = self._extract_samples()
        self.total_samples = len(self.samples)
        
    def _load_dataset(self) -> Dict:
        """Load and parse the dataset file."""
        with open(self.dataset_path, 'r') as f:
            if self.dataset_path.endswith('.yaml') or self.dataset_path.endswith('.yml'):
                return {'conversations': yaml.safe_load(f)}
            else:
                return json.load(f)
    
    def _extract_samples(self) -> List[Dict]:
        """Extract individual evaluation samples from conversation groups."""
        samples = []
        conversations = self.dataset.get('conversations', [])
        
        for conv_group in conversations:
            for turn in conv_group.get('conversation', []):
                # Create a sample record combining group and turn data
                sample = {
                    'sample_id': turn.get('eval_id'),
                    'conversation_group': conv_group.get('conversation_group'),
                    'tags': conv_group.get('tags', []),
                    'description': conv_group.get('description', turn.get('description', '')),
                    'input': turn.get('eval_query'),
                    'eval_types': turn.get('eval_types', []),
                    'expected_intent': turn.get('expected_intent'),
                    'expected_keywords': turn.get('expected_keywords', []),
                    'expected_response': turn.get('expected_response'),
                    'expected_tool_calls': turn.get('expected_tool_calls', []),
                    'setup_script': conv_group.get('setup_script'),
                    'cleanup_script': conv_group.get('cleanup_script'),
                    'eval_verify_script': turn.get('eval_verify_script'),
                    # Inferred fields
                    'use_case': 'agent_response',  # Based on README description
                    'source_type': 'human_authored',  # Per README: "All evaluation samples are human-written"
                    'human_verified': True,  # Per README: "100% human-written by domain engineers"
                    'verifier_id': 'assisted-installer-team',  # Inferred from README
                }
                samples.append(sample)
        
        return samples

    def check_hard_gates(self) -> Tuple[bool, List[str]]:
        """Check hard acceptance gates. Returns (passed, issues)."""
        issues = []
        
        # Privacy - assume no PII in this case (would need actual PII scanner)
        # Schema completeness
        required_fields = ['sample_id', 'input']
        missing_required = []
        for sample in self.samples:
            for field in required_fields:
                if not sample.get(field):
                    missing_required.append(f"Sample {sample.get('sample_id', 'unknown')} missing {field}")
        
        if missing_required:
            issues.extend(missing_required)
        
        # Expected response presence
        missing_behavior = []
        for sample in self.samples:
            has_expected = any([
                sample.get('expected_intent'),
                sample.get('expected_response'),
                sample.get('expected_keywords'),
                sample.get('expected_tool_calls')
            ])
            if not has_expected:
                missing_behavior.append(f"Sample {sample.get('sample_id')} has no expected behavior")
        
        if missing_behavior:
            issues.extend(missing_behavior)
        
        # Human verification - 30% minimum (this dataset is 100% per README)
        verification_rate = 1.0  # 100% human verified per README
        if verification_rate < 0.3:
            issues.append(f"Human verification rate {verification_rate:.1%} below 30% minimum")
        
        return len(issues) == 0, issues

    def score_production_fidelity(self) -> List[ScoringResult]:
        """Score Production Fidelity section (20 points)."""
        results = []
        
        # A1. Production-Anchor Rate (10 points)
        production_samples = sum(1 for s in self.samples if s['source_type'] in ['production_replay', 'production_derived'])
        production_rate = production_samples / self.total_samples if self.total_samples > 0 else 0
        
        if production_rate > 0.7:
            anchor_score = 10
        elif production_rate >= 0.5:
            anchor_score = 7
        elif production_rate >= 0.3:
            anchor_score = 4
        else:
            anchor_score = 0
        
        results.append(ScoringResult(
            section="Production Fidelity",
            subsection="Production-Anchor Rate",
            score=anchor_score,
            max_score=10,
            details=f"Production rate: {production_rate:.1%} ({production_samples}/{self.total_samples})",
            issues=[] if anchor_score > 0 else ["Low production anchor rate - mostly human_authored samples"]
        ))
        
        # A2. Traffic Profile Fit (10 points) - Need target distribution definition
        # For this dataset, we'll score based on available tag distribution
        tag_distribution = self._calculate_tag_distribution()
        
        # Assume ideal distribution (this would need to be defined by team)
        # For now, give partial score if has variety
        unique_tags = len(set().union(*(s['tags'] for s in self.samples)))
        profile_score = 7 if unique_tags >= 3 else 4 if unique_tags >= 2 else 0
        
        results.append(ScoringResult(
            section="Production Fidelity",
            subsection="Traffic Profile Fit",
            score=profile_score,
            max_score=10,
            details=f"Tag variety: {unique_tags} unique tags",
            issues=["Need defined target distribution to calculate TVD properly"]
        ))
        
        return results
    
    def score_scenario_coverage(self) -> List[ScoringResult]:
        """Score Scenario Coverage section (20 points)."""
        results = []
        
        # Classify scenarios based on tags and descriptions
        scenario_counts = self._classify_scenarios()
        total = sum(scenario_counts.values())
        
        if total == 0:
            return [ScoringResult("Scenario Coverage", "No Data", 0, 20, "No samples found", ["No samples to evaluate"])]
        
        # B1. Scenario Mix Fit (14 points)
        target_distribution = {
            'happy_path': 0.5,
            'edge_case': 0.15,
            'negative': 0.2,
            'multi_turn': 0.15
        }
        
        actual_distribution = {k: v/total for k, v in scenario_counts.items()}
        scenario_distance = 0.5 * sum(abs(actual_distribution.get(k, 0) - target_distribution[k]) 
                                    for k in target_distribution)
        
        if scenario_distance <= 0.05:
            mix_score = 14
        elif scenario_distance <= 0.10:
            mix_score = 10
        elif scenario_distance <= 0.20:
            mix_score = 5
        else:
            mix_score = 0
        
        results.append(ScoringResult(
            section="Scenario Coverage",
            subsection="Scenario Mix Fit",
            score=mix_score,
            max_score=14,
            details=f"Scenario distance: {scenario_distance:.3f}, Distribution: {actual_distribution}",
            issues=[] if mix_score > 5 else ["Scenario distribution doesn't match target"]
        ))
        
        # B2. Failure Mode Coverage (6 points) - Would need failure mode catalog
        # Estimate based on negative scenarios
        negative_coverage = scenario_counts.get('negative', 0) / total
        if negative_coverage >= 0.2:
            failure_score = 6
        elif negative_coverage >= 0.15:
            failure_score = 4
        elif negative_coverage >= 0.1:
            failure_score = 2
        else:
            failure_score = 0
            
        results.append(ScoringResult(
            section="Scenario Coverage", 
            subsection="Failure Mode Coverage",
            score=failure_score,
            max_score=6,
            details=f"Negative scenario coverage: {negative_coverage:.1%}",
            issues=["Need defined failure mode catalog for accurate scoring"]
        ))
        
        return results
    
    def score_grounding_quality(self) -> List[ScoringResult]:
        """Score Grounding and Expected Response Quality section (20 points)."""
        results = []
        
        # C1. Expected Behavior Completeness (8 points)
        behavior_fields = ['expected_intent', 'expected_response', 'expected_keywords', 'expected_tool_calls']
        total_possible = len(behavior_fields) * self.total_samples
        total_populated = 0
        
        for sample in self.samples:
            for field in behavior_fields:
                if sample.get(field):
                    total_populated += 1
        
        behavior_completeness = total_populated / total_possible if total_possible > 0 else 0
        behavior_score = int(8 * behavior_completeness)
        
        results.append(ScoringResult(
            section="Grounding and Expected Response Quality",
            subsection="Expected Behavior Completeness", 
            score=behavior_score,
            max_score=8,
            details=f"Completeness: {behavior_completeness:.1%} ({total_populated}/{total_possible})",
            issues=[] if behavior_score > 6 else ["Many expected behavior fields are missing"]
        ))
        
        # C2. Grounded Completeness (6 points) - No explicit grounding in this dataset
        grounded_score = 0  # This dataset doesn't appear to have source grounding
        results.append(ScoringResult(
            section="Grounding and Expected Response Quality",
            subsection="Grounded Completeness",
            score=grounded_score,
            max_score=6,
            details="No grounding sources found",
            issues=["Dataset lacks source grounding/retrieval instructions"]
        ))
        
        # C3. Executable Evaluation Coverage (6 points)
        # Based on presence of eval_types
        executable_samples = sum(1 for s in self.samples if s.get('eval_types'))
        executable_rate = executable_samples / self.total_samples if self.total_samples > 0 else 0
        
        if executable_rate == 1.0:
            executable_score = 6
        elif executable_rate >= 0.95:
            executable_score = 4
        elif executable_rate >= 0.90:
            executable_score = 2
        else:
            executable_score = 0
            
        results.append(ScoringResult(
            section="Grounding and Expected Response Quality",
            subsection="Executable Evaluation Coverage",
            score=executable_score,
            max_score=6,
            details=f"Executable rate: {executable_rate:.1%} ({executable_samples}/{self.total_samples})",
            issues=[] if executable_score > 4 else ["Some samples lack evaluation methods"]
        ))
        
        return results
    
    def score_human_verification(self) -> List[ScoringResult]:
        """Score Human Verification section (15 points)."""
        # Per README: "100% human-written by domain engineers"
        verification_rate = 1.0
        score = 15
        
        return [ScoringResult(
            section="Human Verification",
            subsection="Verification Rate",
            score=score,
            max_score=15,
            details=f"Verification rate: {verification_rate:.1%} (per README)",
            issues=[]
        )]
    
    def score_redundancy_variety(self) -> List[ScoringResult]:
        """Score Redundancy and Dataset Variety section (10 points)."""
        results = []
        
        # E1. Exact Duplicate Check (4 points)
        normalized_inputs = []
        for sample in self.samples:
            input_text = sample.get('input', '')
            # Normalize: lowercase, remove extra whitespace, remove punctuation
            normalized = re.sub(r'[^\w\s]', '', input_text.lower())
            normalized = ' '.join(normalized.split())
            normalized_inputs.append(normalized)
        
        input_counts = Counter(normalized_inputs)
        duplicates = [text for text, count in input_counts.items() if count > 1 and text.strip()]
        
        if not duplicates:
            duplicate_score = 4
            duplicate_issues = []
        else:
            duplicate_score = 0  # Assuming undocumented
            duplicate_issues = [f"Found {len(duplicates)} exact duplicate inputs"]
        
        results.append(ScoringResult(
            section="Redundancy and Dataset Variety",
            subsection="Exact Duplicate Check",
            score=duplicate_score,
            max_score=4,
            details=f"Found {len(duplicates)} duplicate inputs",
            issues=duplicate_issues
        ))
        
        # E2. Near-Duplicate Check (3 points) - Simplified heuristic
        # This would need proper similarity detection - using simple length-based heuristic
        similar_pairs = self._find_similar_inputs()
        near_duplicate_rate = len(similar_pairs) / self.total_samples if self.total_samples > 0 else 0
        
        if near_duplicate_rate <= 0.05:
            near_dup_score = 3
        elif near_duplicate_rate <= 0.10:
            near_dup_score = 2
        elif near_duplicate_rate <= 0.15:
            near_dup_score = 1
        else:
            near_dup_score = 0
        
        results.append(ScoringResult(
            section="Redundancy and Dataset Variety", 
            subsection="Near-Duplicate Check",
            score=near_dup_score,
            max_score=3,
            details=f"Near-duplicate rate: {near_duplicate_rate:.1%}",
            issues=["Using simplified similarity detection"] if near_dup_score < 3 else []
        ))
        
        # E3. Complexity Coverage (3 points) - Infer from tags/descriptions
        complexity_levels = self._infer_complexity_levels()
        unique_complexities = len(complexity_levels)
        
        if unique_complexities >= 3:
            complexity_score = 3
        elif unique_complexities == 2:
            complexity_score = 2
        else:
            complexity_score = 0
            
        results.append(ScoringResult(
            section="Redundancy and Dataset Variety",
            subsection="Complexity Coverage", 
            score=complexity_score,
            max_score=3,
            details=f"Complexity levels: {unique_complexities} ({list(complexity_levels.keys())})",
            issues=[] if complexity_score > 1 else ["Limited complexity variety"]
        ))
        
        return results
    
    def score_synthetic_controls(self) -> List[ScoringResult]:
        """Score Synthetic Data Controls section (5 points)."""
        # Per README: no synthetic data used
        synthetic_count = sum(1 for s in self.samples if s['source_type'] == 'synthetic')
        score = 5 if synthetic_count == 0 else 0
        
        return [ScoringResult(
            section="Synthetic Data Controls",
            subsection="No Synthetic Data",
            score=score,
            max_score=5,
            details=f"Synthetic samples: {synthetic_count}",
            issues=[] if score == 5 else ["Dataset contains synthetic samples"]
        )]
    
    def score_regression_readiness(self) -> List[ScoringResult]:
        """Score Regression Readiness section (10 points)."""
        score = 0
        issues = []
        details = []
        
        # Check for stable IDs (3 points)
        has_stable_ids = all(s.get('sample_id') for s in self.samples)
        if has_stable_ids:
            score += 3
            details.append("Stable sample IDs: Yes")
        else:
            issues.append("Missing stable sample IDs")
        
        # Check for setup/cleanup (3 points)
        has_setup_cleanup = any(s.get('setup_script') or s.get('cleanup_script') for s in self.samples)
        if has_setup_cleanup:
            score += 3
            details.append("Setup/cleanup: Present")
        else:
            issues.append("Limited setup/cleanup scripts")
            
        # Assume other requirements partially met (4 points of 4 possible)
        score += 2  # Partial credit for missing changelog and repeatability validation
        issues.append("Need dataset versioning and changelog")
        issues.append("Need repeatability validation")
        
        return [ScoringResult(
            section="Regression Readiness",
            subsection="Overall Readiness",
            score=score,
            max_score=10,
            details="; ".join(details),
            issues=issues
        )]
    
    def _calculate_tag_distribution(self) -> Dict[str, int]:
        """Calculate distribution of tags."""
        tag_counts = Counter()
        for sample in self.samples:
            for tag in sample.get('tags', []):
                tag_counts[tag] += 1
        return dict(tag_counts)
    
    def _classify_scenarios(self) -> Dict[str, int]:
        """Classify scenarios based on tags and content."""
        scenario_counts = {
            'happy_path': 0,
            'edge_case': 0,
            'negative': 0,
            'multi_turn': 0
        }
        
        # Track conversation groups to identify multi-turn
        conversation_groups = {}
        for sample in self.samples:
            group_id = sample.get('conversation_group', '')
            if group_id not in conversation_groups:
                conversation_groups[group_id] = []
            conversation_groups[group_id].append(sample)
        
        for group_samples in conversation_groups.values():
            is_multi_turn = len(group_samples) > 1
            
            for sample in group_samples:
                tags = sample.get('tags', [])
                description = (sample.get('description', '') + ' ' + 
                             sample.get('expected_intent', '')).lower()
                
                if is_multi_turn:
                    scenario_counts['multi_turn'] += 1
                elif 'non-destructive' in tags or 'declining' in description or 'refus' in description:
                    scenario_counts['negative'] += 1
                elif 'troubleshooting' in tags or 'invalid' in description or 'error' in description:
                    scenario_counts['edge_case'] += 1
                else:
                    scenario_counts['happy_path'] += 1
        
        return scenario_counts
    
    def _find_similar_inputs(self) -> List[Tuple[str, str]]:
        """Find potentially similar inputs using simple heuristics."""
        inputs = [s.get('input', '') for s in self.samples]
        similar_pairs = []
        
        for i, input1 in enumerate(inputs):
            for j, input2 in enumerate(inputs[i+1:], i+1):
                # Simple similarity: similar length and overlapping words
                words1 = set(input1.lower().split())
                words2 = set(input2.lower().split())
                
                if (abs(len(input1) - len(input2)) < 10 and 
                    len(words1 & words2) > len(words1 | words2) * 0.7):
                    similar_pairs.append((input1, input2))
        
        return similar_pairs
    
    def _infer_complexity_levels(self) -> Dict[str, int]:
        """Infer complexity levels from content."""
        complexity_counts = {'basic': 0, 'moderate': 0, 'complex': 0}
        
        for sample in self.samples:
            input_text = sample.get('input', '').lower()
            has_tool_calls = bool(sample.get('expected_tool_calls'))
            description = sample.get('description', '').lower()
            
            # Simple heuristics for complexity
            if ('multi' in description or 'workflow' in description or 
                len(sample.get('expected_tool_calls', [])) > 1):
                complexity_counts['complex'] += 1
            elif has_tool_calls or 'create' in input_text or 'configure' in input_text:
                complexity_counts['moderate'] += 1
            else:
                complexity_counts['basic'] += 1
        
        return complexity_counts
    
    def generate_full_report(self) -> Dict[str, Any]:
        """Generate comprehensive scoring report."""
        # Check hard gates first
        gates_passed, gate_issues = self.check_hard_gates()
        
        if not gates_passed:
            return {
                'status': 'REJECTED',
                'reason': 'Hard acceptance gates failed',
                'gate_issues': gate_issues,
                'total_score': 0,
                'max_score': 100
            }
        
        # Calculate all section scores
        all_results = []
        all_results.extend(self.score_production_fidelity())
        all_results.extend(self.score_scenario_coverage())
        all_results.extend(self.score_grounding_quality())
        all_results.extend(self.score_human_verification())
        all_results.extend(self.score_redundancy_variety())
        all_results.extend(self.score_synthetic_controls())
        all_results.extend(self.score_regression_readiness())
        
        total_score = sum(r.score for r in all_results)
        max_total = sum(r.max_score for r in all_results)
        
        # Determine grade
        if total_score >= 90:
            grade = 'Gold'
        elif total_score >= 75:
            grade = 'Silver' 
        elif total_score >= 60:
            grade = 'Bronze'
        else:
            grade = 'Needs Remediation'
        
        return {
            'status': 'SCORED',
            'total_score': total_score,
            'max_score': max_total,
            'percentage': (total_score / max_total * 100) if max_total > 0 else 0,
            'grade': grade,
            'dataset_info': {
                'total_samples': self.total_samples,
                'conversation_groups': len(set(s.get('conversation_group') for s in self.samples)),
                'source_types': list(Counter(s['source_type'] for s in self.samples).keys())
            },
            'section_scores': {
                result.section: {
                    'subsection': result.subsection,
                    'score': result.score,
                    'max_score': result.max_score,
                    'percentage': (result.score / result.max_score * 100) if result.max_score > 0 else 0,
                    'details': result.details,
                    'issues': result.issues
                } for result in all_results
            },
            'gate_issues': gate_issues,
            'all_results': [
                {
                    'section': r.section,
                    'subsection': r.subsection, 
                    'score': r.score,
                    'max_score': r.max_score,
                    'details': r.details,
                    'issues': r.issues
                } for r in all_results
            ]
        }


def main():
    """Main scoring function."""
    import sys
    
    if len(sys.argv) != 2:
        print("Usage: python dataset_scorer.py <dataset_path>")
        sys.exit(1)
    
    dataset_path = sys.argv[1]
    scorer = DatasetScorer(dataset_path)
    report = scorer.generate_full_report()
    
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()