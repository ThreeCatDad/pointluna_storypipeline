-- Point Luna — BigQuery Tables for Scoring Results
-- Creates tables to store scored events, spotlight, and ranked stories
--
-- Run once during setup:
-- bq query --use_legacy_sql=false < sql/setup/04_scoring_tables.sql

-- Table 1: All scored events (before bucketing)
CREATE TABLE IF NOT EXISTS `pointluna-493214.sandbox.scored_events` (
  event_id INT64 NOT NULL,

  -- Bucket assignment
  bucket STRING NOT NULL,
  bucket_confidence STRING,  -- high, medium, low
  matched_keywords ARRAY<STRING>,
  also_matched_buckets ARRAY<STRING>,

  -- Scoring
  score INT64 NOT NULL,
  boosts ARRAY<STRING>,

  -- Event metadata
  article_count INT64,
  actor1 STRING,
  actor2 STRING,
  quad_class INT64,
  avg_tone FLOAT64,
  geo STRING,
  geo_country STRING,

  -- Processing metadata
  scored_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'bucketed_v2'
)
PARTITION BY DATE(scored_at)
CLUSTER BY bucket, score;

-- Table 2: Spotlight stories (bucketed, passed thresholds)
CREATE TABLE IF NOT EXISTS `pointluna-493214.sandbox.spotlight_stories` (
  event_id INT64 NOT NULL,

  -- Bucket assignment
  bucket STRING NOT NULL,
  bucket_confidence STRING,
  matched_keywords ARRAY<STRING>,
  also_matched_buckets ARRAY<STRING>,

  -- Scoring
  score INT64 NOT NULL,
  boosts ARRAY<STRING>,

  -- Event metadata
  article_count INT64,
  actor1 STRING,
  actor2 STRING,
  quad_class INT64,
  avg_tone FLOAT64,
  geo STRING,
  geo_country STRING,

  -- Spotlight-specific
  tier STRING DEFAULT 'spotlight',
  promoted_from_ranked BOOL DEFAULT FALSE,
  selection_reason STRING,  -- qualified, promoted_minimum, etc.

  -- Processing metadata
  selected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'bucketed_v2'
)
PARTITION BY DATE(selected_at)
CLUSTER BY bucket, score;

-- Table 3: Ranked stories (all non-spotlight)
CREATE TABLE IF NOT EXISTS `pointluna-493214.sandbox.ranked_stories` (
  event_id INT64 NOT NULL,

  -- Bucket assignment
  bucket STRING NOT NULL,
  bucket_confidence STRING,
  matched_keywords ARRAY<STRING>,
  also_matched_buckets ARRAY<STRING>,

  -- Scoring
  score INT64 NOT NULL,
  boosts ARRAY<STRING>,

  -- Event metadata
  article_count INT64,
  actor1 STRING,
  actor2 STRING,
  quad_class INT64,
  avg_tone FLOAT64,
  geo STRING,
  geo_country STRING,

  -- Ranked-specific
  tier STRING DEFAULT 'ranked',
  rank_position INT64,  -- 1-N sorted by score

  -- Processing metadata
  ranked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'bucketed_v2'
)
PARTITION BY DATE(ranked_at)
CLUSTER BY score, bucket;

-- Table 4: Bucket selection log (audit trail)
CREATE TABLE IF NOT EXISTS `pointluna-493214.sandbox.bucket_selection_log` (
  run_id STRING NOT NULL,  -- UUID for this scoring run
  bucket STRING NOT NULL,
  selected_count INT64,
  top_score INT64,
  reason STRING,  -- qualified, no_events, below_threshold, promoted_minimum

  -- Metadata
  logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'bucketed_v2'
)
PARTITION BY DATE(logged_at)
CLUSTER BY run_id, bucket;

-- Table 5: Bucket steal audit (multi-bucket matches)
CREATE TABLE IF NOT EXISTS `pointluna-493214.sandbox.bucket_steals` (
  run_id STRING NOT NULL,
  event_id INT64 NOT NULL,
  actor1 STRING,
  assigned_to STRING NOT NULL,  -- Primary bucket
  also_matched ARRAY<STRING>,   -- Other buckets
  score INT64,

  -- Metadata
  logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'bucketed_v2'
)
PARTITION BY DATE(logged_at)
CLUSTER BY run_id, assigned_to;

-- Indexes for common queries
-- BigQuery automatically clusters, but these comments document expected query patterns

-- Query 1: Get latest spotlight stories
-- SELECT * FROM spotlight_stories
-- WHERE DATE(selected_at) = CURRENT_DATE()
-- ORDER BY score DESC;

-- Query 2: Get ranked stories by bucket
-- SELECT * FROM ranked_stories
-- WHERE bucket = 'trump' AND DATE(ranked_at) = CURRENT_DATE()
-- ORDER BY score DESC
-- LIMIT 20;

-- Query 3: Audit bucket selection
-- SELECT * FROM bucket_selection_log
-- WHERE run_id = 'uuid-here'
-- ORDER BY selected_count DESC;

-- Query 4: Find bucket steals
-- SELECT assigned_to, COUNT(*) as steal_count
-- FROM bucket_steals
-- WHERE run_id = 'uuid-here'
-- GROUP BY assigned_to
-- ORDER BY steal_count DESC;
