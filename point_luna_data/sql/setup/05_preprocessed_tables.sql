-- Point Luna — Preprocessed Tables
-- Creates clean, filtered tables from GDELT raw data
--
-- Run once during setup:
-- bq query --use_legacy_sql=false < sql/setup/05_preprocessed_tables.sql

-- Table 1: Preprocessed Events
-- Filtered, cleaned events (whitelisted sources, US-focused, conflict only)
CREATE TABLE IF NOT EXISTS `pointluna-493214.sandbox.preprocessed_events` (
  event_id INT64 NOT NULL,
  event_date DATE NOT NULL,

  -- Actors
  actor1_name STRING,
  actor1_country_code STRING,
  actor2_name STRING,
  actor2_country_code STRING,

  -- Event details
  event_code STRING,
  event_root_code STRING,
  quad_class INT64,  -- 1=Verbal Cooperation, 2=Material Cooperation, 3=Verbal Conflict, 4=Material Conflict
  goldstein_scale FLOAT64,  -- -10 (most conflictual) to +10 (most cooperative)
  num_mentions INT64,  -- How many articles covered this event
  avg_tone FLOAT64,  -- -100 (very negative) to +100 (very positive)

  -- Location
  action_geo_country_code STRING,
  action_geo_fullname STRING,

  -- Source
  source_url STRING,

  -- Processing metadata
  ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'v1'
)
PARTITION BY event_date
CLUSTER BY actor1_name, quad_class, num_mentions
OPTIONS (
  description = "Preprocessed GDELT events: whitelisted sources, US-focused, conflict events only"
);

-- Table 2: Preprocessed Mentions
-- Article mentions from whitelisted outlets only, with outlet categorization
CREATE TABLE IF NOT EXISTS `pointluna-493214.sandbox.preprocessed_mentions` (
  event_id INT64 NOT NULL,
  mention_id STRING NOT NULL,  -- Article URL (unique identifier)

  -- Article details
  article_url STRING NOT NULL,
  outlet_domain STRING NOT NULL,
  outlet_bucket STRING,  -- US_LEFT, US_CENTER, US_RIGHT, WESTERN_INTL, STATE_MEDIA

  -- Publishing
  mention_time TIMESTAMP,
  mention_date DATE,

  -- Tone
  article_tone FLOAT64,  -- -100 to +100

  -- Quality
  confidence INT64,  -- 0-100 (GDELT confidence score)
  sentence_id INT64,  -- Position in article where event was mentioned

  -- Processing metadata
  ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'v1'
)
PARTITION BY mention_date
CLUSTER BY event_id, outlet_domain
OPTIONS (
  description = "Article mentions from whitelisted outlets only, with outlet categorization"
);

-- Table 3: Preprocessed Articles
-- Enriched article metadata from GDELT GKG (Global Knowledge Graph)
CREATE TABLE IF NOT EXISTS `pointluna-493214.sandbox.preprocessed_articles` (
  article_url STRING NOT NULL,
  article_date DATE NOT NULL,

  -- Article metadata from GKG
  themes ARRAY<STRING>,  -- ["WB_2235_IMMIGRATION", "MILITARY_ACTION", etc.]
  persons ARRAY<STRING>,  -- ["Donald Trump", "Joe Biden", etc.]
  organizations ARRAY<STRING>,  -- ["White House", "Congress", etc.]
  locations ARRAY<STRING>,  -- ["Washington DC", "Gaza", etc.]

  -- Tone breakdown (from GDELT V2Tone field)
  tone_overall FLOAT64,  -- -100 to +100
  tone_positive FLOAT64,  -- 0-100 (percentage of positive words)
  tone_negative FLOAT64,  -- 0-100 (percentage of negative words)
  tone_polarity FLOAT64,  -- Difference (positive - negative)

  -- Text content
  quotations ARRAY<STRING>,  -- Direct quotes extracted from article
  all_names ARRAY<STRING>,  -- All proper nouns mentioned

  -- Processing metadata
  ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'v1'
)
PARTITION BY article_date
CLUSTER BY article_url
OPTIONS (
  description = "Enriched article metadata from GDELT GKG (themes, persons, organizations, tone)"
);

-- Verification queries (run after ingestion to check data quality)

-- Check 1: Count events by date
-- SELECT event_date, COUNT(*) as event_count
-- FROM `pointluna-493214.sandbox.preprocessed_events`
-- GROUP BY event_date
-- ORDER BY event_date DESC;

-- Check 2: Count mentions by outlet bucket
-- SELECT outlet_bucket, COUNT(*) as mention_count
-- FROM `pointluna-493214.sandbox.preprocessed_mentions`
-- GROUP BY outlet_bucket
-- ORDER BY mention_count DESC;

-- Check 3: Sample articles with metadata
-- SELECT article_url, themes, persons, tone_overall
-- FROM `pointluna-493214.sandbox.preprocessed_articles`
-- LIMIT 10;

-- Check 4: Events with most mentions
-- SELECT e.event_id, e.actor1_name, e.actor2_name, e.num_mentions
-- FROM `pointluna-493214.sandbox.preprocessed_events` e
-- ORDER BY e.num_mentions DESC
-- LIMIT 20;
