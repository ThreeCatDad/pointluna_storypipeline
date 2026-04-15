"""
Build final source registry using AllSides + manual whitelist.
Only includes parent outlets (no affiliates).
"""
import csv
import json

def load_whitelist():
    """Load manually curated whitelist with domain mappings."""
    sources = {}

    # Country/region mapping for international outlets
    international_mapping = {
        "bbc.com": "UK",
        "theguardian.com": "UK",
        "independent.co.uk": "UK",
        "dailymail.co.uk": "UK",
        "ft.com": "UK",
        "aljazeera.com": "Qatar",
        "dw.com": "EU",
        "euronews.com": "EU",
        "middleeasteye.net": "UK",
        "cbc.ca": "Canada",
        "cp24.com": "Canada",
        "globalnews.ca": "Canada",
        "ctvnews.ca": "Canada",
    }

    # Paywall mapping (sources with paywalls that block GDELT scraping)
    paywall_mapping = {
        "nytimes.com": True,
        "washingtonpost.com": True,
        "wsj.com": True,
        "ft.com": True,
        "newyorker.com": True,
        "theatlantic.com": True,
        "economist.com": True,
    }

    with open("source_classification/whitelist_manual_mapping.csv", 'r') as f:
        reader = csv.DictReader(f)

        for row in reader:
            domain = row['domain'].lower().strip()
            sources[domain] = {
                "outlet_name": row['allsides_name'],
                "lean": row['lean'],
                "source": "allsides_2019",
                "confidence": "high",
                "parent_only": row['parent_only'] == 'TRUE',
                "aggregator": False,
                "state_media": False,
                "international": domain in international_mapping,
                "country": international_mapping.get(domain, "US"),
                "paywall": paywall_mapping.get(domain, False),
                "notes": row['notes']
            }

    print(f"✓ Loaded {len(sources)} parent outlets from whitelist")
    return sources

def add_aggregators(sources):
    """Mark known aggregators."""

    aggregators = {
        "apnews.com": {"outlet_name": "Associated Press", "lean": "C", "country": "US", "paywall": False, "notes": "Wire service - syndicated everywhere"},
        "reuters.com": {"outlet_name": "Reuters", "lean": "C", "country": "UK", "paywall": False, "notes": "Wire service - syndicated everywhere"},
    }

    for domain, data in aggregators.items():
        if domain in sources:
            sources[domain]["aggregator"] = True
            sources[domain]["notes"] += f" | AGGREGATOR: {data['notes']}"
        else:
            # Add if not already in whitelist
            sources[domain] = {
                "outlet_name": data['outlet_name'],
                "lean": data['lean'],
                "source": "manual_supplement",
                "confidence": "high",
                "parent_only": True,
                "aggregator": True,
                "state_media": False,
                "international": data['country'] != "US",
                "country": data['country'],
                "paywall": data['paywall'],
                "notes": data['notes']
            }

    agg_count = len([s for s in sources.values() if s.get('aggregator')])
    print(f"✓ Marked {agg_count} aggregators")
    return sources

def add_state_media(sources):
    """Add state media outlets."""

    state_media = {
        # Russia
        "rt.com": {"outlet_name": "RT (Russia Today)", "lean": None, "country": "Russia", "flag": "STATE_RU"},
        "sputnikglobe.com": {"outlet_name": "Sputnik", "lean": None, "country": "Russia", "flag": "STATE_RU"},
        "tass.com": {"outlet_name": "TASS", "lean": None, "country": "Russia", "flag": "STATE_RU"},
        "ria.ru": {"outlet_name": "RIA Novosti", "lean": None, "country": "Russia", "flag": "STATE_RU"},

        # China
        "xinhuanet.com": {"outlet_name": "Xinhua", "lean": None, "country": "China", "flag": "STATE_CN"},
        "cgtn.com": {"outlet_name": "CGTN", "lean": None, "country": "China", "flag": "STATE_CN"},
        "chinadaily.com.cn": {"outlet_name": "China Daily", "lean": None, "country": "China", "flag": "STATE_CN"},
        "globaltimes.cn": {"outlet_name": "Global Times", "lean": None, "country": "China", "flag": "STATE_CN"},

        # Iran
        "presstv.ir": {"outlet_name": "Press TV", "lean": None, "country": "Iran", "flag": "STATE_IR"},
        "presstv.com": {"outlet_name": "Press TV", "lean": None, "country": "Iran", "flag": "STATE_IR"},
        "tasnimnews.com": {"outlet_name": "Tasnim News", "lean": None, "country": "Iran", "flag": "STATE_IR"},
        "mehrnews.com": {"outlet_name": "Mehr News", "lean": None, "country": "Iran", "flag": "STATE_IR"},
        "irna.ir": {"outlet_name": "IRNA", "lean": None, "country": "Iran", "flag": "STATE_IR"},
    }

    for domain, data in state_media.items():
        sources[domain] = {
            "outlet_name": data['outlet_name'],
            "lean": data['lean'],
            "source": "manual_state_media",
            "confidence": "high",
            "parent_only": True,
            "aggregator": False,
            "state_media": True,
            "international": True,
            "country": data['country'],
            "paywall": False,  # State media is always free
            "state_flag": data['flag'],
            "notes": f"State media - {data['flag']}"
        }

    state_count = len([s for s in sources.values() if s.get('state_media')])
    print(f"✓ Added {state_count} state media outlets")
    return sources

