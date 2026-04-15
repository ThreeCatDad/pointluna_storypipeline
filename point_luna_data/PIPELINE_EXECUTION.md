# Point Luna Pipeline — Complete Execution Guide

**New persistent story tracking architecture with LLM clustering**

This guide shows you how to run the complete pipeline from GDELT ingestion to persistent story tracking with outlet-level coverage analysis.

---

## Quick Start (First Time Setup)

### 1. Authenticate with Google Cloud

```bash
# Set your project ID
export GOOGLE_CLOUD_PROJECT=pointluna-493214

# Authenticate (opens browser)
gcloud auth application-default login
```

### 2. Set Anthropic API Key

```bash
# Required for LLM clustering (Claude 3.5 Haiku)
export ANTHROPIC_API_KEY="sk-ant-..."
```

### 3. Create BigQuery Tables

```bash
# Create preprocessed tables (events, mentions, articles)
bq query --use_legacy_sql=false < sql/setup/01_create_preprocessed_tables.sql

# Create scoring tables (scored_events)
bq query --use_legacy_sql=false < sql/setup/02_create_scored_events.sql

# Create source registry
bq query --use_legacy_sql=false < sql/setup/03_create_source_registry.sql

# Create persistent story tracking tables
bq query --use_legacy_sql=false < sql/setup/06_persistent_stories_tables.sql

# Verify tables exist
bq ls --project_id=pointluna-493214 sandbox
```

You should see:
```
                  tableId                     Type
 -------------------------------------------- -------
  preprocessed_events                         TABLE
  preprocessed_mentions                       TABLE
  preprocessed_articles                       TABLE
  scored_events                               TABLE
  source_registry                             TABLE
  persistent_stories                          TABLE
  story_outlet_coverage                       TABLE
  story_daily_updates                         TABLE
```

### 4. Sync Whitelisted Outlets

```bash
# Load 74 curated sources into source_registry
python scripts/utils/sync_sources_to_bigquery.py
```

---

## Daily Pipeline Run

**Run daily to track persistent stories with outlet coverage**

### Step 1: Ingest GDELT Data (7-day rolling window)

```bash
# Pull last 7 days of GDELT data, filter to whitelisted sources, US-focused conflict events
# Writes to: preprocessed_events, preprocessed_mentions, preprocessed_articles
# Cost: ~$0.01 per run (scans 700 MB from GDELT public dataset)

bq query --use_legacy_sql=false < sql/01_ingest_gdelt_to_preprocessed.sql
```

**What this does:**
- Queries GDELT public tables (events, mentions, GKG)
- Filters to whitelisted outlets only (74 sources: CNN, Fox, BBC, etc.)
- Filters to US-focused + conflict events only
- Counts only whitelisted mentions (excludes aggregators like iHeart)
- Requires minimum 2 whitelisted outlets per event
- Maintains 7-day rolling window for story continuity

**Output:** ~1,200 events (93% reduction from raw GDELT)

**Example verification:**
```bash
# Check event count by date
bq query --use_legacy_sql=false "
SELECT event_date, COUNT(*) as event_count
FROM \`pointluna-493214.sandbox.preprocessed_events\`
WHERE DATE(ingested_at) = CURRENT_DATE()
GROUP BY event_date
ORDER BY event_date DESC;
"
```

### Step 2: Cluster Events into Persistent Stories

```bash
# Use Claude 3.5 Haiku to cluster events into persistent stories
# Tracks which outlets are covering which stories
# Writes to: persistent_stories, story_outlet_coverage, story_daily_updates
# Cost: ~$0.05 per run (LLM clustering)

python scripts/02_cluster_stories.py
```

**What this does:**
- Loads last 7 days of events with all outlet mentions
- Loads existing active stories (emerging, developing) from last 14 days
- Uses Claude 3.5 Haiku to cluster events into stories (batches of 50)
- Maps new events to existing stories or creates new stories
- Tracks story lifecycle: emerging → developing → cooling → dormant
- Builds outlet-level coverage tracking per story
- Tracks tone, recency flags, article URLs per (story, outlet) pair

