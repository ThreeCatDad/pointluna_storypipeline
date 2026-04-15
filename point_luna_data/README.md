# Point Luna Data — Production Pipeline

**Transform GDELT news data into curated story buckets.**

**Current Status**: Bucketed scoring (v2) — writes to BigQuery

---

## Overview

Point Luna shows how different outlets cover the same story across the political spectrum. This repo contains the data pipeline:

1. **Ingest** GDELT event data (10K events/week from BigQuery)
2. **Assign** events to theme buckets (trump, gaza, immigration, etc.)
3. **Score** events (0-100: volume + conflict + tone divergence + boosts)
4. **Select** strongest story from each bucket → **Spotlight** (8-12 stories)
5. **Rank** all other stories by score → **Ranked feed**
6. **Write** to BigQuery tables (not local JSON)

**Output**: 8-12 diverse Spotlight stories + ranked feed (200+ stories)

---

## Quick Links

### Getting Started
- **[Pipeline Execution Guide](PIPELINE_EXECUTION.md)** — **START HERE** (complete setup + run instructions)
- **[Cost & Safety](COST_SAFETY.md)** — **READ THIS FIRST** (avoid $1200 BigQuery mistakes)

### Current Architecture
- **[Bucketed Scoring](docs/CURRENT/BUCKETED_SCORING.md)** — How bucket selection works
- **[Spotlight vs Ranked](docs/CURRENT/SPOTLIGHT_VS_RANKED.md)** — Two-tier feed structure
- **[Theme Buckets](docs/CURRENT/THEME_BUCKETS.md)** — 22 theme buckets + scoring rules

