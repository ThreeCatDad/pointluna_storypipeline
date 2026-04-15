"""
Validate source registry against GDELT 7-day data.
Outputs coverage stats and domain frequency analysis.
"""
import os
import json
from collections import defaultdict
from google.cloud import bigquery

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "pointluna-493214")
DATASET = "sandbox"

def load_source_registry():
    """Load source registry JSON."""
    registry_path = "source_classification/source_registry.json"

    with open(registry_path, 'r') as f:
        registry = json.load(f)

    print(f"✓ Loaded {len(registry)} sources from registry")

    # Print breakdown
    by_lean = defaultdict(int)
    state_count = 0
    agg_count = 0

    for source in registry.values():
        if source.get('state_media'):
            state_count += 1
        elif source.get('lean'):
            by_lean[source['lean']] += 1

        if source.get('aggregator'):
            agg_count += 1

    print(f"\nRegistry breakdown:")
    for lean in ['L', 'CL', 'C', 'CR', 'R']:
        if lean in by_lean:
            print(f"  {lean:2} — {by_lean[lean]:2} sources")
    print(f"  STATE — {state_count:2} sources")
    print(f"  Aggregators: {agg_count}")

    return registry

def get_gdelt_domains():
    """Get all domains from GDELT 7-day data with counts."""
    client = bigquery.Client(project=PROJECT)

    query = f"""
    SELECT
      outlet_domain,
      COUNT(*) AS article_count,
      COUNT(DISTINCT GLOBALEVENTID) AS event_count
    FROM `{PROJECT}.{DATASET}.gdelt_7day_filtered`
    WHERE outlet_domain IS NOT NULL
    GROUP BY outlet_domain
    ORDER BY article_count DESC
    """

    results = client.query(query).result()
    domains = {}
    for row in results:
        domains[row['outlet_domain'].lower()] = {
            "article_count": row['article_count'],
            "event_count": row['event_count']
        }

    print(f"\n✓ Found {len(domains)} unique domains in GDELT 7-day data")
    return domains

def analyze_coverage(registry, gdelt_domains):
    """Analyze whitelist coverage against GDELT data."""

    whitelisted = []
    not_whitelisted = []

    for domain, stats in gdelt_domains.items():
        if domain in registry:
            whitelisted.append({
                "domain": domain,
                "outlet_name": registry[domain]['outlet_name'],
                "lean": registry[domain].get('lean', 'STATE'),
                "article_count": stats['article_count'],
                "event_count": stats['event_count'],
                "state_media": registry[domain].get('state_media', False)
            })
        else:
            not_whitelisted.append({
                "domain": domain,
                "article_count": stats['article_count'],
                "event_count": stats['event_count']
            })

    # Sort by article count
    whitelisted.sort(key=lambda x: x['article_count'], reverse=True)
    not_whitelisted.sort(key=lambda x: x['article_count'], reverse=True)

    # Stats
    total_articles = sum(d['article_count'] for d in gdelt_domains.values())
    whitelisted_articles = sum(w['article_count'] for w in whitelisted)
    coverage_pct = (whitelisted_articles / total_articles * 100) if total_articles > 0 else 0

    print(f"\n{'='*60}")
    print(f"COVERAGE ANALYSIS")
    print(f"{'='*60}")
    print(f"Total domains in GDELT:        {len(gdelt_domains)}")
    print(f"Whitelisted domains:           {len(whitelisted)}")
    print(f"Not whitelisted:               {len(not_whitelisted)}")
    print(f"\nTotal articles:                {total_articles:,}")
    print(f"Whitelisted articles:          {whitelisted_articles:,}")
    print(f"Coverage:                      {coverage_pct:.1f}%")

    # Show top whitelisted
    print(f"\n{'='*60}")
    print(f"TOP 20 WHITELISTED SOURCES")
    print(f"{'='*60}")
    for i, item in enumerate(whitelisted[:20], 1):
        lean_label = item['lean'] if item['lean'] else 'STATE'
        print(f"{i:2}. {item['domain']:30} — {lean_label:2} — {item['article_count']:4} articles")

    # Show top not whitelisted
    print(f"\n{'='*60}")
    print(f"TOP 20 NOT WHITELISTED (consider blacklisting)")
    print(f"{'='*60}")
    for i, item in enumerate(not_whitelisted[:20], 1):
        print(f"{i:2}. {item['domain']:30} — {item['article_count']:4} articles")

    return whitelisted, not_whitelisted

def main():
    print(f"\n{'#'*60}")
    print(f"# Point Luna Source Registry Validator")
    print(f"# Validates whitelist coverage against GDELT 7-day data")
    print(f"{'#'*60}\n")

    # Load registry
    registry = load_source_registry()

    # Load GDELT data
    try:
        gdelt_domains = get_gdelt_domains()
    except Exception as e:
        print(f"\n⚠️  Could not load GDELT data: {e}")
        print(f"   Run: gcloud auth application-default login")
        return

    # Analyze coverage
    whitelisted, not_whitelisted = analyze_coverage(registry, gdelt_domains)

    print(f"\n{'#'*60}")
    print(f"# Validation Complete")
    print(f"# Whitelist covers {len(whitelisted)}/{len(gdelt_domains)} domains")
    print(f"# Consider blacklisting the top non-whitelisted domains")
    print(f"{'#'*60}\n")

if __name__ == "__main__":
    main()