**Output:**
```
==================================================================
POINT LUNA — STORY CLUSTERING & OUTLET TRACKING
==================================================================

📥 Loading events and mentions...
  ✓ Loaded 1,178 events from last 7 days

📚 Loading existing stories...
  ✓ Loaded 45 active stories

🤖 Clustering events into stories...
  Processed batch 1/24
  Processed batch 2/24
  ...
  ✓ Mapped 1,178 events
  ✓ Created 12 new stories

💾 Updating persistent stories...
  ✓ Updated 57 stories

📰 Tracking outlet coverage...
  ✓ Tracked coverage for 342 (story, outlet) pairs

📊 Generating daily updates...

==================================================================
COVERAGE SUMMARY
==================================================================

📰 Iran-US tensions escalate over nuclear program
   Status: developing | Events: 87 | Mentions: 456
   US_LEFT         : 12 outlets, 89 articles (8 fresh)
   US_CENTER       :  9 outlets, 67 articles (6 fresh)
   US_RIGHT        : 11 outlets, 93 articles (9 fresh)
   WESTERN_INTL    :  7 outlets, 34 articles (3 fresh)
   STATE_MEDIA     :  2 outlets, 12 articles (1 fresh)

📰 Trump legal challenges continue
   Status: developing | Events: 63 | Mentions: 289
   US_LEFT         : 14 outlets, 102 articles (11 fresh)
   US_CENTER       :  8 outlets, 54 articles (5 fresh)
   US_RIGHT        :  9 outlets, 71 articles (8 fresh)
   ...

✅ Story clustering complete!
```

### Step 3: Score Events by Bucket

```bash
# Assign events to political buckets and score for relevance
# Writes to: scored_events
# Cost: Free (no external APIs)

python scripts/01_score_events_bucketed.py
```

**What this does:**
- Reads from BigQuery preprocessed tables
- Assigns events to buckets (Iran, Trump, Gaza/Israel, etc.)
- Scores events 0-100 (volume + conflict + tone + divergence)
- Writes to scored_events for frontend consumption

**Output:**
- Spotlight stories: Top stories per bucket
- Background stories: Lower-priority events

---

## Query Examples

### View Developing Stories

```bash
bq query --use_legacy_sql=false "
SELECT
  story_title,
  status,
  first_seen,
  last_update,
  total_events,
  total_mentions
FROM \`pointluna-493214.sandbox.persistent_stories\`
WHERE status IN ('emerging', 'developing')
ORDER BY last_update DESC, total_mentions DESC
LIMIT 20;
"
```

### Find Stories with Divergent Coverage

```sql
-- Stories with big gap between left/right coverage
WITH story_coverage AS (
  SELECT
    s.story_id,
    s.story_title,
    SUM(CASE WHEN c.media_bucket = 'US_LEFT' THEN c.article_count ELSE 0 END) as left_coverage,
    SUM(CASE WHEN c.media_bucket = 'US_RIGHT' THEN c.article_count ELSE 0 END) as right_coverage
  FROM `pointluna-493214.sandbox.persistent_stories` s
  LEFT JOIN `pointluna-493214.sandbox.story_outlet_coverage` c ON s.story_id = c.story_id
  WHERE s.status IN ('emerging', 'developing')
  GROUP BY 1, 2
)
SELECT
  story_title,
  left_coverage,
  right_coverage,
  ABS(left_coverage - right_coverage) as coverage_gap
FROM story_coverage
WHERE left_coverage + right_coverage >= 20
ORDER BY coverage_gap DESC
LIMIT 10;
```

### Track CNN vs Fox Coverage

```bash
bq query --use_legacy_sql=false "
-- Stories Fox is covering that CNN isn't
WITH fox_stories AS (
  SELECT DISTINCT story_id
  FROM \`pointluna-493214.sandbox.story_outlet_coverage\`
  WHERE outlet_domain = 'foxnews.com'
    AND has_coverage_last_48h = TRUE
),
cnn_stories AS (
  SELECT DISTINCT story_id
  FROM \`pointluna-493214.sandbox.story_outlet_coverage\`
  WHERE outlet_domain = 'cnn.com'
    AND has_coverage_last_48h = TRUE
)
SELECT
  s.story_title,
  s.total_mentions,
  s.last_update
FROM \`pointluna-493214.sandbox.persistent_stories\` s
WHERE s.story_id IN (SELECT story_id FROM fox_stories)
  AND s.story_id NOT IN (SELECT story_id FROM cnn_stories)
ORDER BY s.total_mentions DESC
LIMIT 10;
"
```