### Pipeline Design
- **[Pipeline Overview](docs/PIPELINE.md)** — 6-stage architecture
- **[Story Identification](docs/STORY_IDENTIFICATION.md)** — GDELT → spicy stories
- **[Source Whitelist](source_classification/WHITELIST.md)** — 72 trusted outlets

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│ STAGE 1: GDELT INGESTION                                            │
│ Input: GDELT events, mentions, GKG                                  │
│ Output: BigQuery table `gdelt_7day_filtered` (10K rows)             │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ STAGE 2: EVENT CLUSTERING                                           │
│ Group related GLOBALEVENTID into story clusters                     │
│ Output: ~200 story clusters                                         │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ STAGE 3: SPICE SCORING & FILTERING                                  │
│ Compute spice_level for each cluster                                │
│ Output: ~50 clusters (filter to spice >= medium)                    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ STAGE 4: OUTLET SELECTION                                           │
│ Pick 5 outlets per story (one per bucket)                           │
│ Buckets: US Left, US Center, US Right, Western Intl, State Media    │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ STAGE 5: ARTICLE SCRAPING                                           │
│ Scrape full text for selected outlets (skip paywalled)              │
│ Output: Article text + headline for each outlet                     │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│ STAGE 6: LLM STORY GENERATION                                       │
│ Pass 1: Generate headline + summary + spice + tags                  │
│ Pass 2: Generate per-outlet vibe + summary (5 outlets)              │
│ Output: Story YAML                                                  │
└─────────────────────────────────────────────────────────────────────┘
```

**See [docs/PIPELINE.md](docs/PIPELINE.md) for full technical details.**

---

## Pipeline Principles

1. **Backend-for-Frontend (BFF) pattern** — All story content pre-computed and stored in S3, API is a thin read layer
2. **Two-call page load** — Home feed fetches one lean list; detail page fetches one full story
3. **Flatten per-story extras** — `keyNumbers`, `primarySources`, `geoGrounding` are properties of a story, not separate resources
4. **Server pre-computes feed aggregates** — `biasRange`, `avgSpiceRating`, `sourceCount` live on the feed item
5. **Paywall enforcement happens inside `GET /stories/:id`** — No callback, quota check is atomic with read
6. **HTTP caching from day one** — Every read endpoint sets `Cache-Control` + `ETag`
7. **Version the path** — `/api/v1/...` from day one

**See your backend API design doc for full details.**

---

## Data Flow Summary

| Stage | Input | Output | Est. Volume |
|-------|-------|--------|-------------|
| 1. GDELT Ingestion | GDELT tables | `gdelt_7day_filtered` | 10,000 rows |
| 2. Event Clustering | 10K events | Story clusters | ~200 clusters |
| 3. Spice Scoring | 200 clusters | Filtered clusters | ~50 clusters |
| 4. Outlet Selection | 50 clusters | Selected outlets | 5 outlets × 50 = 250 outlets |
| 5. Article Scraping | 250 URLs | Article text + headlines | 250 articles |
| 6. LLM Generation | 50 clusters + 250 articles | Story YAMLs | 50 YAMLs |
| **Final Output** | Manual curation | **Luna-worthy stories** | **8-15 YAMLs/week** |

---

## Source Whitelist

**72 trusted sources** (59 news + 13 state media)

### By Bias (Non-State)
- **Left (10)**: MSNBC, Vox, Slate, Salon, HuffPost, Mother Jones, Vice, The New Yorker
- **Center-Left (17)**: NYT, WaPo, CNN, NBC, ABC, CBS, NPR, PBS, Politico, The Atlantic
- **Center (19)**: WSJ, AP, Reuters, BBC, Bloomberg, Axios, The Hill, Newsweek, TIME, USA Today
- **Center-Right (2)**: Washington Examiner, NY Post
- **Right (11)**: Fox News, Breitbart, Daily Caller, The Blaze, Townhall, National Review, OAN

### State Media (13 - tracked separately)
- **Russia (4)**: RT, Sputnik, TASS, RIA Novosti
- **China (4)**: Xinhua, CGTN, China Daily, Global Times
- **Iran (5)**: Press TV, Tasnim, Mehr News, IRNA

**Aggregators** (count as 1 source per story):
- iHeart Radio (~850 US radio station websites)
- Associated Press
- Reuters

**Paywalled sources** (skip scraping, use headlines only):
- NYT, WaPo, WSJ, FT, The New Yorker, The Atlantic

**See [source_classification/WHITELIST.md](source_classification/WHITELIST.md) for full list.**

---

## Cost Estimate

**Per 7-day cycle**:

| Component | Volume | Unit Cost | Total |
|-----------|--------|-----------|-------|
| BigQuery (GDELT query) | 10 GB | $0.005/GB | $0.05 |
| Article scraping | 250 articles | Free | $0 |
| LLM Pass 1 (story-level) | 50 stories × 3K tokens | $0.15/1M | $0.02 |
| LLM Pass 2 (per-outlet) | 250 articles × 2K tokens | $0.15/1M | $0.08 |
| **Total** | | | **$0.15/week** |

**Annual**: ~$8

**⚠️ CRITICAL**: Always use `_PARTITIONTIME` filters in BigQuery queries. See [COST_SAFETY.md](COST_SAFETY.md).

---

## Project Structure

```
point_luna_data/
├── README.md                          # This file
├── COST_SAFETY.md                     # BigQuery cost safety (READ FIRST)
│
├── docs/
│   ├── CURRENT/                       # Current architecture (bucketed scoring v2)
│   │   ├── BUCKETED_SCORING.md        # How bucket selection works
│   │   ├── SPOTLIGHT_VS_RANKED.md     # Two-tier feed structure
│   │   └── THEME_BUCKETS.md           # 22 buckets + scoring rules
│   │
│   ├── ARCHIVE/                       # Historical approaches (reference only)
│   │   ├── diversity_cap_approach.md  # Old diversity cap method
│   │   └── ...                        # Phase 1 docs, audits, etc.
│   │
│   ├── pipeline/                      # Pipeline design
│   │   ├── PIPELINE.md                # 6-stage architecture
│   │   └── STORY_IDENTIFICATION.md    # GDELT → spicy stories
│   │
│   └── research/                      # Experimental features
│       ├── GCAM_METRICS.md            # Tone analysis
│       └── ARTICLE_CONTEXT_EXTRACTION.md
│
├── scripts/
│   ├── 01_score_events_bucketed.py    # Current: Bucketed scoring → BigQuery
│   ├── 02_select_outlets.py           # Outlet selection
│   │
│   ├── utils/                         # Utility scripts
│   │   ├── build_source_registry.py
│   │   ├── validate_sources.py
│   │   └── data_profile.py
│   │
│   └── DEPRECATED/                    # Old scripts (diversity cap, etc.)
│
├── sql/
│   ├── ingest_7day_with_priority_boost.sql  # GDELT ingestion (current)
│   ├── validation_queries.sql               # Quality checks
│   │
│   ├── setup/                         # One-time BigQuery setup
│   │   ├── 01_create_dataset.sql
│   │   ├── 02_source_registry.sql
│   │   ├── 03_raw_articles_table.sql
│   │   └── 04_scoring_tables.sql      # Tables for scored events
│   │
│   ├── queries/                       # Ad-hoc queries
│   └── DEPRECATED/                    # Old SQL (phase 1, etc.)
│
├── source_classification/
│   ├── WHITELIST.md                   # 72 trusted outlets
│   ├── source_registry.json           # Source metadata
│   ├── affiliate_mappings.json        # Affiliate → parent mapping
│   └── outlets.json                   # Outlet details
│
└── .env.example                       # Environment template
```

**Note**: `data/` and `output/` directories are gitignored. All results now stored in BigQuery.

---

## Environment Setup

```bash
# Set your Google Cloud Project ID
export GOOGLE_CLOUD_PROJECT=your-project-id

