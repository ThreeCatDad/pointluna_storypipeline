"""
Point Luna — Bucketed Event Scoring
Pick the STRONGEST story from each theme bucket (not highest-scoring overall).

Ensures diversity by design: 1 Trump story, 1 Gaza story, 1 immigration story, etc.

Reads directly from BigQuery preprocessed tables, writes to BigQuery scoring tables.

Usage:
    python scripts/01_score_events_bucketed.py

Input (BigQuery):
    - preprocessed_events
    - preprocessed_mentions
    - preprocessed_articles

Output (BigQuery):
    - scored_events (all events with scores)
    - spotlight_stories (8-12 bucketed stories)
    - ranked_stories (all others, sorted by score)
    - bucket_selection_log (audit trail)
    - bucket_steals (multi-bucket matches)
"""
import pandas as pd
import json
import os
import uuid
from datetime import datetime
from collections import defaultdict
from google.cloud import bigquery

# ---
# THEME BUCKETS
# Stories are assigned to ONE bucket (first match wins)
# Order matters: check most specific first
# ---

THEME_BUCKETS = {
    # Legal & Scandals (check first - most specific)
    "legal_scandals": ["epstein", "indicted", "convicted", "impeach"],

    # Named Politicians (before generic themes)
    "trump": ["trump", "maga", "mar-a-lago"],
    "biden_harris": ["biden", "harris", "kamala"],

    # International Conflicts (specific regions)
    "gaza_israel": ["gaza", "palestine", "hamas", "west bank", "idf"],
    "iran": ["iran", "hormuz", "tehran", "khamenei"],
    "russia_ukraine": ["russia", "ukraine", "putin", "nato", "zelensky", "kremlin"],
    "china": ["china", "xi jinping", "taiwan", "beijing"],

    # US Domestic Issues (FIXED: made keywords more specific)
    "immigration": ["immigration", "ice raid", "border patrol", "deportation", "asylum seeker"],
    "abortion": ["abortion", "reproductive rights", "roe v wade", "planned parenthood", "pro-life", "pro-choice"],
    "trans_lgbtq": ["transgender", "lgbtq", "gender identity", "drag show", "pride parade"],
    "guns": ["gun control", "mass shooting", "school shooting", "second amendment", "nra"],

    # Institutions & Power (NEW: added federal_elections, split supreme_court)
    "congress": ["congress", "senate vote", "house vote", "speaker of the house", "filibuster"],
    "supreme_court": ["supreme court", "scotus", "chief justice"],
    "federal_elections": ["voting rights", "election integrity", "voter suppression", "ballot"],

    # Economic (NEW: split out tariffs and healthcare)
    "economy": ["federal reserve", "inflation rate", "interest rate hike", "recession", "unemployment"],
    "tariffs_trade": ["tariff", "trade war", "trade deficit", "import tax"],
    "healthcare": ["medicaid", "medicare", "affordable care act", "obamacare", "drug pricing"],
    "tech_billionaires": ["elon musk", "jeff bezos", "mark zuckerberg", "tiktok ban"],

    # Climate & Environment
    "climate": ["climate change", "fossil fuel", "epa regulation", "carbon emission", "global warming"],

    # Culture & Education
    "education": ["dei program", "book ban", "critical race theory", "school board"],
    "police": ["police brutality", "black lives matter", "defund police"],

    # Disasters
    "disasters": ["earthquake", "category 5", "wildfire", "tornado"],

    # Wildcard (catch-all)
    "wildcard": []
}

# ---
# STORIES PER BUCKET
# How many stories to pick from each bucket
# ---

STORIES_PER_BUCKET = {
    # Tier 1: Always spicy (pick 1)
    "trump": 1,
    "gaza_israel": 1,
    "immigration": 1,
    "iran": 1,

    # Tier 2: Often spicy (pick 1 if qualified)
    "biden_harris": 1,
    "china": 1,
    "russia_ukraine": 1,
    "abortion": 1,
    "trans_lgbtq": 1,
    "legal_scandals": 1,
    "guns": 1,
    "tariffs_trade": 1,  # NEW

    # Tier 3: Sometimes spicy (pick 1 if high score)
    "congress": 1,
    "supreme_court": 1,
    "federal_elections": 1,  # NEW
    "economy": 1,
    "healthcare": 1,  # NEW
    "tech_billionaires": 1,
    "climate": 1,
    "education": 1,
    "police": 1,
    "disasters": 1,

    # Wildcard: Fill remaining slots (or promote from Ranked if Spotlight < 8)
    "wildcard": 3
}