def add_manual_supplements(sources):
    """Add sources not in AllSides but important for GDELT coverage."""

    supplements = {
        # Canadian
        "cbc.ca": {"outlet_name": "CBC", "lean": "C", "country": "Canada", "paywall": False, "notes": "Canadian public broadcaster"},
        "cp24.com": {"outlet_name": "CP24", "lean": "C", "country": "Canada", "paywall": False, "notes": "Canadian local news"},
        "globalnews.ca": {"outlet_name": "Global News", "lean": "C", "country": "Canada", "paywall": False, "notes": "Canadian network"},
        "ctvnews.ca": {"outlet_name": "CTV News", "lean": "C", "country": "Canada", "paywall": False, "notes": "Canadian network"},

        # US local/digital
        "laist.com": {"outlet_name": "LAist", "lean": "CL", "country": "US", "paywall": False, "notes": "LA public radio digital"},

        # International
        "middleeasteye.net": {"outlet_name": "Middle East Eye", "lean": "CL", "country": "UK", "paywall": False, "notes": "UK-based ME coverage"},
        "dw.com": {"outlet_name": "Deutsche Welle", "lean": "C", "country": "EU", "paywall": False, "notes": "German public international"},
        "euronews.com": {"outlet_name": "Euronews", "lean": "C", "country": "EU", "paywall": False, "notes": "European news"},
    }

    added = 0
    for domain, data in supplements.items():
        if domain not in sources:
            sources[domain] = {
                "outlet_name": data['outlet_name'],
                "lean": data['lean'],
                "source": "manual_supplement",
                "confidence": "medium",
                "parent_only": True,
                "aggregator": False,
                "state_media": False,
                "international": data['country'] != "US",
                "country": data['country'],
                "paywall": data['paywall'],
                "notes": data['notes']
            }
            added += 1

    print(f"✓ Added {added} manual supplements")
    return sources

def save_registry(sources, output_file="source_classification/source_registry.json"):
    """Save final registry."""

    with open(output_file, 'w') as f:
        json.dump(sources, f, indent=2, sort_keys=True)

    print(f"\n✓ Saved {len(sources)} sources to {output_file}")

    # Print stats
    by_lean = {}
    for s in sources.values():
        lean = s.get('lean', 'STATE')
        by_lean[lean] = by_lean.get(lean, 0) + 1

    print(f"\nBreakdown by bias:")
    for lean in ['L', 'CL', 'C', 'CR', 'R', 'STATE', None]:
        count = by_lean.get(lean, 0)
        if count > 0:
            lean_label = lean if lean else "STATE (no L/R rating)"
            print(f"  {lean_label:20} — {count:3} sources")

    state_count = len([s for s in sources.values() if s.get('state_media')])
    agg_count = len([s for s in sources.values() if s.get('aggregator')])
    parent_count = len([s for s in sources.values() if s.get('parent_only')])

    print(f"\nSpecial categories:")
    print(f"  State media:       {state_count}")
    print(f"  Aggregators:       {agg_count}")
    print(f"  Parent-only:       {parent_count}")

    # Show by source
    by_source = {}
    for s in sources.values():
        src = s.get('source', 'unknown')
        by_source[src] = by_source.get(src, 0) + 1

    print(f"\nBy data source:")
    for src, count in sorted(by_source.items()):
        print(f"  {src:25} — {count:3} sources")

def main():
    print(f"\n{'#'*60}")
    print(f"# Building Point Luna Source Registry")
    print(f"# Strategy: Parent outlets only (no affiliates)")
    print(f"# Primary source: AllSides 2019 + manual curation")
    print(f"{'#'*60}\n")

    sources = load_whitelist()
    sources = add_aggregators(sources)
    sources = add_state_media(sources)
    sources = add_manual_supplements(sources)
    save_registry(sources)

    print(f"\n{'#'*60}")
    print(f"# ✓ Registry complete")
    print(f"# All ratings from AllSides (credible)")
    print(f"# Use source_registry.json in your pipeline")
    print(f"{'#'*60}\n")

if __name__ == "__main__":
    main()
