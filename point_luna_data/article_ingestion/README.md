# Article Ingestion - GDELT GKG

Raw article ingestion from GDELT Global Knowledge Graph (GKG) v2.1.

## Overview

This folder contains the SQL query to ingest articles from 30 whitelisted news sources via BigQuery.

- **Query:** `queries/gdelt_ingestion.sql`
- **Target table:** `pointluna-493214.raw.raw_gkg_7d`
- **Time window:** 7-day rolling window
- **Estimated cost:** ~$0.14 per execution (27GB scan)

## Whitelisted Sources (30 total)

**Left (4):** The Guardian, Al Jazeera, VICE, Salon

**Center-Left (3):** CBC, NPR, The Hindu

**Center (15):** AP News, BBC, The Hill, Newsweek, USA Today, CNBC, ProPublica, DW, Euronews, CTV News, CP24, Global News, Middle East Eye, Hindustan Times, Times of India

**Right (6):** Fox News, Breitbart, Daily Caller, Townhall, The Federalist, Daily Mail

**State Media (6):** RIA Novosti (RU), Sputnik (RU), Xinhua (CN), China Daily (CN), Global Times (CN), Press TV (IR)

## Running the Query

Always dry-run first to check costs:

```bash
bq query --dry_run --use_legacy_sql=false --project_id=pointluna-493214 < article_ingestion/queries/gdelt_ingestion.sql
```

Then execute:

```bash
bq query --use_legacy_sql=false --project_id=pointluna-493214 < article_ingestion/queries/gdelt_ingestion.sql
```

## Output Schema

- `GKGRECORDID` - Unique record ID
- `gkg_date` - Date field
- `source_domain` - Canonical source (e.g., "foxnews.com")
- `original_source_domain` - Original GDELT SourceCommonName
- `article_url` - Full article URL
- `media_group` - Bias classification (left, leans_left, center, right, intl_state)
- `source_country` - Country code (US, UK, CA, QA, DE, EU, IN, RU, CN, IR)
- All GDELT GKG fields: themes, locations, persons, organizations, tone, GCAM, quotations, etc.

## Important Notes

- **Partition filter is MANDATORY** - Without `_PARTITIONTIME` filter, query costs $12+ instead of $0.14
- **Source consolidation** - LIKE pattern matching handles domain variants (e.g., foxnews.com, video.foxnews.com)
- See `QUERY_SAFETY.md` for cost control best practices
