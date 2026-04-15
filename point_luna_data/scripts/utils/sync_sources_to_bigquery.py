#!/usr/bin/env python3
"""
Sync source_registry.json to BigQuery
Loads all whitelisted sources including international and state media

Usage:
    python scripts/utils/sync_sources_to_bigquery.py
"""

import json
from google.cloud import bigquery
from pathlib import Path

PROJECT_ID = "pointluna-493214"
DATASET = "sandbox"
TABLE = "source_registry"

# Lean score mapping
LEAN_SCORES = {
    'L': -4.0,    # Left
    'CL': -2.0,   # Center-Left
    'C': 0.0,     # Center
    'CR': 2.0,    # Center-Right
    'R': 4.0      # Right
}

# Media bucket mapping (5-bucket system)
def get_media_bucket(data):
    """Map source to one of 5 buckets for outlet selection"""
    country = data.get('country', '')
    lean = data.get('lean', 'C')
    state_media = data.get('state_media', False)
    international = data.get('international', False)

    # State media (Russia, China, Iran)
    if state_media:
        return 'STATE_MEDIA'

    # Western international (non-US, non-state)
    if international and country not in ['Russia', 'China', 'Iran']:
        return 'WESTERN_INTL'

    # US outlets by political lean
    if country == 'US':
        if lean in ['L', 'CL']:
            return 'US_LEFT'
        elif lean in ['CR', 'R']:
            return 'US_RIGHT'
        else:
            return 'US_CENTER'

    # Default for edge cases
    return 'WESTERN_INTL' if international else 'US_CENTER'

def main():
    print("="*70)
    print("SYNCING SOURCE REGISTRY TO BIGQUERY")
    print("="*70)

    # Load JSON
    json_path = Path(__file__).parent.parent.parent / 'source_classification' / 'source_registry.json'
    with open(json_path) as f:
        registry = json.load(f)

    print(f"\nLoaded {len(registry)} sources from JSON")

    # Convert to BigQuery rows
    rows = []
    for domain, data in registry.items():
        row = {
            'domain': domain,
            'outlet_name': data.get('outlet_name', ''),
            'country': data.get('country', 'Unknown'),
            'political_lean': data.get('lean', 'C'),
            'lean_score': LEAN_SCORES.get(data.get('lean', 'C'), 0.0),
            'media_bucket': get_media_bucket(data),
            'is_paywalled': data.get('paywall', False),
            'is_state_media': data.get('state_media', False),
            'is_international': data.get('international', False),
            'is_aggregator': data.get('aggregator', False),
            'parent_only': data.get('parent_only', False),
            'active': True,
            'notes': data.get('notes', '')
        }
        rows.append(row)

    # Show distribution
    print("\nDistribution:")
    print(f"  US: {len([r for r in rows if r['country'] == 'US'])}")
    print(f"  International: {len([r for r in rows if r['is_international']])}")
    print(f"  State Media: {len([r for r in rows if r['is_state_media']])}")

    print("\nBy media bucket:")
    buckets = {}
    for row in rows:
        bucket = row['media_bucket']
        buckets[bucket] = buckets.get(bucket, 0) + 1
    for bucket in sorted(buckets.keys()):
        print(f"  {bucket}: {buckets[bucket]}")

    # Delete existing data and insert new
    client = bigquery.Client(project=PROJECT_ID)
    table_id = f"{PROJECT_ID}.{DATASET}.{TABLE}"

    print(f"\nClearing existing data from {table_id}...")
    client.query(f"DELETE FROM `{table_id}` WHERE TRUE").result()

    print(f"Inserting {len(rows)} rows...")
    errors = client.insert_rows_json(table_id, rows)

    if errors:
        print(f"\n❌ Errors: {errors}")
    else:
        print(f"\n✅ Successfully synced {len(rows)} sources to BigQuery")

    print("="*70)

if __name__ == "__main__":
    main()