MIN_SPOTLIGHT_SIZE = 8  # If Spotlight has fewer than this, promote from Ranked

# ---
# MINIMUM SCORE THRESHOLDS
# Don't pick garbage just to fill a bucket
# ---

BUCKET_TIERS = {
    "tier1": ["trump", "gaza_israel", "immigration", "iran"],
    "tier2": ["biden_harris", "china", "russia_ukraine", "abortion", "trans_lgbtq", "legal_scandals", "guns", "tariffs_trade"],
    "tier3": ["congress", "supreme_court", "federal_elections", "economy", "healthcare", "tech_billionaires", "climate", "education", "police", "disasters"],
    "wildcard": ["wildcard"]
}

MIN_SCORE_BY_TIER = {
    "tier1": 55,   # RAISED: Tier 1 stories must be actually spicy (was 45)
    "tier2": 50,   # Medium bar
    "tier3": 55,   # Higher bar (only pick if really good)
    "wildcard": 60 # Only exceptional unclassified stories
}

def get_tier(bucket_name):
    """Get tier for a bucket (for threshold lookup)."""
    for tier, buckets in BUCKET_TIERS.items():
        if bucket_name in buckets:
            return tier
    return "wildcard"

# ---
# SCORING COMPONENTS
# Same as old script, but scores only compared within bucket
# ---

ARTICLE_VOLUME_SCORE = {
    100: 30,
    50:  20,
    20:  10,
    0:    0,
}

QUAD_CLASS_SCORE = {
    4: 20,  # Material Conflict
    3: 10,  # Verbal Conflict
    2:  5,  # Material Cooperation
    1:  0,  # Verbal Cooperation
}

def tone_score(avg_tone):
    """AvgTone: -100 (crisis) to +100 (positive)."""
    if avg_tone <= -10:
        return 20
    elif avg_tone <= -6:
        return 12
    elif avg_tone <= -3:
        return 5
    else:
        return 0

def calculate_tone_divergence(event_id, mentions_df):
    """High standard deviation = "different movies" coverage."""
    event_mentions = mentions_df[mentions_df['event_id'] == event_id]

    if len(event_mentions) < 3:
        return 0

    tones = event_mentions['article_tone'].dropna()

    if len(tones) < 3:
        return 0

    std_dev = tones.std()

    if std_dev >= 8:
        return 25
    elif std_dev >= 5:
        return 15
    elif std_dev >= 3:
        return 8
    else:
        return 0

BREAKING_TRIGGERS = [
    "assassination", "nuclear", "coup", "resign", "arrested",
    "earthquake", "attack", "bombing", "strike"
]

# Sexual misconduct boost (name and shame - always spicy)
SEXUAL_MISCONDUCT_KEYWORDS = [
    "sexual assault", "sexual harassment", "sexual misconduct",
    "rape", "abuse allegation", "accuser", "metoo", "me too",
    "inappropriate conduct", "groping", "harassment allegation"
]

SEXUAL_MISCONDUCT_BOOST = 30  # Massive boost (highly divergent coverage)

