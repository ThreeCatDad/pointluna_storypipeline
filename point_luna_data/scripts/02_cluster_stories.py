#!/usr/bin/env python3
"""
Point Luna — Story Clustering & Outlet Coverage Tracking

Clusters GDELT events into persistent stories using LLM and tracks
which outlets are covering which stories over time.

Usage:
    python scripts/02_cluster_stories.py

Cost: ~$0.05 per run (Haiku LLM calls)
"""

import json
import uuid
from datetime import datetime, timedelta, date
from google.cloud import bigquery
import anthropic
import pandas as pd
import os

PROJECT_ID = "pointluna-493214"
DATASET = "sandbox"

# Initialize clients
client = bigquery.Client(project=PROJECT_ID)
claude = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))


def main():
    print("="*70)
    print("POINT LUNA — STORY CLUSTERING & OUTLET TRACKING")
    print("="*70)

    # 1. Load last 7 days of events with their mentions
    print("\n📥 Loading events and mentions...")
    events_df = load_events_with_mentions()
    print(f"  ✓ Loaded {len(events_df):,} events from last 7 days")

    # 2. Load existing persistent stories
    print("\n📚 Loading existing stories...")
    existing_stories = load_existing_stories()
    print(f"  ✓ Loaded {len(existing_stories):,} active stories")

    # 3. LLM clustering in batches
    print("\n🤖 Clustering events into stories...")
    story_mappings, new_stories = cluster_events_to_stories(events_df, existing_stories)
    print(f"  ✓ Mapped {len(story_mappings):,} events")
    print(f"  ✓ Created {len(new_stories):,} new stories")

    # 4. Update persistent_stories table
    print("\n💾 Updating persistent stories...")
    updated_stories = update_persistent_stories(events_df, story_mappings, new_stories, existing_stories)
    print(f"  ✓ Updated {len(updated_stories):,} stories")

    # 5. Build outlet coverage tracking
    print("\n📰 Tracking outlet coverage...")
    coverage_data = build_outlet_coverage(events_df, story_mappings)
    write_outlet_coverage(coverage_data)
    print(f"  ✓ Tracked coverage for {len(coverage_data):,} (story, outlet) pairs")

    # 6. Generate daily update log
    print("\n📊 Generating daily updates...")
    write_daily_updates(updated_stories, coverage_data)

    # 7. Print summary
    print("\n" + "="*70)
    print("COVERAGE SUMMARY")
    print("="*70)
    print_coverage_summary(updated_stories, coverage_data)

    print("\n✅ Story clustering complete!")


def load_events_with_mentions():
    """Load last 7 days of events with all their mentions"""
    query = f"""
    SELECT
      e.event_id,
      e.event_date,
      e.actor1_name,
      e.actor2_name,
      e.action_geo_fullname,
      e.num_mentions,
      e.source_url,

      -- Get all mentions (which outlets covered this event)
      ARRAY_AGG(STRUCT(
        m.outlet_domain,
        m.outlet_name,
        m.outlet_bucket,
        m.article_url,
        m.mention_date,
        m.article_tone
      )) as mentions

    FROM \`{PROJECT_ID}.{DATASET}.preprocessed_events\` e
    LEFT JOIN \`{PROJECT_ID}.{DATASET}.preprocessed_mentions\` m
      ON e.event_id = m.event_id
    WHERE e.event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
    GROUP BY 1,2,3,4,5,6,7
    ORDER BY e.event_date DESC, e.num_mentions DESC
    """

    return client.query(query).to_dataframe()


def load_existing_stories():
    """Load active persistent stories"""
    query = f"""
    SELECT *
    FROM \`{PROJECT_ID}.{DATASET}.persistent_stories\`
    WHERE status IN ('emerging', 'developing')
      AND last_update >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)
    ORDER BY last_update DESC, total_mentions DESC
    """

    try:
        return client.query(query).to_dataframe()
    except Exception as e:
        print(f"  ℹ️  No existing stories found (this is normal on first run)")
        return pd.DataFrame()


