-- Point Luna — GDELT to Preprocessed Tables
-- Ingests 7 days of GDELT data into clean, filtered tables
--
-- Filters applied:
--   - Last 7 days only (_PARTITIONTIME) for story continuity
--   - Conflict events only (QuadClass 3, 4)
--   - US-focused (US actors or US location)
--   - Whitelisted outlets only (74 sources)
--   - Minimum volume (2+ whitelisted mentions)
--
-- Run daily:
-- bq query --use_legacy_sql=false < sql/01_ingest_gdelt_to_preprocessed.sql
--
-- Cost: ~$0.01 per run (scans ~700 MB from GDELT public dataset)

-- ====================================================================
-- PREPROCESSED EVENTS
-- ====================================================================
-- Filtered, cleaned events (whitelisted sources, US-focused, conflict only)

INSERT INTO `pointluna-493214.sandbox.preprocessed_events` (
  event_id,
  event_date,
  actor1_name,
  actor1_country_code,
  actor2_name,
  actor2_country_code,
  event_code,
  event_root_code,
  quad_class,
  goldstein_scale,
  num_mentions,
  avg_tone,
  action_geo_country_code,
  action_geo_fullname,
  source_url
)
WITH whitelisted_sources AS (
  SELECT DISTINCT LOWER(domain) as domain
  FROM `pointluna-493214.sandbox.source_registry`
  WHERE active = TRUE
),
gdelt_events AS (
  SELECT
    e.GLOBALEVENTID as event_id,
    DATE(PARSE_TIMESTAMP('%Y%m%d', CAST(e.SQLDATE AS STRING))) as event_date,

    -- Actors
    e.Actor1Name as actor1_name,
    e.Actor1CountryCode as actor1_country_code,
    e.Actor2Name as actor2_name,
    e.Actor2CountryCode as actor2_country_code,

    -- Event details
    e.EventCode as event_code,
    e.EventRootCode as event_root_code,
    e.QuadClass as quad_class,
    e.GoldsteinScale as goldstein_scale,
    e.NumMentions as num_mentions,
    e.AvgTone as avg_tone,

    -- Location
    e.ActionGeo_CountryCode as action_geo_country_code,
    e.ActionGeo_FullName as action_geo_fullname

  FROM `gdelt-bq.gdeltv2.events_partitioned` e
  WHERE
    -- Last 7 days (rolling window for story continuity)
    _PARTITIONTIME >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)

    -- Conflict events only (QuadClass 3 = Verbal Conflict, 4 = Material Conflict)
    AND e.QuadClass IN (3, 4)

    -- US-focused (either actor or location is US)
    AND (
      e.Actor1CountryCode = 'USA'
      OR e.Actor2CountryCode = 'USA'
      OR e.ActionGeo_CountryCode = 'US'
    )

    -- Recent events only (last 7 days)
    AND DATE(PARSE_TIMESTAMP('%Y%m%d', CAST(e.SQLDATE AS STRING))) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
),
gdelt_mentions AS (
  SELECT DISTINCT
    m.GLOBALEVENTID as event_id,
    m.MentionIdentifier as source_url,
    LOWER(m.MentionSourceName) as outlet_domain

  FROM `gdelt-bq.gdeltv2.eventmentions_partitioned` m
  WHERE
    -- Last 7 days
    _PARTITIONTIME >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)

    -- Whitelisted outlets only
    AND LOWER(m.MentionSourceName) IN (SELECT domain FROM whitelisted_sources)

    -- Blacklist aggregators (iHeart syndication creates duplicates)
    AND NOT REGEXP_CONTAINS(LOWER(m.MentionSourceName), r'iheart\.com')
    AND NOT REGEXP_CONTAINS(LOWER(m.MentionSourceName), r'radio\.com')
    AND NOT REGEXP_CONTAINS(LOWER(m.MentionSourceName), r'tunein\.com')
)
SELECT
  e.event_id,
  e.event_date,
  e.actor1_name,
  e.actor1_country_code,
  e.actor2_name,
  e.actor2_country_code,
  e.event_code,
  e.event_root_code,
  e.quad_class,
  e.goldstein_scale,

  -- Count only whitelisted mentions (not GDELT's total which includes junk)
  COUNT(DISTINCT m.source_url) as num_mentions,

  e.avg_tone,
  e.action_geo_country_code,
  e.action_geo_fullname,
  -- Pick one representative source URL per event
  ARRAY_AGG(m.source_url LIMIT 1)[OFFSET(0)] as source_url
FROM gdelt_events e
INNER JOIN gdelt_mentions m ON e.event_id = m.event_id
GROUP BY 1,2,3,4,5,6,7,8,9,10,12,13,14
-- Only keep events covered by 2+ whitelisted outlets
HAVING COUNT(DISTINCT m.source_url) >= 2;


-- ====================================================================
-- PREPROCESSED MENTIONS
-- ====================================================================
-- Article mentions from whitelisted outlets only, with outlet categorization

INSERT INTO `pointluna-493214.sandbox.preprocessed_mentions` (
  event_id,
  mention_id,
  article_url,
  outlet_domain,
  outlet_bucket,
  mention_time,
  mention_date,
  article_tone,
  confidence,
  sentence_id
)
WITH whitelisted_sources AS (
  SELECT
    LOWER(domain) as domain,
    CASE
      WHEN political_lean IN ('left', 'lean_left') THEN 'US_LEFT'
      WHEN political_lean = 'center' THEN 'US_CENTER'
      WHEN political_lean IN ('lean_right', 'right') THEN 'US_RIGHT'
      ELSE 'US_CENTER'
    END as outlet_bucket
  FROM `pointluna-493214.sandbox.source_registry`
  WHERE active = TRUE
)
SELECT
  m.GLOBALEVENTID as event_id,
  m.MentionIdentifier as mention_id,
  m.MentionIdentifier as article_url,
  LOWER(m.MentionSourceName) as outlet_domain,

  -- Get outlet bucket from source registry
  (SELECT ANY_VALUE(outlet_bucket) FROM whitelisted_sources w WHERE w.domain = LOWER(m.MentionSourceName)) as outlet_bucket,

  -- Parse mention timestamp (format: YYYYMMDDHHMMSS)
  PARSE_TIMESTAMP('%Y%m%d%H%M%S', CAST(m.MentionTimeDate AS STRING)) as mention_time,
  DATE(PARSE_TIMESTAMP('%Y%m%d%H%M%S', CAST(m.MentionTimeDate AS STRING))) as mention_date,

  -- Tone from mentions table
  m.MentionDocTone as article_tone,
  m.Confidence as confidence,
  SAFE_CAST(m.MentionDocTranslationInfo AS INT64) as sentence_id  -- Position in article (NULL if not numeric)

FROM `gdelt-bq.gdeltv2.eventmentions_partitioned` m
WHERE
  -- Last 7 days
  _PARTITIONTIME >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)

  -- Whitelisted outlets only
  AND LOWER(m.MentionSourceName) IN (SELECT domain FROM whitelisted_sources)

  -- Blacklist aggregators
  AND NOT REGEXP_CONTAINS(LOWER(m.MentionSourceName), r'iheart\.com')
  AND NOT REGEXP_CONTAINS(LOWER(m.MentionSourceName), r'radio\.com')
  AND NOT REGEXP_CONTAINS(LOWER(m.MentionSourceName), r'tunein\.com')

  -- Only events that passed our event filter
  AND m.GLOBALEVENTID IN (
    SELECT event_id FROM `pointluna-493214.sandbox.preprocessed_events`
    WHERE DATE(ingested_at) = CURRENT_DATE()
  );


