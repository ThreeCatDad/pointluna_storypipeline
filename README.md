# Point Luna — News Intelligence Platform

**Persistent story tracking with outlet-level coverage analysis**

Point Luna ingests conflict-focused news events from GDELT, clusters them into persistent stories using LLM, and tracks which outlets are covering which stories over time. This enables analysis of media coverage patterns, bias detection, and story lifecycle monitoring.

---

## 🎯 What This Does

1. **Ingests GDELT events** (last 7 days, US-focused conflict events only)
2. **Filters to whitelisted outlets** (74 curated sources: CNN, Fox, BBC, etc.)
3. **Clusters events into persistent stories** using Claude 3.5 Haiku LLM
4. **Tracks outlet-level coverage** per story (which outlets cover what, when, and how)
5. **Categorizes stories by political bucket** (Iran, Trump, Gaza/Israel, etc.)
6. **Scores stories for relevance** (Spotlight, Wildcard, Background)

### Key Features

- **Story continuity**: Iran conflict stays in Spotlight as long as fresh coverage exists
- **Outlet tracking**: See which outlets (CNN, Fox, BBC) are covering which stories
- **Tone analysis**: Track how outlet sentiment changes over time per story
- **Deduplication**: 93% reduction in duplicate events (15,572 → 1,178 events)
- **Cost-efficient**: ~$2/month in LLM costs for clustering

---

## 📊 Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         GDELT Public Dataset                     │
│                  (400M+ events, 100+ million mentions)           │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             │ SQL Ingestion (7-day rolling window)
                             │ Filters: US-focused, conflict only,
                             │         whitelisted outlets (74 sources)
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Preprocessed Tables                         │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────┐ │
│  │ preprocessed_    │  │ preprocessed_    │  │ preprocessed_ │ │
│  │ events           │  │ mentions         │  │ articles      │ │
│  │                  │  │                  │  │               │ │
│  │ - Deduplicated   │  │ - One per outlet │  │ - GKG themes  │ │
│  │ - 2+ mentions    │  │ - Article URLs   │  │ - Entities    │ │
│  │ - Conflict only  │  │ - Tone scores    │  │ - Quotations  │ │
│  └──────────────────┘  └──────────────────┘  └───────────────┘ │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             │ LLM Clustering (Claude 3.5 Haiku)
                             │ Batches of 50 events, maps to stories
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Persistent Story Tracking                   │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────┐ │
│  │ persistent_      │  │ story_outlet_    │  │ story_daily_  │ │
│  │ stories          │  │ coverage         │  │ updates       │ │
│  │                  │  │                  │  │               │ │
│  │ - Story ID       │  │ - Per-outlet     │  │ - Daily audit │ │
│  │ - Lifecycle      │  │   coverage       │  │   trail       │ │
│  │ - Aggregates     │  │ - Tone tracking  │  │ - New outlets │ │
│  └──────────────────┘  │ - Recency flags  │  │ - Coverage by │ │
│                        └──────────────────┘  │   bucket      │ │
│                                              └───────────────┘ │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             │ Bucketed Scoring (Iran, Trump, etc.)
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Scored Events                             │
│                   (Spotlight / Wildcard / Background)            │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🗄️ Database Schema

### Core Tables

#### `preprocessed_events`
Filtered GDELT events (US-focused, conflict only, 2+ whitelisted mentions)
```sql
event_id              STRING    -- GDELT event ID
event_date            DATE      -- When event occurred
actor1_name           STRING    -- Primary actor (e.g., "Iran")
actor2_name           STRING    -- Secondary actor (e.g., "United States")
action_geo_fullname   STRING    -- Location (e.g., "Tehran, Iran")
num_mentions          INT64     -- Count of whitelisted outlet mentions
avg_tone              FLOAT64   -- GDELT tone score (-100 to +100)
```

#### `preprocessed_mentions`
Article mentions from whitelisted outlets
```sql
event_id          STRING    -- Links to preprocessed_events
article_url       STRING    -- Full article URL
outlet_domain     STRING    -- e.g., "cnn.com"
outlet_name       STRING    -- e.g., "CNN"
outlet_bucket     STRING    -- US_LEFT, US_CENTER, US_RIGHT, etc.
mention_date      DATE      -- When article was published
article_tone      FLOAT64   -- Tone of this specific article
```

#### `persistent_stories`
Master story tracking with lifecycle
```sql
story_id          STRING    -- UUID for the story
story_title       STRING    -- "Iran-US tensions escalate"
story_summary     STRING    -- LLM-generated summary (2-3 sentences)
bucket            STRING    -- iran, trump, gaza_israel, etc.
first_seen        DATE      -- When story first emerged
last_update       DATE      -- Most recent event added
status            STRING    -- emerging, developing, cooling, dormant
total_events      INT64     -- How many GDELT events clustered
total_mentions    INT64     -- Sum of all num_mentions
key_actors        ARRAY     -- ["Iran", "United States"]
themes            ARRAY     -- ["military conflict", "diplomacy"]
```