def cluster_events_to_stories(events_df, existing_stories):
    """Use LLM to cluster events into stories"""
    story_mappings = {}  # event_id -> story_data
    new_stories = []
    batch_size = 50

    total_batches = (len(events_df) + batch_size - 1) // batch_size

    for i in range(0, len(events_df), batch_size):
        batch = events_df[i:i+batch_size]
        batch_num = i // batch_size + 1

        # Format existing stories for LLM
        existing_stories_text = format_existing_stories_for_llm(existing_stories)

        # Format events for LLM
        events_text = format_events_for_llm(batch)

        prompt = f"""You are clustering news events into persistent stories for a news aggregator.

EXISTING ACTIVE STORIES ({len(existing_stories)} stories):
{existing_stories_text}

NEW EVENTS TO CLASSIFY ({len(batch)} events):
{events_text}

TASK: For each event, determine which story it belongs to.

RULES:
1. Match to existing story if same topic/actors (even if days apart)
2. Create NEW story if distinct topic
3. Iran events about different sub-topics CAN be separate stories
4. Use story_id from existing stories, or "NEW" for new stories

Return ONLY valid JSON (no markdown):
{{
  "mappings": {{
    "event_123": {{
      "story_id": "existing-uuid-here" OR "NEW",
      "story_title": "Brief title (required if NEW, optional otherwise)",
      "confidence": 0.0-1.0,
      "reason": "Brief explanation"
    }}
  }}
}}"""

        try:
            response = claude.messages.create(
                model="claude-3-5-haiku-20241022",
                max_tokens=3000,
                messages=[{"role": "user", "content": prompt}]
            )

            # Parse LLM response
            response_text = response.content[0].text.strip()
            # Remove markdown code blocks if present
            if response_text.startswith("```"):
                response_text = response_text.split("\n", 1)[1]
                response_text = response_text.rsplit("```", 1)[0]

            result = json.loads(response_text)
            mappings = result.get("mappings", {})

            # Process mappings
            for event_id_str, mapping_data in mappings.items():
                story_id = mapping_data["story_id"]

                # Generate new story_id if NEW
                if story_id == "NEW":
                    story_id = str(uuid.uuid4())
                    new_stories.append({
                        "story_id": story_id,
                        "story_title": mapping_data.get("story_title", "Untitled Story"),
                        "first_seen": datetime.now().date()
                    })

                story_mappings[event_id_str] = {
                    "story_id": story_id,
                    "confidence": mapping_data.get("confidence", 0.8)
                }

            print(f"  Processed batch {batch_num}/{total_batches}")

        except Exception as e:
            print(f"  ⚠️  Error processing batch {batch_num}: {e}")
            # Fallback: create individual stories for this batch
            for _, event in batch.iterrows():
                story_id = str(uuid.uuid4())
                story_mappings[str(event['event_id'])] = {"story_id": story_id, "confidence": 0.5}
                new_stories.append({
                    "story_id": story_id,
                    "story_title": f"{event['actor1_name']} - {event['actor2_name']}",
                    "first_seen": event['event_date']
                })

    return story_mappings, new_stories


def format_existing_stories_for_llm(stories_df):
    """Format existing stories for LLM prompt"""
    if len(stories_df) == 0:
        return "No existing stories (first run)"

    lines = []
    for _, story in stories_df.head(20).iterrows():  # Top 20 most active
        lines.append(f"- [{story['story_id'][:8]}...] {story['story_title']} (last update: {story['last_update']}, {story['total_events']} events)")

    return "\n".join(lines)


def format_events_for_llm(events_df):
    """Format events for LLM prompt"""
    lines = []
    for _, event in events_df.iterrows():
        actor1 = event['actor1_name'] if pd.notna(event['actor1_name']) else 'Unknown'
        actor2 = event['actor2_name'] if pd.notna(event['actor2_name']) else ''
        location = event['action_geo_fullname'] if pd.notna(event['action_geo_fullname']) else ''

        event_desc = f"{actor1}"
        if actor2:
            event_desc += f" vs {actor2}"
        if location:
            event_desc += f" in {location}"

        lines.append(f"- [{event['event_id']}] {event_desc} ({event['event_date']}, {event['num_mentions']} mentions)")

    return "\n".join(lines)