# Authenticate (no service account key needed)
gcloud auth application-default login --no-browser --scopes="https://www.googleapis.com/auth/cloud-platform"

# Install dependencies
pip install google-cloud-bigquery requests anthropic
```

---

## Running the Pipeline

### Setup (One-time)

```bash
# 1. Set Google Cloud project
export GOOGLE_CLOUD_PROJECT=pointluna-493214

# 2. Authenticate
gcloud auth application-default login

# 3. Create BigQuery tables
bq query --use_legacy_sql=false < sql/setup/04_scoring_tables.sql

# 4. Install dependencies
pip install google-cloud-bigquery pandas
```

---

### Run Bucketed Scoring

```bash
# 1. Ingest GDELT data (7-day window)
bq query --use_legacy_sql=false < sql/ingest_7day_with_priority_boost.sql

# 2. Export to CSV for local processing (temporary step)
# TODO: Run scoring directly on BigQuery

# 3. Run bucketed scoring → writes to BigQuery
python scripts/01_score_events_bucketed.py
```

**Output tables** (in `pointluna-493214.sandbox`):
- `scored_events` — All events with scores (0-100)
- `spotlight_stories` — Bucketed stories (8-12 per run)
- `ranked_stories` — All non-spotlight stories, sorted by score
- `bucket_selection_log` — Selection audit trail
- `bucket_steals` — Multi-bucket matches (for tuning)

---

### Query Results

```sql
-- Get latest Spotlight stories
SELECT * FROM `pointluna-493214.sandbox.spotlight_stories`
WHERE DATE(selected_at) = CURRENT_DATE()
ORDER BY score DESC;

-- Get Ranked feed
SELECT * FROM `pointluna-493214.sandbox.ranked_stories`
WHERE DATE(ranked_at) = CURRENT_DATE()
ORDER BY rank_position
LIMIT 20;

-- Audit bucket selection
SELECT bucket, selected_count, reason
FROM `pointluna-493214.sandbox.bucket_selection_log`
WHERE run_id = 'your-run-id-here'
ORDER BY selected_count DESC;
```

---

## Testing (15-Minute GDELT Slice)

For development and testing, use the 15-minute GDELT CSV ingestion:

```bash
# Downloads latest 15-min GDELT slice, uploads to BigQuery
python scripts/ingest_test.py

