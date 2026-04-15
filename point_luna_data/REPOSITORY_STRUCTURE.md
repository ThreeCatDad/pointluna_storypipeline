# Point Luna Repository Structure

```
point_luna_data/
├── README.md                          # Main documentation
├── PIPELINE_EXECUTION.md              # Daily pipeline execution guide
├── requirements.txt                   # Python dependencies
├── .env.example                       # Example environment variables
├── .gitignore                         # Git ignore patterns
│
├── sql/
│   ├── 01_ingest_gdelt_to_preprocessed.sql    # Daily: GDELT → preprocessed tables
│   │
│   └── setup/                         # One-time table creation
│       ├── 01_create_dataset.sql
│       ├── 02_source_registry.sql
│       ├── 03_raw_articles_table.sql
│       ├── 04_scoring_tables.sql
│       ├── 05_preprocessed_tables.sql
│       └── 06_persistent_stories_tables.sql
│
├── scripts/
│   ├── 01_score_events_bucketed.py    # Daily: Score events by bucket
│   ├── 02_cluster_stories.py          # Daily: LLM clustering + outlet tracking
│   │
│   └── utils/
│       ├── sync_sources_to_bigquery.py        # Sync source registry
│       ├── sync_sources_to_bigquery.sh        # Shell wrapper
│       ├── build_source_registry.py           # Build source list
│       ├── validate_sources.py                # Validate source data
│       └── data_profile.py                    # Profile BigQuery data
│
├── source_classification/
│   ├── source_registry.json           # Master source list (74 outlets)
│   └── WHITELIST.md                   # Outlet selection documentation
│
└── config/
    └── sources/                       # (Reserved for future JSON configs)
```

## File Descriptions

### Root Files
- **README.md**: Complete project documentation with architecture, setup, queries
- **PIPELINE_EXECUTION.md**: Step-by-step daily workflow guide
- **requirements.txt**: Python package dependencies
- **.env.example**: Template for environment variables (ANTHROPIC_API_KEY, etc.)

### SQL Scripts
- **sql/01_ingest_gdelt_to_preprocessed.sql**: Daily GDELT ingestion (7-day rolling window)
- **sql/setup/**: One-time BigQuery table creation scripts

### Python Scripts
- **scripts/01_score_events_bucketed.py**: Bucket assignment and scoring
- **scripts/02_cluster_stories.py**: LLM clustering with outlet tracking
- **scripts/utils/**: Utility scripts for source management and profiling

### Configuration
- **source_classification/source_registry.json**: 74 curated outlets with metadata
- **source_classification/WHITELIST.md**: Documentation on outlet selection

## Active Pipeline (Daily Run)

1. `bq query < sql/01_ingest_gdelt_to_preprocessed.sql` (~$0.01)
2. `python scripts/02_cluster_stories.py` (~$0.05)
3. `python scripts/01_score_events_bucketed.py` (free)

Total: ~$0.06/day (~$2/month)

## BigQuery Tables

### Preprocessed (7-day rolling window)
- `preprocessed_events` (~1,200 events)
- `preprocessed_mentions` (outlet mentions)
- `preprocessed_articles` (GKG metadata)

### Persistent Stories
- `persistent_stories` (45-60 active stories)
- `story_outlet_coverage` (per-outlet tracking)
- `story_daily_updates` (audit trail)

### Scored Events
- `scored_events` (bucketed and scored)
- `source_registry` (74 whitelisted outlets)