def update_persistent_stories(events_df, story_mappings, new_stories, existing_stories):
    """Aggregate events by story and update persistent_stories table"""
    # Build story aggregates
    story_data = {}

    # Initialize with existing stories
    for _, story in existing_stories.iterrows():
        story_data[story['story_id']] = story.to_dict()

    # Initialize new stories
    for new_story in new_stories:
        story_data[new_story['story_id']] = {
            **new_story,
            'status': 'emerging',
            'total_events': 0,
            'total_mentions': 0,
            'days_active': 0,
            'key_actors': [],
            'themes': []
        }

    # Aggregate events into stories
    for _, event in events_df.iterrows():
        event_id_str = str(event['event_id'])
        if event_id_str not in story_mappings:
            continue

        story_id = story_mappings[event_id_str]['story_id']
        if story_id not in story_data:
            continue

        story_data[story_id]['total_events'] = story_data[story_id].get('total_events', 0) + 1
        story_data[story_id]['total_mentions'] = story_data[story_id].get('total_mentions', 0) + event['num_mentions']
        story_data[story_id]['last_update'] = max(
            story_data[story_id].get('last_update', event['event_date']),
            event['event_date']
        )

    # Determine story status based on activity
    for story_id, story in story_data.items():
        last_update = story.get('last_update')
        if isinstance(last_update, str):
            last_update = datetime.strptime(last_update, '%Y-%m-%d').date()

        days_since_update = (datetime.now().date() - last_update).days if last_update else 999

        if days_since_update <= 2:
            story['status'] = 'developing'
        elif days_since_update <= 5:
            story['status'] = 'cooling'
        else:
            story['status'] = 'dormant'

    # Write to BigQuery
    rows = []
    for story_id, story in story_data.items():
        rows.append({
            'story_id': story_id,
            'story_title': story.get('story_title', 'Untitled'),
            'story_summary': story.get('story_summary', ''),
            'bucket': story.get('bucket', 'wildcard'),
            'first_seen': story.get('first_seen'),
            'last_update': story.get('last_update', datetime.now().date()),
            'status': story.get('status', 'emerging'),
            'total_events': story.get('total_events', 0),
            'total_mentions': story.get('total_mentions', 0),
            'days_active': story.get('days_active', 0),
            'key_actors': story.get('key_actors', []),
            'themes': story.get('themes', []),
            'updated_at': datetime.now()
        })

    if rows:
        table_id = f"{PROJECT_ID}.{DATASET}.persistent_stories"
        errors = client.insert_rows_json(table_id, rows)
        if errors:
            print(f"  ⚠️  Errors inserting stories: {errors[:3]}")

    return story_data


