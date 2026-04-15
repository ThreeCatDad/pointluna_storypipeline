#!/bin/bash
#
# Sync source_registry.json to BigQuery using bq command-line
# Loads all whitelisted sources including international and state media
#

set -e

PROJECT_ID="pointluna-493214"
DATASET="sandbox"
TABLE="source_registry"
JSON_PATH="source_classification/source_registry.json"

echo "======================================================================"
echo "SYNCING SOURCE REGISTRY TO BIGQUERY"
echo "======================================================================"

# Convert JSON to newline-delimited JSON (NDJSON) for BigQuery
python3 -c "
import json
from pathlib import Path

# Lean score mapping
LEAN_SCORES = {
    'L': -4.0,
    'CL': -2.0,
    'C': 0.0,
    'CR': 2.0,
    'R': 4.0
}

def get_media_bucket(data):
    country = data.get('country', '')
    lean = data.get('lean', 'C')
    state_media = data.get('state_media', False)
    international = data.get('international', False)

    if state_media:
        return 'STATE_MEDIA'
    if international and country not in ['Russia', 'China', 'Iran']:
        return 'WESTERN_INTL'
    if country == 'US':
        if lean in ['L', 'CL']:
            return 'US_LEFT'
        elif lean in ['CR', 'R']:
            return 'US_RIGHT'
        else:
            return 'US_CENTER'
    return 'WESTERN_INTL' if international else 'US_CENTER'

# Load JSON
with open('$JSON_PATH') as f:
    registry = json.load(f)

print(f'\nLoaded {len(registry)} sources from JSON', file=__import__('sys').stderr)

# Show distribution
us_count = len([d for d in registry.values() if d.get('country') == 'US'])
intl_count = len([d for d in registry.values() if d.get('international')])
state_count = len([d for d in registry.values() if d.get('state_media')])

print(f'\nDistribution:', file=__import__('sys').stderr)
print(f'  US: {us_count}', file=__import__('sys').stderr)
print(f'  International: {intl_count}', file=__import__('sys').stderr)
print(f'  State Media: {state_count}', file=__import__('sys').stderr)

# Count by bucket
buckets = {}
for domain, data in registry.items():
    bucket = get_media_bucket(data)
    buckets[bucket] = buckets.get(bucket, 0) + 1

print(f'\nBy media bucket:', file=__import__('sys').stderr)
for bucket in sorted(buckets.keys()):
    print(f'  {bucket}: {buckets[bucket]}', file=__import__('sys').stderr)

# Convert to NDJSON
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
    print(json.dumps(row))
" > /tmp/source_registry.ndjson

# Clear existing data
echo -e "\nClearing existing data from ${PROJECT_ID}.${DATASET}.${TABLE}..."
bq query --project_id=${PROJECT_ID} --use_legacy_sql=false \
  "DELETE FROM \`${PROJECT_ID}.${DATASET}.${TABLE}\` WHERE TRUE"

# Load new data
echo -e "\nInserting $(wc -l < /tmp/source_registry.ndjson) rows..."
bq load --project_id=${PROJECT_ID} --source_format=NEWLINE_DELIMITED_JSON \
  ${DATASET}.${TABLE} /tmp/source_registry.ndjson

echo -e "\n✅ Successfully synced sources to BigQuery"
echo "======================================================================"

# Cleanup
rm /tmp/source_registry.ndjson
