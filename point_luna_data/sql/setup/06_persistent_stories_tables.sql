-- Point Luna — Persistent Story Tracking Tables
-- Tracks stories across time with outlet-level coverage monitoring
--
-- Run once to create tables:
-- bq query --use_legacy_sql=false < sql/setup/06_persistent_stories_tables.sql

-- ====================================================================
-- PERSISTENT STORIES
-- ====================================================================
-- Master table tracking stories over time

CREATE OR REPLACE TABLE `pointluna-493214.sandbox.persistent_stories` (
  story_id STRING NOT NULL,           -- UUID for the story
  story_title STRING NOT NULL,        -- "Iran-US tensions escalate"
  story_summary STRING,                -- LLM-generated 2-3 sentence summary
  bucket STRING,                       -- iran, trump, gaza_israel, etc.

  -- Lifecycle tracking
  first_seen DATE NOT NULL,            -- When story first emerged
  last_update DATE NOT NULL,           -- Most recent event added to this story
  status STRING NOT NULL,              -- emerging, developing, cooling, dormant

  -- Aggregated metrics
  total_events INT64,                  -- How many GDELT events clustered into this
  total_mentions INT64,                -- Sum of all num_mentions
  days_active INT64,                   -- Number of days with coverage

  -- Story metadata (from LLM analysis)
  key_actors ARRAY<STRING>,            -- ["Iran", "United States", "Netanyahu"]
  themes ARRAY<STRING>,                -- ["military conflict", "diplomacy"]

  -- Timestamps
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  pipeline_version STRING DEFAULT 'v1'
)
PARTITION BY last_update
CLUSTER BY status, bucket;


-- ====================================================================
-- STORY OUTLET COVERAGE
-- ====================================================================
-- Tracks which outlets are covering which stories

CREATE OR REPLACE TABLE `pointluna-493214.sandbox.story_outlet_coverage` (
  story_id STRING NOT NULL,
  outlet_domain STRING NOT NULL,
  outlet_name STRING,
  media_bucket STRING,                 -- US_LEFT, US_CENTER, US_RIGHT, WESTERN_INTL, STATE_MEDIA

  -- Coverage timeline
  first_covered DATE NOT NULL,
  last_covered DATE NOT NULL,
  article_count INT64,
  article_urls ARRAY<STRING>,          -- All URLs from this outlet about this story

  -- Tone tracking (how is this outlet framing it?)
  avg_tone FLOAT64,
  tone_trend STRING,                   -- getting_more_negative, getting_more_positive, stable

  -- Recency flags
  has_coverage_last_24h BOOL,
  has_coverage_last_48h BOOL,

  -- Timestamps
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP(),
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
)
PARTITION BY last_covered
CLUSTER BY story_id, outlet_domain;


-- ====================================================================
-- STORY DAILY UPDATES
-- ====================================================================
-- Audit trail of daily story changes

CREATE OR REPLACE TABLE `pointluna-493214.sandbox.story_daily_updates` (
  story_id STRING NOT NULL,
  update_date DATE NOT NULL,

  -- What changed today
  new_events_count INT64,
  new_mentions_count INT64,
  new_outlets ARRAY<STRING>,           -- Outlets that started covering today

  -- Coverage distribution
  us_left_coverage INT64,
  us_center_coverage INT64,
  us_right_coverage INT64,
  western_intl_coverage INT64,
  state_media_coverage INT64,

  -- Timestamps
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
)
PARTITION BY update_date
CLUSTER BY story_id, update_date;


-- ====================================================================
-- VERIFICATION
-- ====================================================================

SELECT 'Tables created successfully!' as status;