#### `story_outlet_coverage`
Tracks which outlets cover which stories
```sql
story_id              STRING    -- Links to persistent_stories
outlet_domain         STRING    -- e.g., "foxnews.com"
outlet_name           STRING    -- e.g., "Fox News"
media_bucket          STRING    -- US_LEFT, US_CENTER, US_RIGHT
first_covered         DATE      -- When outlet first covered this story
last_covered          DATE      -- Most recent coverage
article_count         INT64     -- Total articles from this outlet
article_urls          ARRAY     -- All article URLs
avg_tone              FLOAT64   -- Average tone across all articles
tone_trend            STRING    -- getting_more_negative, stable, etc.
has_coverage_last_24h BOOL      -- Covered in last 24 hours?
has_coverage_last_48h BOOL      -- Covered in last 48 hours?
```

#### `story_daily_updates`
Audit trail of daily story changes
```sql
story_id               STRING    -- Links to persistent_stories
update_date            DATE      -- Date of update
new_events_count       INT64     -- New events added today
new_mentions_count     INT64     -- New mentions added today
new_outlets            ARRAY     -- Outlets that started covering today
us_left_coverage       INT64     -- Article count from left-leaning outlets
us_center_coverage     INT64     -- Article count from center outlets
us_right_coverage      INT64     -- Article count from right-leaning outlets
western_intl_coverage  INT64     -- Article count from international outlets
state_media_coverage   INT64     -- Article count from state media
```

---

## 🚀 Setup

### Prerequisites

1. **Google Cloud Project** with BigQuery enabled
2. **GDELT Public Dataset** access (free, already public)
3. **Anthropic API key** for Claude 3.5 Haiku
4. **Python 3.9+** with dependencies

### Installation

```bash
# Clone repo
git clone <repo-url>
cd point_luna_data

# Install dependencies
pip install -r requirements.txt

# Configure Google Cloud
gcloud config set project pointluna-493214
gcloud auth application-default login

# Set Anthropic API key
export ANTHROPIC_API_KEY="sk-ant-..."

# Create BigQuery tables
bq query --use_legacy_sql=false < sql/setup/01_create_preprocessed_tables.sql
bq query --use_legacy_sql=false < sql/setup/02_create_scored_events.sql
bq query --use_legacy_sql=false < sql/setup/03_create_source_registry.sql
bq query --use_legacy_sql=false < sql/setup/06_persistent_stories_tables.sql

# Sync whitelisted outlets
python scripts/utils/sync_sources_to_bigquery.py
```

---

## 📅 Daily Pipeline Workflow

Run these scripts daily in order:

### 1. Ingest GDELT Data (7-day rolling window)
```bash
bq query --use_legacy_sql=false < sql/01_ingest_gdelt_to_preprocessed.sql
```

**What it does:**
- Loads last 7 days of GDELT events (US-focused, conflict only)
- Filters to whitelisted outlets only (74 sources)
- Counts only whitelisted mentions (excludes aggregators like iHeart)
- Requires minimum 2 whitelisted mentions per event
- Result: ~1,200 events per day (93% reduction from raw GDELT)

**Cost:** ~$0.01 per run (scans ~700 MB from GDELT)

### 2. Cluster Events into Persistent Stories
```bash
python scripts/02_cluster_stories.py
```

**What it does:**
- Loads last 7 days of events with all outlet mentions
- Uses Claude 3.5 Haiku to cluster events into stories
- Maps new events to existing stories or creates new stories
- Tracks story lifecycle (emerging → developing → cooling → dormant)
- Builds outlet-level coverage tracking per story
- Updates `persistent_stories`, `story_outlet_coverage`, `story_daily_updates`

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

**Cost:** ~$0.05 per run (LLM clustering)

### 3. Score Events by Bucket
```bash
python scripts/01_score_events_bucketed.py
```

**What it does:**
- Assigns events to political buckets (Iran, Trump, Gaza/Israel, etc.)
- Scores events as Spotlight (top stories), Wildcard (interesting), Background
- Outputs to `scored_events` table for frontend consumption

**Cost:** Free (no external APIs)

---

## 📈 Query Examples

### Find stories with divergent coverage by political lean

```sql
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
WHERE left_coverage + right_coverage >= 20  -- Significant coverage
ORDER BY coverage_gap DESC
LIMIT 10;
```

### Track how CNN's tone changes on a story over time