# Analyze the data distribution
python scripts/data_profile.py
```

**Data size**: ~500KB–5MB (15 minutes of global news)
**Cost**: $0 (no BigQuery scans, just uploads to your own tables)

---

## Production Deployment

### AWS Architecture

```
                         ┌──────────────────────────┐
                         │  Authoring / processing  │
                         │  pipeline (Lambda / job) │
                         │  - signal classification │
                         │  - bias / spice scoring  │
                         │  - sort sources L→R      │
                         │  - pick spiciest takes   │
                         │  - extract key numbers   │
                         │  - resolve primary src   │
                         │  - geo lookups           │
                         └──────────┬───────────────┘
                                    │ PutObject
                                    ▼
                         ┌──────────────────────────┐
                         │  S3 (point-luna-content) │  ← canonical, pre-rendered JSON
                         │  v1/stories/{id}.json    │
                         │  v1/feed/{date}.json     │
                         │  v1/tags.json            │
                         │  v1/topics.json          │
                         └──────────┬───────────────┘
                                    │ GetObject (passthrough ETag)
                                    ▼
   ┌──────────────────┐    ┌──────────────────────────┐    ┌──────────────────┐
   │  Frontend        │    │  API Gateway → Lambda    │    │  DynamoDB        │
   │  (CloudFront +   │◀──▶│  (paywall + S3 fetch)    │◀──▶│  - viewer_quota  │
   │   S3 static SPA) │    │                          │    │  - users         │
   │                  │    │                          │    │  - sessions      │
   └──────────────────┘    └──────────────────────────┘    └──────────────────┘
```

**See your backend API design doc for full infrastructure details.**

---

## Next Steps

### Immediate (Fix Stage 1)
1. Fix GDELT timestamp parsing (`PARSE_DATETIME('%Y%m%d%H%M%S', ...)`)
2. Add iHeart domain blacklist to SQL query
3. Add US geographic filtering (`ActionGeo_CountryCode = 'US'`)
4. Add headline extraction from GKG or scraping

### Short-term (Stages 2-3)
1. Build event clustering logic (similarity scoring)
2. Build spice scoring formula (test on real data)
3. Validate on 100 sample clusters

### Medium-term (Stages 4-6)
1. Build outlet selection algorithm
2. Build article scraper (newspaper3k + fallbacks)
3. Design LLM prompts (2-pass: story-level + per-outlet)
4. Test on sample story cluster
5. Validate YAML output against schema

### Long-term (Production)
1. Deploy to AWS (Lambda + S3 + DynamoDB + CloudFront)
2. Implement HTTP caching (ETag passthrough from S3)
3. Add paywall enforcement (DynamoDB conditional updates)
4. Build frontend API client (React Query)
5. Monitor costs and coverage weekly

---

## Troubleshooting

### BigQuery Errors

**"Query exceeded 100 MB limit"**
- Check: Did you include `_PARTITIONTIME` filter?
- Fix: See [COST_SAFETY.md](COST_SAFETY.md) for required filters

**"Dates showing as 1970-08-23"**
- Known issue with `MentionTimeDate` parsing
- Fix: Use `PARSE_DATETIME('%Y%m%d%H%M%S', CAST(m.MentionTimeDate AS STRING))`

**"Too many iHeart articles"**
- iHeart radio syndication creates duplicates
- Fix: Add `NOT REGEXP_CONTAINS(LOWER(m.MentionSourceName), r'iheart\.com')` to WHERE clause

### Scraping Errors

**"403 Forbidden"**
- Likely a paywall or bot detection
- Check: Is outlet in paywalled list? (NYT, WaPo, WSJ, FT, New Yorker, Atlantic)
- Fix: Skip scraping, use headline from GDELT only

**"Rate limit exceeded"**
- Too many requests to same domain
- Fix: Add 1-second delay between requests (`time.sleep(1)`)

---

## Contributing

This is an internal project. If you're not on the Point Luna team, please reach out before contributing.

---

## License

Proprietary. Not for public distribution.

---

**Ready to run the pipeline? Start with [docs/PIPELINE.md](docs/PIPELINE.md) and [COST_SAFETY.md](COST_SAFETY.md).** 🌶️