def score_event(row, mentions_df, articles_df):
    """
    Score event 0-100.
    Scores are only compared within the same bucket.
    """
    score = 0
    boosts_applied = []

    # Parse fields (preprocessed column names)
    article_count = row.get('num_mentions', 0)
    quad_class = row.get('quad_class', 0)
    avg_tone = row.get('avg_tone', 0)
    actor1 = str(row.get('actor1_name', '')).upper()
    actor2 = str(row.get('actor2_name', '')).upper()
    geo = str(row.get('action_geo_fullname', '')).upper()

    # Get event mentions to extract themes/persons from articles
    event_id = row['event_id']
    event_mentions = mentions_df[mentions_df['event_id'] == event_id]
    article_urls = event_mentions['article_url'].unique()

    # Get article metadata (themes, persons)
    event_articles = articles_df[articles_df['article_url'].isin(article_urls)]
    themes_str = ' '.join(event_articles['themes'].dropna().astype(str)).upper()
    persons_str = ' '.join(event_articles['persons'].dropna().astype(str)).upper()

    full_text = f"{actor1} {actor2} {geo} {themes_str} {persons_str}"

    # 1. Article volume
    for threshold in sorted(ARTICLE_VOLUME_SCORE.keys(), reverse=True):
        if article_count >= threshold:
            score += ARTICLE_VOLUME_SCORE[threshold]
            boosts_applied.append(f"volume:{article_count}")
            break

    # 2. Conflict type
    score += QUAD_CLASS_SCORE.get(quad_class, 0)
    if quad_class > 0:
        boosts_applied.append(f"conflict:Q{quad_class}")

    # 3. Tone score
    tone_points = tone_score(avg_tone)
    score += tone_points
    if tone_points > 0:
        boosts_applied.append(f"tone:{avg_tone:.1f}→+{tone_points}")

    # 4. Tone divergence (HIGH VALUE for Point Luna)
    tone_div = calculate_tone_divergence(event_id, mentions_df)
    score += tone_div
    if tone_div > 0:
        boosts_applied.append(f"divergence:+{tone_div}")

    # 5. Sexual misconduct boost (name and shame)
    for keyword in SEXUAL_MISCONDUCT_KEYWORDS:
        if keyword.upper() in full_text:
            score += SEXUAL_MISCONDUCT_BOOST
            boosts_applied.append(f"sexual_misconduct:+{SEXUAL_MISCONDUCT_BOOST}")
            break  # Only apply once

    # 6. Breaking news override
    for trigger in BREAKING_TRIGGERS:
        if trigger.upper() in full_text:
            score = max(score, 95)
            boosts_applied.append(f"breaking:{trigger}")
            break

    return min(score, 100), boosts_applied

# ---
# BUCKET ASSIGNMENT
# ---

def assign_bucket(row, articles_df):
    """
    Assign event to ONE bucket (first match wins).
    Order matters: check specific → generic.

    Returns: (bucket_name, confidence, matched_keywords, also_matched_buckets)
    """
    # Preprocessed column names
    actor1 = str(row.get('actor1_name', '')).lower()
    actor2 = str(row.get('actor2_name', '')).lower()
    geo = str(row.get('action_geo_fullname', '')).lower()

    # Get article metadata (themes, persons) from articles table
    event_id = row['event_id']
    event_articles = articles_df[articles_df['event_id'] == event_id]
    themes = ' '.join(event_articles['themes'].dropna().astype(str)).lower()
    persons = ' '.join(event_articles['persons'].dropna().astype(str)).lower()

    full_text = f"{actor1} {actor2} {geo} {themes} {persons}"

    # Track all buckets that match
    all_matches = {}  # bucket_name -> [matched_keywords]

    for bucket_name, keywords in THEME_BUCKETS.items():
        if bucket_name == "wildcard":
            continue

        matched = [kw for kw in keywords if kw in full_text]
        if matched:
            all_matches[bucket_name] = matched

    # No matches → wildcard
    if not all_matches:
        return "wildcard", "low", [], []

    # First match wins (bucket assignment)
    primary_bucket = list(all_matches.keys())[0]
    matched_keywords = all_matches[primary_bucket]
    also_matched = [b for b in all_matches.keys() if b != primary_bucket]

    # Confidence based on keyword count
    keyword_count = len(matched_keywords)
    if keyword_count >= 3:
        confidence = "high"
    elif keyword_count == 2:
        confidence = "medium"
    else:
        confidence = "low"

    return primary_bucket, confidence, matched_keywords, also_matched

# ---
# BIGQUERY WRITE FUNCTIONS
# ---

def write_to_bigquery(client, table_id, rows):
    """Write rows to BigQuery table."""
    if not rows:
        print(f"  ⚠️  No rows to write to {table_id}")
        return

    errors = client.insert_rows_json(table_id, rows)
    if errors:
        print(f"  ❌ Errors inserting to {table_id}: {errors}")
    else:
        print(f"  ✓ Wrote {len(rows)} rows to {table_id}")

def prepare_event_row(event, run_id):
    """Convert event dict to BigQuery row format."""
    return {
        'event_id': event['event_id'],
        'bucket': event['bucket'],
        'bucket_confidence': event.get('bucket_confidence', 'unknown'),
        'matched_keywords': event.get('matched_keywords', []),
        'also_matched_buckets': event.get('also_matched_buckets', []),
        'score': event['score'],
        'boosts': event['boosts'],
        'article_count': event.get('article_count', 0),
        'actor1': event.get('actor1', ''),
        'actor2': event.get('actor2', ''),
        'quad_class': event.get('quad_class', 0),
        'avg_tone': event.get('avg_tone', 0.0),
        'geo': event.get('geo', ''),
        'geo_country': event.get('geo_country', ''),
        'scored_at': datetime.utcnow().isoformat(),
        'pipeline_version': 'bucketed_v2'
    }