```sql
WITH cnn_coverage AS (
  SELECT
    s.story_title,
    c.last_covered,
    c.avg_tone,
    c.article_count
  FROM `pointluna-493214.sandbox.story_outlet_coverage` c
  JOIN `pointluna-493214.sandbox.persistent_stories` s ON c.story_id = s.story_id
  WHERE c.outlet_domain = 'cnn.com'
    AND c.article_count >= 5
  ORDER BY c.last_covered DESC
)
SELECT * FROM cnn_coverage LIMIT 20;
```

### Find stories Fox is covering that CNN isn't

```sql
WITH fox_stories AS (
  SELECT DISTINCT story_id
  FROM `pointluna-493214.sandbox.story_outlet_coverage`
  WHERE outlet_domain = 'foxnews.com'
    AND has_coverage_last_48h = TRUE
),
cnn_stories AS (
  SELECT DISTINCT story_id
  FROM `pointluna-493214.sandbox.story_outlet_coverage`
  WHERE outlet_domain = 'cnn.com'
    AND has_coverage_last_48h = TRUE
)
SELECT
  s.story_title,
  s.total_mentions,
  s.last_update
FROM `pointluna-493214.sandbox.persistent_stories` s
WHERE s.story_id IN (SELECT story_id FROM fox_stories)
  AND s.story_id NOT IN (SELECT story_id FROM cnn_stories)
ORDER BY s.total_mentions DESC
LIMIT 20;
```

### Show story lifecycle changes over time

```sql
SELECT
  u.update_date,
  COUNT(DISTINCT u.story_id) as active_stories,
  SUM(u.new_events_count) as new_events,
  SUM(u.new_mentions_count) as new_mentions,
  SUM(u.us_left_coverage) as left_articles,
  SUM(u.us_right_coverage) as right_articles
FROM `pointluna-493214.sandbox.story_daily_updates` u
WHERE u.update_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)
GROUP BY 1
ORDER BY 1 DESC;
```

### Find emerging stories with fresh coverage

```sql
SELECT
  s.story_title,
  s.first_seen,
  s.last_update,
  s.total_events,
  s.total_mentions,
  s.status,
  COUNT(DISTINCT c.outlet_domain) as outlet_count,
  SUM(CASE WHEN c.has_coverage_last_24h THEN 1 ELSE 0 END) as fresh_outlets
FROM `pointluna-493214.sandbox.persistent_stories` s
LEFT JOIN `pointluna-493214.sandbox.story_outlet_coverage` c ON s.story_id = c.story_id
WHERE s.status = 'emerging'
  AND s.first_seen >= DATE_SUB(CURRENT_DATE(), INTERVAL 3 DAY)
GROUP BY 1,2,3,4,5,6
ORDER BY fresh_outlets DESC, s.total_mentions DESC
LIMIT 20;
```

---

## 💰 Cost Breakdown

| Component | Frequency | Cost per Run | Monthly Cost |
|-----------|-----------|--------------|--------------|
| GDELT Ingestion (BigQuery) | Daily | $0.01 | $0.30 |
| LLM Clustering (Claude 3.5 Haiku) | Daily | $0.05 | $1.50 |
| Event Scoring (local) | Daily | Free | Free |
| BigQuery Storage (5 GB) | - | - | $0.10 |
| **Total** | - | - | **~$2/month** |

### LLM Cost Details

- **Model**: Claude 3.5 Haiku ($0.25 per million input tokens, $1.25 per million output tokens)
- **Daily volume**: ~1,200 events/day, batched in 50-event chunks = 24 API calls/day
- **Tokens per call**: ~2,000 input, ~500 output
- **Daily cost**: 24 calls × $0.0015/call ≈ $0.04/day
- **Monthly cost**: $0.04 × 30 ≈ $1.50/month

---

## 📁 Project Structure

```
point_luna_data/
├── README.md                          # This file
├── PIPELINE_EXECUTION.md              # Step-by-step pipeline guide
├── requirements.txt                   # Python dependencies
│
├── sql/
│   ├── setup/                         # One-time table creation
│   │   ├── 01_create_preprocessed_tables.sql
│   │   ├── 02_create_scored_events.sql
│   │   ├── 03_create_source_registry.sql
│   │   └── 06_persistent_stories_tables.sql
│   │
│   ├── 01_ingest_gdelt_to_preprocessed.sql    # Daily: GDELT → preprocessed tables
│   └── 02_cluster_events.sql                   # (Deprecated - replaced by Python LLM clustering)
│
├── scripts/
│   ├── 01_score_events_bucketed.py    # Daily: Score events by bucket
│   ├── 02_cluster_stories.py          # Daily: LLM clustering + outlet tracking
│   │
│   └── utils/
│       ├── sync_sources_to_bigquery.py        # Sync source registry
│       └── sync_sources_to_bigquery.sh        # Shell wrapper (auth workaround)
│
├── config/
│   └── sources/
│       ├── us_left.json               # Left-leaning US outlets
│       ├── us_center.json             # Center US outlets
│       ├── us_right.json              # Right-leaning US outlets
│       ├── western_intl.json          # Western international outlets
│       ├── state_media.json           # State-controlled media
│       └── india.json                 # Indian outlets
│
└── output/                            # (Deprecated - now read from BigQuery)
```