### View Outlet Coverage for a Story

```sql
-- See which outlets are covering a specific story
SELECT
  c.outlet_name,
  c.media_bucket,
  c.first_covered,
  c.last_covered,
  c.article_count,
  c.avg_tone,
  c.has_coverage_last_24h
FROM `pointluna-493214.sandbox.story_outlet_coverage` c
JOIN `pointluna-493214.sandbox.persistent_stories` s ON c.story_id = s.story_id
WHERE s.story_title LIKE '%Iran%'
ORDER BY c.article_count DESC;
```

### Daily Story Updates

```bash
bq query --use_legacy_sql=false "
-- See daily changes to stories
SELECT
  update_date,
  COUNT(DISTINCT story_id) as active_stories,
  SUM(new_events_count) as new_events,
  SUM(new_mentions_count) as new_mentions,
  SUM(us_left_coverage) as left_articles,
  SUM(us_right_coverage) as right_articles
FROM \`pointluna-493214.sandbox.story_daily_updates\`
WHERE update_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)
GROUP BY 1
ORDER BY 1 DESC;
"
```

---

## Data Flow Summary

```
┌─────────────────────────────────────────────────────────────────┐
│                    GDELT Public Dataset                         │
│              (400M+ events, 100+ million mentions)              │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             │ sql/01_ingest_gdelt_to_preprocessed.sql
                             │ 7-day rolling window
                             │ Filter: US-focused, conflict only,
                             │         whitelisted outlets (74 sources)
                             │ Cost: ~$0.01/day
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Preprocessed Tables                        │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────┐  │
│  │ preprocessed_    │  │ preprocessed_    │  │ preprocessed_│  │
│  │ events           │  │ mentions         │  │ articles     │  │
│  │                  │  │                  │  │              │  │
│  │ - Deduplicated   │  │ - One per outlet │  │ - GKG themes │  │
│  │ - 2+ mentions    │  │ - Article URLs   │  │ - Entities   │  │
│  │ - ~1,200 events  │  │ - Tone scores    │  │ - Quotations │  │
│  └──────────────────┘  └──────────────────┘  └──────────────┘  │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             │ scripts/02_cluster_stories.py
                             │ Claude 3.5 Haiku LLM clustering
                             │ Batches of 50 events
                             │ Cost: ~$0.05/day
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Persistent Story Tracking                     │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────┐  │
│  │ persistent_      │  │ story_outlet_    │  │ story_daily_ │  │
│  │ stories          │  │ coverage         │  │ updates      │  │
│  │                  │  │                  │  │              │  │
│  │ - Story ID       │  │ - Per-outlet     │  │ - Daily audit│  │
│  │ - Lifecycle      │  │   coverage       │  │   trail      │  │
│  │ - Aggregates     │  │ - Tone tracking  │  │ - New outlets│  │
│  │ - 45-60 stories  │  │ - Recency flags  │  │ - Coverage   │  │
│  └──────────────────┘  └──────────────────┘  └──────────────┘  │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             │ scripts/01_score_events_bucketed.py
                             │ Bucket assignment + scoring
                             │ Cost: Free
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                         Scored Events                           │
│                   (Spotlight / Background)                      │
└─────────────────────────────────────────────────────────────────┘
```

---

## Story Lifecycle

Stories transition through states based on recency of coverage:

| Status | Condition | Description |
|--------|-----------|-------------|
| **emerging** | First 2 days | New story, gaining traction |
| **developing** | Active in last 2 days | Ongoing coverage, stay in Spotlight |
| **cooling** | Last coverage 3-5 days ago | Coverage declining |
| **dormant** | No coverage 5+ days | Archived, no longer tracked |

**Key benefit:** Iran conflict stays in Spotlight as long as there's fresh coverage (developing status), automatically transitions to cooling/dormant when coverage stops.

---

## Cost Breakdown

**Daily run:**

| Component | Cost per Run | Monthly Cost |
|-----------|--------------|--------------|
| GDELT Ingestion (BigQuery) | $0.01 | $0.30 |
| LLM Clustering (Claude 3.5 Haiku) | $0.05 | $1.50 |
| Event Scoring (local) | Free | Free |
| BigQuery Storage (5 GB) | - | $0.10 |
| **Total** | **$0.06/day** | **~$2/month** |