def build_outlet_coverage(events_df, story_mappings):
    """Build outlet coverage tracking data"""
    coverage = {}  # (story_id, outlet_domain) -> metrics

    for _, event in events_df.iterrows():
        event_id_str = str(event['event_id'])
        if event_id_str not in story_mappings:
            continue

        story_id = story_mappings[event_id_str]['story_id']

        # Process each mention
        for mention in event['mentions']:
            if not mention or not mention.get('outlet_domain'):
                continue

            key = (story_id, mention['outlet_domain'])

            if key not in coverage:
                coverage[key] = {
                    'story_id': story_id,
                    'outlet_domain': mention['outlet_domain'],
                    'outlet_name': mention.get('outlet_name', ''),
                    'media_bucket': mention.get('outlet_bucket', ''),
                    'first_covered': mention['mention_date'],
                    'last_covered': mention['mention_date'],
                    'article_urls': [],
                    'tones': [],
                }

            coverage[key]['article_urls'].append(mention['article_url'])
            if pd.notna(mention.get('article_tone')):
                coverage[key]['tones'].append(mention['article_tone'])
            coverage[key]['last_covered'] = max(coverage[key]['last_covered'], mention['mention_date'])

    # Calculate derived metrics
    for key, data in coverage.items():
        data['article_count'] = len(set(data['article_urls']))  # Dedupe URLs
        data['avg_tone'] = sum(data['tones']) / len(data['tones']) if data['tones'] else 0.0

        if isinstance(data['last_covered'], str):
            last_covered = datetime.strptime(data['last_covered'], '%Y-%m-%d').date()
        else:
            last_covered = data['last_covered']

        days_since = (datetime.now().date() - last_covered).days
        data['has_coverage_last_24h'] = days_since < 1
        data['has_coverage_last_48h'] = days_since < 2

        # Only keep first 100 URLs to avoid hitting BigQuery limits
        data['article_urls'] = list(set(data['article_urls']))[:100]

    return coverage


def write_outlet_coverage(coverage_data):
    """Write outlet coverage to BigQuery"""
    rows = [
        {
            'story_id': data['story_id'],
            'outlet_domain': data['outlet_domain'],
            'outlet_name': data['outlet_name'],
            'media_bucket': data['media_bucket'],
            'first_covered': data['first_covered'],
            'last_covered': data['last_covered'],
            'article_count': data['article_count'],
            'article_urls': data['article_urls'],
            'avg_tone': data['avg_tone'],
            'tone_trend': 'stable',  # TODO: Calculate trend
            'has_coverage_last_24h': data['has_coverage_last_24h'],
            'has_coverage_last_48h': data['has_coverage_last_48h'],
            'updated_at': datetime.now()
        }
        for data in coverage_data.values()
    ]

    if rows:
        table_id = f"{PROJECT_ID}.{DATASET}.story_outlet_coverage"
        errors = client.insert_rows_json(table_id, rows)
        if errors:
            print(f"  ⚠️  Errors inserting coverage: {errors[:3]}")


def write_daily_updates(updated_stories, coverage_data):
    """Write daily story updates to BigQuery"""
    # TODO: Implement daily update tracking
    pass


def print_coverage_summary(updated_stories, coverage_data):
    """Print coverage summary by story"""
    # Group coverage by story
    by_story = {}
    for (story_id, outlet), data in coverage_data.items():
        if story_id not in by_story:
            by_story[story_id] = []
        by_story[story_id].append(data)

    # Show top 10 stories
    top_stories = sorted(
        [(sid, data) for sid, data in updated_stories.items()],
        key=lambda x: x[1].get('total_mentions', 0),
        reverse=True
    )[:10]

    for story_id, story_data in top_stories:
        print(f"\n📰 {story_data.get('story_title', 'Untitled')}")
        print(f"   Status: {story_data.get('status', 'unknown')} | Events: {story_data.get('total_events', 0)} | Mentions: {story_data.get('total_mentions', 0)}")

        outlets = by_story.get(story_id, [])
        if not outlets:
            print("   No outlet coverage tracked")
            continue

        # Group by media bucket
        by_bucket = {}
        for outlet in outlets:
            bucket = outlet['media_bucket'] or 'unknown'
            if bucket not in by_bucket:
                by_bucket[bucket] = []
            by_bucket[bucket].append(outlet)

        for bucket in ['US_LEFT', 'US_CENTER', 'US_RIGHT', 'WESTERN_INTL', 'STATE_MEDIA']:
            if bucket in by_bucket:
                outlets_in_bucket = by_bucket[bucket]
                fresh = sum(1 for o in outlets_in_bucket if o['has_coverage_last_24h'])
                total_articles = sum(o['article_count'] for o in outlets_in_bucket)
                print(f"   {bucket:15} : {len(outlets_in_bucket):2} outlets, {total_articles:3} articles ({fresh} fresh)")


if __name__ == "__main__":
    main()