---

## 🔧 Configuration

### Whitelisted Outlets

74 curated sources categorized by political lean:

- **US_LEFT** (23 sources): CNN, MSNBC, New York Times, Washington Post, etc.
- **US_CENTER** (15 sources): Reuters, AP, BBC, NPR, etc.
- **US_RIGHT** (18 sources): Fox News, Wall Street Journal, New York Post, etc.
- **WESTERN_INTL** (10 sources): BBC, Guardian, Al Jazeera, etc.
- **STATE_MEDIA** (5 sources): RT, PressTV, Xinhua, etc.
- **INDIA** (3 sources): Times of India, Hindu, NDTV

To add/modify sources, edit files in `config/sources/` and run:
```bash
python scripts/utils/sync_sources_to_bigquery.py
```

### Story Lifecycle States

Stories transition through states based on recency of coverage:

- **emerging**: First 2 days, gaining traction
- **developing**: Active coverage in last 2 days
- **cooling**: Last coverage 3-5 days ago
- **dormant**: No coverage in 5+ days (archived)

---

## 🎓 How It Works

### Event Deduplication Strategy

**Problem**: GDELT creates separate event IDs for slight variations (same actors, different outlets/times), leading to thousands of duplicates.

**Solution**: Filter to whitelisted mentions only
- Changed from GDELT's `NumMentions` (includes all sources) to `COUNT(DISTINCT m.source_url)` (whitelisted only)
- Require minimum 2 whitelisted outlets per event
- Result: 93% reduction (15,572 → 1,178 events)

### LLM Clustering Strategy

**Problem**: GDELT still creates separate events for the same story (e.g., "Iran nuclear program" has 87 separate events).

**Solution**: Use Claude 3.5 Haiku to cluster events into persistent stories

1. **Load existing stories**: Get all active stories (emerging, developing) from last 14 days
2. **Format for LLM**: Show LLM both existing stories and new events to classify
3. **Batch processing**: Process 50 events per API call to minimize cost
4. **Map or create**: LLM decides if event matches existing story or creates new one
5. **Update aggregates**: Aggregate events into story metrics (total_events, total_mentions, etc.)

Example LLM prompt:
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
      "confidence": 0.95
    },
    "1234568": {
      "story_id": "def456...",
      "confidence": 0.88
    }
  }
}
```

### Outlet Coverage Tracking

For each (story, outlet) pair, we track:

- **Timeline**: first_covered, last_covered
- **Volume**: article_count, article_urls
- **Tone**: avg_tone (GDELT's -100 to +100 scale)
- **Recency**: has_coverage_last_24h, has_coverage_last_48h

This enables queries like:
- "Which outlets are covering Iran but not Trump?"
- "How is Fox's tone changing on this story over time?"
- "Which stories have divergent left/right coverage?"

---

## 🐛 Troubleshooting

### Error: "RefreshError: Reauthentication is needed"

**Cause**: Google Cloud authentication expired

**Fix**:
```bash
gcloud auth application-default login
```

### Error: "Scalar subquery produced more than one element"

**Cause**: Multiple matching rows in source registry for same domain

**Fix**: Already handled with `ANY_VALUE()` in SQL queries. If still occurs, check for duplicate domains:
```sql
SELECT domain, COUNT(*) as count
FROM `pointluna-493214.sandbox.source_registry`
GROUP BY domain
HAVING count > 1;
```

### LLM clustering creates too many new stories

**Cause**: LLM is being too conservative, treating similar events as separate stories

**Fix**: Adjust LLM prompt in `scripts/02_cluster_stories.py` (line 143-169) to be more aggressive about matching to existing stories. Add examples of what should be clustered together.

### Events missing from scored output

**Cause**: Event didn't match any bucket in `01_score_events_bucketed.py`

**Fix**: Check bucket classification logic. Events must match regex patterns for Iran, Trump, Gaza, etc. Consider adding "wildcard" bucket for unclassified events.

---

## 📚 References

- **GDELT Documentation**: https://www.gdeltproject.org/data.html
- **BigQuery GDELT Dataset**: https://console.cloud.google.com/marketplace/product/gdelt-bq/gdelt-2-events
- **Claude 3.5 Haiku Pricing**: https://www.anthropic.com/pricing
- **AllSides Media Bias Chart**: https://www.allsides.com/media-bias/media-bias-chart

---

## 📝 License

Proprietary - Point Luna 2026