### LLM Cost Details

- **Model**: Claude 3.5 Haiku ($0.25/M input tokens, $1.25/M output tokens)
- **Daily volume**: ~1,200 events, batched in 50-event chunks = 24 API calls
- **Tokens per call**: ~2,000 input, ~500 output
- **Daily cost**: 24 calls × $0.0015/call ≈ $0.04/day
- **Monthly**: $0.04 × 30 ≈ $1.50

**Annual total:** ~$24/year

---

## How LLM Clustering Works

### 1. Load Context
- Fetch existing active stories (emerging, developing) from last 14 days
- Load new events (last 7 days) with all outlet mentions

### 2. Batch Processing
- Process events in batches of 50 to minimize API calls
- Show LLM both existing stories and new events

### 3. LLM Prompt Example

```
EXISTING ACTIVE STORIES (45 stories):
- [abc123...] Iran-US tensions escalate (last update: 2026-04-15, 87 events)
- [def456...] Trump legal challenges (last update: 2026-04-14, 63 events)

NEW EVENTS TO CLASSIFY (50 events):
- [1234567] Iran vs United States in Tehran (2026-04-15, 12 mentions)
- [1234568] Donald Trump vs Federal Court in New York (2026-04-15, 8 mentions)

TASK: For each event, determine which story it belongs to.
Return ONLY valid JSON:
{
  "mappings": {
    "1234567": {
      "story_id": "abc123...",
      "confidence": 0.95,
      "reason": "Same Iran-US conflict"
    },
    "1234568": {
      "story_id": "def456...",
      "confidence": 0.88,
      "reason": "Trump legal issues continue"
    }
  }
}
```

### 4. Update Stories
- Aggregate events into story metrics (total_events, total_mentions)
- Calculate story status based on recency
- Update outlet coverage tracking

---

## Troubleshooting

### Error: "RefreshError: Reauthentication is needed"

```bash
# Re-authenticate
gcloud auth application-default login
```

### Error: "Table not found: persistent_stories"

```bash
# Create persistent story tables
bq query --use_legacy_sql=false < sql/setup/06_persistent_stories_tables.sql
```

### Error: "No rows found in preprocessed tables"

```bash
# Run GDELT ingestion first
bq query --use_legacy_sql=false < sql/01_ingest_gdelt_to_preprocessed.sql
```

### Error: "ANTHROPIC_API_KEY not set"

```bash
# Set API key
export ANTHROPIC_API_KEY="sk-ant-..."
```

### LLM clustering creates too many new stories

**Cause:** LLM is being too conservative

**Fix:** Edit `scripts/02_cluster_stories.py` (line 143-169) to add more aggressive clustering instructions:
```python
prompt = f"""...
RULES:
1. Match to existing story if same topic/actors (even if days apart)
2. Create NEW story ONLY if COMPLETELY distinct topic
3. Iran events about nuclear program = ONE story (not separate)
4. Trump legal issues = ONE story (not separate per case)
...
```

### No events after ingestion

**Check GDELT has data:**
```bash
bq query --use_legacy_sql=false "
SELECT COUNT(*) as event_count
FROM \`gdelt-bq.gdeltv2.events_partitioned\`
WHERE _PARTITIONTIME >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
"
```

**Check whitelisted outlets:**
```bash
bq query --use_legacy_sql=false "
SELECT domain, active
FROM \`pointluna-493214.sandbox.source_registry\`
WHERE active = TRUE
"
```

---

## Next Steps

1. ✅ **Built:** GDELT ingestion with 7-day rolling window
2. ✅ **Built:** LLM clustering with persistent story tracking
3. ✅ **Built:** Outlet-level coverage tracking per story
4. ⏳ **Next:** Build story synthesis (LLM-generated headlines, summaries)
5. ⏳ **Then:** Build review agent (AI + human approval)
6. ⏳ **Finally:** Frontend integration (display stories with outlet breakdowns)

---

## Additional Resources

- **README.md**: Full project documentation
- **sql/setup/**: Table creation scripts
- **config/sources/**: Whitelisted outlet configuration
- **GDELT Documentation**: https://www.gdeltproject.org/data.html
- **Claude 3.5 Haiku Pricing**: https://www.anthropic.com/pricing