-- ====================================================================
-- PREPROCESSED ARTICLES
-- ====================================================================
-- Enriched article metadata from GDELT GKG (Global Knowledge Graph)

INSERT INTO `pointluna-493214.sandbox.preprocessed_articles` (
  article_url,
  article_date,
  themes,
  persons,
  organizations,
  locations,
  tone_overall,
  tone_positive,
  tone_negative,
  tone_polarity,
  quotations,
  all_names
)
WITH article_urls AS (
  -- Get unique article URLs from preprocessed mentions
  SELECT DISTINCT article_url
  FROM `pointluna-493214.sandbox.preprocessed_mentions`
  WHERE DATE(ingested_at) = CURRENT_DATE()
)
SELECT
  g.DocumentIdentifier as article_url,
  DATE(PARSE_TIMESTAMP('%Y%m%d%H%M%S', CAST(g.DATE AS STRING))) as article_date,

  -- GKG enriched metadata (arrays)
  SPLIT(g.V2Themes, ';') as themes,
  SPLIT(g.V2Persons, ';') as persons,
  SPLIT(g.V2Organizations, ';') as organizations,
  SPLIT(g.V2Locations, ';') as locations,

  -- Tone breakdown (V2Tone format: "tone,positive,negative,polarity,activity_ref_density,self_ref_density,word_count")
  CAST(SPLIT(g.V2Tone, ',')[SAFE_OFFSET(0)] AS FLOAT64) as tone_overall,
  CAST(SPLIT(g.V2Tone, ',')[SAFE_OFFSET(1)] AS FLOAT64) as tone_positive,
  CAST(SPLIT(g.V2Tone, ',')[SAFE_OFFSET(2)] AS FLOAT64) as tone_negative,
  CAST(SPLIT(g.V2Tone, ',')[SAFE_OFFSET(3)] AS FLOAT64) as tone_polarity,

  -- Text content
  SPLIT(g.Quotations, '#') as quotations,
  SPLIT(g.AllNames, ';') as all_names

FROM `gdelt-bq.gdeltv2.gkg_partitioned` g
WHERE
  -- Last 7 days
  _PARTITIONTIME >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)

  -- Only articles in our mention list
  AND g.DocumentIdentifier IN (SELECT article_url FROM article_urls);


-- ====================================================================
-- VERIFICATION QUERIES
-- ====================================================================
-- Run these after ingestion to check data quality

-- Check 1: Count events by date
-- SELECT event_date, COUNT(*) as event_count
-- FROM `pointluna-493214.sandbox.preprocessed_events`
-- WHERE DATE(ingested_at) = CURRENT_DATE()
-- GROUP BY event_date
-- ORDER BY event_date DESC;

-- Check 2: Count mentions by outlet bucket
-- SELECT outlet_bucket, COUNT(*) as mention_count
-- FROM `pointluna-493214.sandbox.preprocessed_mentions`
-- WHERE DATE(ingested_at) = CURRENT_DATE()
-- GROUP BY outlet_bucket
-- ORDER BY mention_count DESC;

-- Check 3: Sample articles with metadata
-- SELECT article_url, themes, persons, tone_overall
-- FROM `pointluna-493214.sandbox.preprocessed_articles`
-- WHERE DATE(ingested_at) = CURRENT_DATE()
-- LIMIT 10;

-- Check 4: Events with most mentions
-- SELECT e.event_id, e.actor1_name, e.actor2_name, e.num_mentions
-- FROM `pointluna-493214.sandbox.preprocessed_events` e
-- WHERE DATE(e.ingested_at) = CURRENT_DATE()
-- ORDER BY e.num_mentions DESC
-- LIMIT 20;
