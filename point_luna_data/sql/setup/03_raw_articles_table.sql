-- Create raw articles table
-- This stores the ingested GDELT data before processing

CREATE OR REPLACE TABLE `point_luna.raw_articles` (
  -- Identifiers
  article_id          STRING,       -- MD5 hash of URL
  url                 STRING,

  -- Source metadata
  domain              STRING,
  outlet_name         STRING,
  political_lean      STRING,
  lean_score          FLOAT64,
  tier                INT64,
  reliability_score   FLOAT64,

  -- Article content
  headline            STRING,
  page_description    STRING,       -- From GKG Extras

  -- GDELT metadata
  tone_overall        FLOAT64,      -- V2Tone first value
  v2_themes           STRING,       -- Semicolon-delimited
  v2_locations        STRING,       -- Semicolon-delimited

  -- Timestamps
  detected_at         TIMESTAMP,    -- When GDELT detected it
  ingested_at         TIMESTAMP     -- When we ingested it
)
PARTITION BY DATE(detected_at)
CLUSTER BY domain, political_lean;