# ---
# MAIN SCORING LOGIC
# ---

def main():
    print("\n" + "="*60)
    print("Point Luna — Bucketed Event Scoring")
    print("="*60 + "\n")

    # Initialize BigQuery client
    client = bigquery.Client(project='pointluna-493214')

    # Load data directly from BigQuery preprocessed tables
    print("Loading data from BigQuery preprocessed tables...")

    # Query events (today's ingestion)
    # num_mentions now counts only whitelisted outlets (not junk aggregators)
    events_query = """
    SELECT *
    FROM `pointluna-493214.sandbox.preprocessed_events`
    WHERE DATE(ingested_at) = CURRENT_DATE()
    """
    events = client.query(events_query).to_dataframe()
    print(f"  ✓ Loaded {len(events):,} events (whitelisted mentions only)")

    # Query mentions (today's ingestion)
    mentions_query = """
    SELECT *
    FROM `pointluna-493214.sandbox.preprocessed_mentions`
    WHERE DATE(ingested_at) = CURRENT_DATE()
    """
    mentions = client.query(mentions_query).to_dataframe()
    print(f"  ✓ Loaded {len(mentions):,} mentions")

    # Query articles (today's ingestion)
    articles_query = """
    SELECT *
    FROM `pointluna-493214.sandbox.preprocessed_articles`
    WHERE DATE(ingested_at) = CURRENT_DATE()
    """
    articles = client.query(articles_query).to_dataframe()
    print(f"  ✓ Loaded {len(articles):,} articles\n")

    # Join articles with mentions to get event_id
    print("Joining articles with mentions...")
    articles_with_events = articles.merge(
        mentions[['article_url', 'event_id']].drop_duplicates(),
        on='article_url',
        how='left'
    )
    print(f"  ✓ Joined {len(articles_with_events):,} articles with event IDs\n")

    # 1. Assign buckets
    print("Assigning events to buckets...")
    results = []
    bucket_counts = defaultdict(int)
    bucket_steals = []  # Track stories stolen by higher-priority buckets

    for idx, row in events.iterrows():
        bucket, confidence, matched_kw, also_matched = assign_bucket(row, articles_with_events)
        score, boosts = score_event(row, mentions, articles_with_events)

        results.append({
            'event_id': int(row['event_id']),
            'bucket': bucket,
            'bucket_confidence': confidence,
            'matched_keywords': matched_kw,
            'also_matched_buckets': also_matched,
            'score': score,
            'boosts': boosts,
            'article_count': int(row.get('num_mentions', 0)),
            'actor1': str(row.get('actor1_name', '')) if pd.notna(row.get('actor1_name')) else '',
            'actor2': str(row.get('actor2_name', '')) if pd.notna(row.get('actor2_name')) else '',
            'quad_class': int(row.get('quad_class', 0)),
            'avg_tone': float(row.get('avg_tone', 0)),
            'geo': str(row.get('action_geo_fullname', '')) if pd.notna(row.get('action_geo_fullname')) else '',
            'geo_country': str(row.get('action_geo_country_code', '')) if pd.notna(row.get('action_geo_country_code')) else '',
        })

        bucket_counts[bucket] += 1

        # Track bucket steals
        if also_matched:
            actor1_val = row.get('actor1_name', '')
            actor1_str = str(actor1_val) if pd.notna(actor1_val) else ''
            bucket_steals.append({
                'event_id': int(row['event_id']),
                'actor1': actor1_str[:40],
                'assigned_to': bucket,
                'also_matched': also_matched,
                'score': score
            })

        if (idx + 1) % 50 == 0:
            print(f"  Processed {idx + 1}/{len(events)} events...")

    print(f"  ✓ Assigned {len(results):,} events to buckets\n")

    # Show bucket distribution
    print("="*60)
    print("BUCKET DISTRIBUTION (before selection)")
    print("="*60)
    for bucket in sorted(bucket_counts.keys(), key=lambda b: bucket_counts[b], reverse=True):
        print(f"{bucket:20s}: {bucket_counts[bucket]:3d} events")

    # 2. Group by bucket
    print("\n\nGrouping by bucket...")
    buckets = defaultdict(list)
    for event in results:
        buckets[event['bucket']].append(event)

    # 3. Pick top N from each bucket
    print("Selecting top stories from each bucket...\n")
    selected = []
    selection_log = []

    for bucket_name, max_stories in STORIES_PER_BUCKET.items():
        bucket_events = sorted(buckets.get(bucket_name, []), key=lambda x: x['score'], reverse=True)

        if not bucket_events:
            selection_log.append({
                'bucket': bucket_name,
                'selected': 0,
                'reason': 'no events in bucket'
            })
            continue

        # Apply minimum score threshold
        tier = get_tier(bucket_name)
        min_score = MIN_SCORE_BY_TIER[tier]

        qualified = [e for e in bucket_events if e['score'] >= min_score]

        if not qualified:
            selection_log.append({
                'bucket': bucket_name,
                'selected': 0,
                'reason': f'no events above {min_score} threshold (top score: {bucket_events[0]["score"]})'
            })
            continue

        # Take top N
        top_stories = qualified[:max_stories]
        selected.extend(top_stories)

        selection_log.append({
            'bucket': bucket_name,
            'selected': len(top_stories),
            'top_score': top_stories[0]['score'],
            'reason': 'qualified'
        })

    # 4. Ensure minimum Spotlight size
    if len(selected) < MIN_SPOTLIGHT_SIZE:
        print(f"\n⚠️  Spotlight has only {len(selected)} stories (minimum: {MIN_SPOTLIGHT_SIZE})")
        print(f"   Promoting highest-scoring Ranked stories to reach minimum...\n")

        # Get all non-selected stories, sorted by score
        selected_ids = set(e['event_id'] for e in selected)
        candidates = [e for e in results if e['event_id'] not in selected_ids]
        candidates_sorted = sorted(candidates, key=lambda x: x['score'], reverse=True)

        # Promote until we hit minimum
        needed = MIN_SPOTLIGHT_SIZE - len(selected)
        promoted = candidates_sorted[:needed]

        for event in promoted:
            event['promoted_from_ranked'] = True
            selection_log.append({
                'bucket': event['bucket'],
                'selected': 1,
                'top_score': event['score'],
                'reason': f'promoted to meet minimum ({len(selected)} → {MIN_SPOTLIGHT_SIZE})'
            })

        selected.extend(promoted)

    # 5. Split into Spotlight vs. Ranked
    selected_ids = set(e['event_id'] for e in selected)
    ranked = [e for e in results if e['event_id'] not in selected_ids]
    ranked_sorted = sorted(ranked, key=lambda x: x['score'], reverse=True)

    # Assign tiers
    for event in selected:
        event['tier'] = 'spotlight'
    for event in ranked:
        event['tier'] = 'ranked'

    print("="*60)
    print("BUCKET SELECTION LOG")
    print("="*60)
    for log in selection_log:
        if log['selected'] > 0:
            print(f"✓ {log['bucket']:20s}: {log['selected']} story (top score: {log['top_score']})")
        else:
            print(f"✗ {log['bucket']:20s}: {log['reason']}")

    # Show final selection
    print("\n" + "="*60)
    print(f"SPOTLIGHT — {len(selected)} STORIES (bucketed, passed thresholds)")
    print("="*60)
    selected_sorted = sorted(selected, key=lambda x: x['score'], reverse=True)
    for i, event in enumerate(selected_sorted, 1):
        print(f"{i:2d}. [{event['score']:3d}] [{event['bucket']:20s}] {event['actor1'][:35]:35} | {event['boosts'][:2]}")

    # Bucket breakdown
    print("\n" + "="*60)
    print("SPOTLIGHT BY BUCKET")
    print("="*60)
    final_buckets = defaultdict(int)
    for event in selected:
        final_buckets[event['bucket']] += 1

    for bucket in sorted(final_buckets.keys()):
        print(f"{bucket:20s}: {final_buckets[bucket]} story")

    print(f"\nTotal Spotlight: {len(selected)} stories\n")

    # Show ranked (non-spotlight)
    print("="*60)
    print(f"RANKED — {len(ranked)} STORIES (all others, sorted by score)")
    print("="*60)
    print("Top 20 ranked stories:\n")
    for i, event in enumerate(ranked_sorted[:20], 1):
        print(f"{i:2d}. [{event['score']:3d}] [{event['bucket']:20s}] {event['actor1'][:35]:35} | {event['boosts'][:2]}")

    if len(ranked) > 20:
        print(f"\n... and {len(ranked) - 20} more ranked stories\n")

    # Show bucket steal audit
    print("="*60)
    print("BUCKET STEAL AUDIT (stories matched by multiple buckets)")
    print("="*60)
    if bucket_steals:
        print(f"Found {len(bucket_steals)} stories that matched multiple buckets:\n")
        # Show top 10 steals by score
        top_steals = sorted(bucket_steals, key=lambda x: x['score'], reverse=True)[:10]
        for i, steal in enumerate(top_steals, 1):
            print(f"{i:2d}. [{steal['score']:3d}] {steal['actor1']:35} → {steal['assigned_to']:15} (also matched: {', '.join(steal['also_matched'])})")
        if len(bucket_steals) > 10:
            print(f"\n... and {len(bucket_steals) - 10} more multi-bucket matches\n")
    else:
        print("No multi-bucket matches found\n")

    # Write to BigQuery
    print("="*60)
    print("WRITING TO BIGQUERY")
    print("="*60)

    # Generate run ID for this scoring run
    run_id = str(uuid.uuid4())
    print(f"Run ID: {run_id}\n")

    # 1. Write all scored events
    print("Writing scored events...")
    scored_rows = [prepare_event_row(event, run_id) for event in results]
    write_to_bigquery(client, 'pointluna-493214.sandbox.scored_events', scored_rows)

    # 2. Write spotlight stories
    print("\nWriting spotlight stories...")
    spotlight_rows = []
    for event in selected:
        row = prepare_event_row(event, run_id)
        row['tier'] = 'spotlight'
        row['promoted_from_ranked'] = event.get('promoted_from_ranked', False)
        row['selection_reason'] = 'qualified' if not event.get('promoted_from_ranked') else 'promoted_minimum'
        row['selected_at'] = datetime.utcnow().isoformat()
        spotlight_rows.append(row)

    write_to_bigquery(client, 'pointluna-493214.sandbox.spotlight_stories', spotlight_rows)

    # 3. Write ranked stories
    print("\nWriting ranked stories...")
    ranked_rows = []
    for rank, event in enumerate(ranked_sorted, 1):
        row = prepare_event_row(event, run_id)
        row['tier'] = 'ranked'
        row['rank_position'] = rank
        row['ranked_at'] = datetime.utcnow().isoformat()
        ranked_rows.append(row)

    write_to_bigquery(client, 'pointluna-493214.sandbox.ranked_stories', ranked_rows)

    # 4. Write bucket selection log
    print("\nWriting bucket selection log...")
    log_rows = []
    for log in selection_log:
        log_rows.append({
            'run_id': run_id,
            'bucket': log['bucket'],
            'selected_count': log['selected'],
            'top_score': log.get('top_score', 0),
            'reason': log['reason'],
            'logged_at': datetime.utcnow().isoformat(),
            'pipeline_version': 'bucketed_v2'
        })

    write_to_bigquery(client, 'pointluna-493214.sandbox.bucket_selection_log', log_rows)

    # 5. Write bucket steals
    if bucket_steals:
        print("\nWriting bucket steal audit...")
        steal_rows = []
        for steal in bucket_steals:
            steal_rows.append({
                'run_id': run_id,
                'event_id': steal['event_id'],
                'actor1': steal['actor1'],
                'assigned_to': steal['assigned_to'],
                'also_matched': steal['also_matched'],
                'score': steal['score'],
                'logged_at': datetime.utcnow().isoformat(),
                'pipeline_version': 'bucketed_v2'
            })

        write_to_bigquery(client, 'pointluna-493214.sandbox.bucket_steals', steal_rows)

    print("\n" + "="*60)
    print("✓ All data written to BigQuery")
    print(f"✓ Run ID: {run_id}")
    print(f"✓ Spotlight: {len(selected)} stories")
    print(f"✓ Ranked: {len(ranked)} stories")
    print(f"✓ Total events scored: {len(results)}")
    print("="*60 + "\n")


if __name__ == "__main__":
    main()
