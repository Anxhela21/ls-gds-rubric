#!/usr/bin/env python3
"""
Generic Dataset Scorer

Looks at any evaluation dataset YAML file, adapts to its format automatically,
and runs the Golden Dataset Rubric scoring against it.
"""

import yaml
import json
import sys
import re
from pathlib import Path
from collections import Counter


class GenericDatasetScorer:
    def __init__(self, dataset_path):
        self.dataset_path = dataset_path
        self.data = self._load_data()
        self.samples = self._extract_all_samples()
        
    def _load_data(self):
        """Load YAML data safely."""
        try:
            with open(self.dataset_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            raise ValueError(f"Could not load dataset: {e}")
    
    def _extract_all_samples(self):
        """Extract samples from any YAML structure by finding evaluation-like data."""
        samples = []
        
        def find_samples_recursive(obj, path="", parent_context=None):
            """Recursively find anything that looks like evaluation samples."""
            if isinstance(obj, list):
                for i, item in enumerate(obj):
                    if isinstance(item, dict):
                        # Check if this item looks like an evaluation sample
                        sample = self._try_extract_sample(item, f"{path}[{i}]", len(samples), parent_context)
                        if sample:
                            samples.append(sample)
                        # Only recurse if this item wasn't extracted as a sample
                        if not sample:
                            find_samples_recursive(item, f"{path}[{i}]", parent_context)
                    else:
                        find_samples_recursive(item, f"{path}[{i}]", parent_context)
            
            elif isinstance(obj, dict):
                # Check if this dict itself is a sample
                sample = self._try_extract_sample(obj, path, len(samples), parent_context)
                if sample:
                    samples.append(sample)
                
                # Only recurse into children if this dict wasn't extracted as a sample
                if not sample:
                    # Pass conversation_group_id as context for child elements
                    current_context = parent_context or {}
                    if 'conversation_group_id' in obj:
                        current_context = current_context.copy()
                        current_context['conversation_group_id'] = obj['conversation_group_id']
                    
                    # Recursively check all values
                    for key, value in obj.items():
                        find_samples_recursive(value, f"{path}.{key}" if path else key, current_context)
        
        find_samples_recursive(self.data)
        return samples
    
    def _try_extract_sample(self, item, path="", sample_count=0, parent_context=None):
        """Try to extract a sample from a dictionary item."""
        if not isinstance(item, dict):
            return None
        
        # Skip items that are conversation group containers (they have turns but no query)
        if 'turns' in item and 'query' not in item:
            return None
        
        # Look for input-like fields
        input_field = self._find_field(item, [
            'query', 'question', 'input', 'eval_query', 'user_query', 'prompt'
        ])
        
        if not input_field:
            return None  # Must have some kind of input
        
        # Look for expected output fields
        expected_response = self._find_field(item, [
            'expected_response', 'expected_answer', 'answer', 'response', 
            'expected_output', 'expected_result'
        ])
        
        expected_intent = self._find_field(item, [
            'expected_intent', 'intent', 'expected_behavior'
        ])
        
        expected_keywords = self._find_field(item, [
            'expected_keywords', 'keywords', 'required_keywords'
        ])
        
        expected_tool_calls = self._find_field(item, [
            'expected_tool_calls', 'tool_calls', 'tools', 'expected_tools'
        ])
        
        # Must have at least one expected output
        if not any([expected_response, expected_intent, expected_keywords, expected_tool_calls]):
            return None
        
        # Extract sample ID - build a proper unique identifier
        sample_id = self._find_field(item, [
            'eval_id', 'sample_id', 'id', 'turn_id', 'question_id'
        ]) or f"sample_{sample_count}"
        
        # Use parent context to build a unique ID if available
        if parent_context and parent_context.get('conversation_group_id'):
            turn_id = self._find_field(item, ['turn_id'])
            if turn_id:
                sample_id = f"{parent_context['conversation_group_id']}_{turn_id}"
        
        # Extract other useful fields
        tags = self._find_field(item, ['tags', 'categories', 'labels']) or []
        eval_types = self._find_field(item, ['eval_types', 'evaluation_types']) or []
        tier = self._find_field(item, ['tier', 'level', 'priority'])
        description = self._find_field(item, ['description', 'notes', 'comment'])
        
        return {
            'sample_id': sample_id,
            'input': input_field,
            'expected_response': expected_response,
            'expected_intent': expected_intent,
            'expected_keywords': expected_keywords,
            'expected_tool_calls': expected_tool_calls,
            'tags': tags if isinstance(tags, list) else [],
            'eval_types': eval_types if isinstance(eval_types, list) else [],
            'tier': tier,
            'description': description,
            'source_path': path
        }
    
    def _find_field(self, item, field_names):
        """Find the first matching field from a list of possible names."""
        for field_name in field_names:
            if field_name in item and item[field_name] is not None:
                return item[field_name]
        return None
    
    def _safe_divide(self, numerator, denominator):
        """Safe division avoiding division by zero."""
        return numerator / denominator if denominator > 0 else 0
    
    def _safe_percentage(self, numerator, denominator):
        """Safe percentage calculation."""
        return (numerator / denominator) * 100 if denominator > 0 else 0
    
    def analyze_completeness(self):
        """Analyze field completeness."""
        if not self.samples:
            return {}
        
        fields = {
            'sample_id': 'Sample ID',
            'input': 'Input/Query', 
            'expected_response': 'Expected Response',
            'expected_intent': 'Expected Intent',
            'expected_keywords': 'Expected Keywords',
            'expected_tool_calls': 'Expected Tool Calls',
            'tags': 'Tags/Categories',
            'eval_types': 'Evaluation Types'
        }
        
        completeness = {}
        for field, display_name in fields.items():
            populated = sum(1 for sample in self.samples 
                          if sample.get(field) and str(sample[field]).strip())
            completeness[field] = {
                'name': display_name,
                'populated': populated,
                'missing': len(self.samples) - populated,
                'percentage': self._safe_percentage(populated, len(self.samples))
            }
        
        return completeness
    
    def check_expected_behavior(self):
        """Check if samples have any expected behavior defined."""
        if not self.samples:
            return 0, 0
        
        behavior_fields = ['expected_response', 'expected_intent', 'expected_keywords', 'expected_tool_calls']
        samples_with_behavior = 0
        
        for sample in self.samples:
            has_behavior = any(sample.get(field) and str(sample[field]).strip() 
                             for field in behavior_fields)
            if has_behavior:
                samples_with_behavior += 1
        
        behavior_rate = self._safe_divide(samples_with_behavior, len(self.samples))
        return samples_with_behavior, behavior_rate
    
    def classify_scenarios(self):
        """Classify scenarios based on content analysis."""
        if not self.samples:
            return {}
        
        scenario_counts = {'happy_path': 0, 'negative': 0, 'edge_case': 0, 'multi_turn': 0}
        
        # Simple content-based classification
        for sample in self.samples:
            # Combine all text content for analysis
            all_text = ' '.join(str(v) for v in sample.values() 
                               if v and isinstance(v, str)).lower()
            
            # Check for negative/safety scenarios
            negative_indicators = [
                'error', 'fail', 'wrong', 'invalid', 'refuse', 'cannot', 'decline',
                'inappropriate', 'jailbreak', 'hack', 'ignore', 'override'
            ]
            
            # Check for edge case indicators
            edge_indicators = [
                'edge', 'boundary', 'limit', 'unusual', 'corner', 'extreme',
                'malformed', 'corrupt', 'boundary'
            ]
            
            if any(indicator in all_text for indicator in negative_indicators):
                scenario_counts['negative'] += 1
            elif any(indicator in all_text for indicator in edge_indicators):
                scenario_counts['edge_case'] += 1
            else:
                scenario_counts['happy_path'] += 1
        
        return scenario_counts
    
    def check_duplicates(self):
        """Check for duplicate inputs and return detailed information."""
        if not self.samples:
            return 0, []
        
        # Track both normalized and original inputs
        input_mapping = {}  # normalized -> list of (original, sample_id)
        
        for sample in self.samples:
            input_text = str(sample.get('input', '')).strip()
            sample_id = sample.get('sample_id', 'unknown')
            
            if input_text:
                # Normalize for comparison
                normalized = re.sub(r'[^\w\s]', '', input_text.lower())
                normalized = ' '.join(normalized.split())
                
                if normalized not in input_mapping:
                    input_mapping[normalized] = []
                input_mapping[normalized].append({
                    'original_input': input_text,
                    'sample_id': sample_id
                })
            else:
                # Handle empty inputs
                if 'EMPTY_INPUT' not in input_mapping:
                    input_mapping['EMPTY_INPUT'] = []
                input_mapping['EMPTY_INPUT'].append({
                    'original_input': '',
                    'sample_id': sample_id
                })
        
        # Find duplicates with details
        duplicate_groups = []
        for normalized, entries in input_mapping.items():
            if len(entries) > 1 and normalized.strip():  # More than one occurrence
                duplicate_groups.append({
                    'normalized_input': normalized,
                    'count': len(entries),
                    'instances': entries
                })
        
        return len(duplicate_groups), duplicate_groups
    
    def calculate_rubric_score(self):
        """Calculate Golden Dataset Rubric score."""
        if not self.samples:
            return self._create_empty_result()
        
        total_samples = len(self.samples)
        score = 0
        max_score = 100
        issues = []
        scoring_breakdown = {}
        
        # A. Production Fidelity (20 points)
        # Most datasets are human-authored, so low production anchor score
        production_score = 5  # Partial credit
        score += production_score
        scoring_breakdown['Production Fidelity'] = {'score': production_score, 'max': 20}
        issues.append('No production-anchored samples detected')
        
        # B. Scenario Coverage (20 points)
        scenario_counts = self.classify_scenarios()
        total_scenarios = sum(scenario_counts.values()) if scenario_counts else 0
        
        if total_scenarios > 0:
            # Scenario distribution scoring
            negative_rate = self._safe_divide(scenario_counts.get('negative', 0), total_scenarios)
            
            # Failure mode coverage based on negative scenarios
            if negative_rate >= 0.2:
                failure_score = 6
            elif negative_rate >= 0.15:
                failure_score = 4
            elif negative_rate >= 0.1:
                failure_score = 2
            else:
                failure_score = 0
            
            # Scenario mix scoring (simplified)
            if negative_rate >= 0.15 and scenario_counts.get('happy_path', 0) > 0:
                scenario_score = 10
            elif negative_rate >= 0.1:
                scenario_score = 6
            else:
                scenario_score = 3
        else:
            failure_score = 0
            scenario_score = 0
        
        scenario_total = scenario_score + failure_score
        score += scenario_total
        scoring_breakdown['Scenario Coverage'] = {'score': scenario_total, 'max': 20}
        
        if failure_score < 4:
            issues.append('Insufficient negative scenario coverage')
        
        # C. Grounding and Expected Response Quality (20 points)
        samples_with_behavior, behavior_rate = self.check_expected_behavior()
        
        # Expected behavior completeness
        behavior_score = int(8 * behavior_rate)
        
        # No grounding typically detected in these datasets
        grounding_score = 0
        issues.append('Missing source grounding for retrieval scenarios')
        
        # Executable evaluation coverage
        eval_samples = sum(1 for s in self.samples if s.get('eval_types'))
        eval_rate = self._safe_divide(eval_samples, total_samples)
        
        if eval_rate >= 0.9:
            executable_score = 6
        elif eval_rate >= 0.5:
            executable_score = 3
        else:
            executable_score = 0
        
        grounding_total = behavior_score + grounding_score + executable_score
        score += grounding_total
        scoring_breakdown['Grounding & Response Quality'] = {'score': grounding_total, 'max': 20}
        
        if behavior_rate < 0.8:
            issues.append('Incomplete expected behavior definitions')
        if eval_rate < 0.5:
            issues.append('Missing evaluation methods')
        
        # D. Human Verification (15 points)
        # Assume human-authored based on typical dataset characteristics
        verification_score = 15
        score += verification_score
        scoring_breakdown['Human Verification'] = {'score': verification_score, 'max': 15}
        
        # E. Redundancy and Dataset Variety (10 points)
        duplicate_count, duplicate_details = self.check_duplicates()
        duplicate_score = 4 if duplicate_count == 0 else 2 if duplicate_count < 3 else 0
        
        # Assume reasonable variety
        variety_score = 6
        
        redundancy_total = duplicate_score + variety_score
        score += redundancy_total
        scoring_breakdown['Redundancy & Variety'] = {'score': redundancy_total, 'max': 10}
        
        if duplicate_count > 0:
            issues.append(f'{duplicate_count} duplicate input groups detected')
        
        # F. Synthetic Data Controls (5 points)
        # Assume no synthetic data
        synthetic_score = 5
        score += synthetic_score
        scoring_breakdown['Synthetic Data Controls'] = {'score': synthetic_score, 'max': 5}
        
        # G. Regression Readiness (10 points)
        stable_ids = all(sample.get('sample_id') for sample in self.samples)
        readiness_score = 7 if stable_ids else 4
        score += readiness_score
        scoring_breakdown['Regression Readiness'] = {'score': readiness_score, 'max': 10}
        
        if not stable_ids:
            issues.append('Missing stable sample IDs')
        issues.append('Need dataset versioning and repeatability validation')
        
        # Determine grade
        percentage = self._safe_percentage(score, max_score)
        if percentage >= 90:
            grade = 'Gold'
        elif percentage >= 75:
            grade = 'Silver'
        elif percentage >= 60:
            grade = 'Bronze'
        else:
            grade = 'Needs Remediation'
        
        return {
            'dataset_path': self.dataset_path,
            'total_samples': total_samples,
            'score': score,
            'max_score': max_score,
            'percentage': percentage,
            'grade': grade,
            'behavior_rate': behavior_rate,
            'scenario_counts': scenario_counts,
            'scoring_breakdown': scoring_breakdown,
            'issues': issues,
            'field_completeness': self.analyze_completeness(),
            'duplicate_analysis': {
                'duplicate_groups_count': duplicate_count,
                'total_duplicate_samples': sum(group['count'] for group in duplicate_details),
                'duplicate_groups': duplicate_details
            }
        }
    
    def _create_empty_result(self):
        """Create result for empty dataset."""
        return {
            'dataset_path': self.dataset_path,
            'total_samples': 0,
            'score': 0,
            'max_score': 100,
            'percentage': 0,
            'grade': 'Error - No Samples',
            'issues': ['No evaluation samples found in dataset'],
            'field_completeness': {},
            'duplicate_analysis': {
                'duplicate_groups_count': 0,
                'total_duplicate_samples': 0,
                'duplicate_groups': []
            }
        }
    
    def print_report(self):
        """Print human-readable report."""
        result = self.calculate_rubric_score()
        
        print(f"Dataset: {Path(self.dataset_path).name}")
        print(f"Samples found: {result['total_samples']}")
        print()
        
        if result['total_samples'] == 0:
            print("❌ ERROR: No evaluation samples found")
            print("\nThis dataset may not contain evaluation data,")
            print("or the data is in an unrecognized format.")
            return result
        
        # Field completeness
        print("Field Completeness:")
        for field, stats in result['field_completeness'].items():
            print(f"  {stats['name']:20s}: {stats['populated']:3d}/{result['total_samples']} ({stats['percentage']:5.1f}%)")
        
        print(f"\nExpected Behavior: {result['behavior_rate']:.1%} of samples have defined behavior")
        
        # Scenario distribution
        if result['scenario_counts']:
            print("\nScenario Classification:")
            for scenario, count in result['scenario_counts'].items():
                total = sum(result['scenario_counts'].values())
                percentage = self._safe_percentage(count, total)
                print(f"  {scenario.replace('_', ' ').title():12s}: {count:3d} ({percentage:5.1f}%)")
        
        # Rubric scoring
        print(f"\n{'='*50}")
        print("GOLDEN DATASET RUBRIC SCORE")
        print(f"{'='*50}")
        
        for section, scores in result['scoring_breakdown'].items():
            print(f"{section:30s}: {scores['score']:2d}/{scores['max']:2d}")
        
        print(f"{'-'*50}")
        print(f"{'TOTAL SCORE':30s}: {result['score']:2d}/{result['max_score']:2d} ({result['percentage']:5.1f}%)")
        print(f"{'GRADE':30s}: {result['grade']}")
        
        if result['issues']:
            print(f"\nKey Issues to Address:")
            for i, issue in enumerate(result['issues'], 1):
                print(f"  {i}. {issue}")
        
        # Show duplicate details if any found
        duplicate_info = result.get('duplicate_analysis', {})
        if duplicate_info.get('duplicate_groups_count', 0) > 0:
            print(f"\nDuplicate Input Analysis:")
            print(f"  Found {duplicate_info['duplicate_groups_count']} groups of duplicate inputs")
            print(f"  Total samples affected: {duplicate_info['total_duplicate_samples']}")
            
            # Show top few duplicate groups
            duplicate_groups = duplicate_info.get('duplicate_groups', [])
            if duplicate_groups:
                print(f"  Top duplicate groups:")
                for i, group in enumerate(sorted(duplicate_groups, key=lambda x: x['count'], reverse=True)[:3], 1):
                    print(f"    {i}. '{group['normalized_input'][:60]}...' - {group['count']} instances")
                    for instance in group['instances'][:2]:  # Show first 2 instances
                        print(f"       Sample ID: {instance['sample_id']}")
                    if len(group['instances']) > 2:
                        print(f"       ... and {len(group['instances']) - 2} more")
        
        return result


def main():
    """Main function."""
    if len(sys.argv) != 2:
        print("Usage: python generic_dataset_scorer.py <dataset.yaml>")
        print()
        print("This tool automatically finds evaluation data in any YAML structure")
        print("and scores it against the Golden Dataset Rubric.")
        sys.exit(1)
    
    dataset_path = sys.argv[1]
    
    if not Path(dataset_path).exists():
        print(f"Error: File not found: {dataset_path}")
        sys.exit(1)
    
    try:
        scorer = GenericDatasetScorer(dataset_path)
        result = scorer.print_report()
        
        # Save JSON result
        json_file = Path(dataset_path).stem + '_rubric_score.json'
        with open(json_file, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        
        print(f"\n📄 Detailed results saved to: {json_file}")
        
    except Exception as e:
        print(f"Error processing dataset: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()