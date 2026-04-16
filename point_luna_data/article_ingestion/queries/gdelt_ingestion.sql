-- GDELT GKG 7-Day Complete Ingestion - Updated Whitelist
-- 30 outlets total (down from 42)
--
-- ESTIMATED COST: ~$0.14
--
-- BEFORE RUNNING:
-- bq query --dry_run --use_legacy_sql=false --project_id=pointluna-493214 < gdelt_ingestion.sql

CREATE OR REPLACE TABLE `pointluna-493214.raw.raw_gkg_7d` AS

SELECT
  -- Record identifiers
  GKGRECORDID,
  DATE AS gkg_date,

  -- Source consolidation (canonical source name)
  CASE
    -- US Left
    WHEN SourceCommonName LIKE '%theguardian%' THEN 'theguardian.com'
    WHEN SourceCommonName LIKE '%aljazeera%' THEN 'aljazeera.com'
    WHEN SourceCommonName LIKE '%vice.com%' THEN 'vice.com'
    WHEN SourceCommonName LIKE '%salon.com%' THEN 'salon.com'

    -- Center-Left
    WHEN SourceCommonName LIKE '%cbc.ca%' THEN 'cbc.ca'
    WHEN SourceCommonName LIKE '%npr.org%' THEN 'npr.org'
    WHEN SourceCommonName LIKE '%thehindu%' THEN 'thehindu.com'

    -- Center
    WHEN SourceCommonName LIKE '%apnews%' THEN 'apnews.com'
    WHEN SourceCommonName LIKE '%bbc.%' THEN 'bbc.com'
    WHEN SourceCommonName LIKE '%thehill%' THEN 'thehill.com'
    WHEN SourceCommonName LIKE '%newsweek%' THEN 'newsweek.com'
    WHEN SourceCommonName LIKE '%usatoday%' THEN 'usatoday.com'
    WHEN SourceCommonName LIKE '%cnbc.com%' THEN 'cnbc.com'
    WHEN SourceCommonName LIKE '%propublica%' THEN 'propublica.org'
    WHEN SourceCommonName LIKE '%dw.%' THEN 'dw.com'
    WHEN SourceCommonName LIKE '%euronews%' THEN 'euronews.com'
    WHEN SourceCommonName LIKE '%ctvnews%' THEN 'ctvnews.ca'
    WHEN SourceCommonName LIKE '%cp24%' THEN 'cp24.com'
    WHEN SourceCommonName LIKE '%globalnews%' THEN 'globalnews.ca'
    WHEN SourceCommonName LIKE '%middleeasteye%' THEN 'middleeasteye.net'
    WHEN SourceCommonName LIKE '%hindustantimes%' THEN 'hindustantimes.com'
    WHEN SourceCommonName LIKE '%timesofindia%' THEN 'timesofindia.indiatimes.com'

    -- Right
    WHEN SourceCommonName LIKE '%foxnews%' THEN 'foxnews.com'
    WHEN SourceCommonName LIKE '%breitbart%' THEN 'breitbart.com'
    WHEN SourceCommonName LIKE '%dailycaller%' THEN 'dailycaller.com'
    WHEN SourceCommonName LIKE '%townhall%' THEN 'townhall.com'
    WHEN SourceCommonName LIKE '%thefederalist%' THEN 'thefederalist.com'
    WHEN SourceCommonName LIKE '%dailymail%' THEN 'dailymail.co.uk'

    -- State Media - Russia
    WHEN SourceCommonName LIKE '%ria.ru%' THEN 'ria.ru'
    WHEN SourceCommonName LIKE '%sputnik%' THEN 'sputnikglobe.com'

    -- State Media - China
    WHEN SourceCommonName LIKE '%xinhuanet%' THEN 'xinhuanet.com'
    WHEN SourceCommonName LIKE '%chinadaily%' THEN 'chinadaily.com.cn'
    WHEN SourceCommonName LIKE '%globaltimes%' THEN 'globaltimes.cn'

    -- State Media - Iran
    WHEN SourceCommonName LIKE '%presstv%' THEN 'presstv.ir'

  END AS source_domain,

  -- Original source (for variant tracking)
  SourceCommonName AS original_source_domain,

  -- Document identifier (article URL)
  DocumentIdentifier AS article_url,

  -- Media group classification
  CASE
    -- US Left
    WHEN SourceCommonName LIKE '%theguardian%' THEN 'left'
    WHEN SourceCommonName LIKE '%aljazeera%' THEN 'left'
    WHEN SourceCommonName LIKE '%vice.com%' THEN 'left'
    WHEN SourceCommonName LIKE '%salon.com%' THEN 'left'

    -- Center-Left
    WHEN SourceCommonName LIKE '%cbc.ca%' THEN 'leans_left'
    WHEN SourceCommonName LIKE '%npr.org%' THEN 'leans_left'
    WHEN SourceCommonName LIKE '%thehindu%' THEN 'leans_left'

    -- Center
    WHEN SourceCommonName LIKE '%apnews%' THEN 'center'
    WHEN SourceCommonName LIKE '%bbc.%' THEN 'center'
    WHEN SourceCommonName LIKE '%thehill%' THEN 'center'
    WHEN SourceCommonName LIKE '%newsweek%' THEN 'center'
    WHEN SourceCommonName LIKE '%usatoday%' THEN 'center'
    WHEN SourceCommonName LIKE '%cnbc.com%' THEN 'center'
    WHEN SourceCommonName LIKE '%propublica%' THEN 'center'
    WHEN SourceCommonName LIKE '%dw.%' THEN 'center'
    WHEN SourceCommonName LIKE '%euronews%' THEN 'center'
    WHEN SourceCommonName LIKE '%ctvnews%' THEN 'center'
    WHEN SourceCommonName LIKE '%cp24%' THEN 'center'
    WHEN SourceCommonName LIKE '%globalnews%' THEN 'center'
    WHEN SourceCommonName LIKE '%middleeasteye%' THEN 'center'
    WHEN SourceCommonName LIKE '%hindustantimes%' THEN 'center'
    WHEN SourceCommonName LIKE '%timesofindia%' THEN 'center'

    -- Right
    WHEN SourceCommonName LIKE '%foxnews%' THEN 'right'
    WHEN SourceCommonName LIKE '%breitbart%' THEN 'right'
    WHEN SourceCommonName LIKE '%dailycaller%' THEN 'right'
    WHEN SourceCommonName LIKE '%townhall%' THEN 'right'
    WHEN SourceCommonName LIKE '%thefederalist%' THEN 'right'
    WHEN SourceCommonName LIKE '%dailymail%' THEN 'right'

    -- State Media
    WHEN SourceCommonName LIKE '%ria.ru%' THEN 'intl_state'
    WHEN SourceCommonName LIKE '%sputnik%' THEN 'intl_state'
    WHEN SourceCommonName LIKE '%xinhuanet%' THEN 'intl_state'
    WHEN SourceCommonName LIKE '%chinadaily%' THEN 'intl_state'
    WHEN SourceCommonName LIKE '%globaltimes%' THEN 'intl_state'
    WHEN SourceCommonName LIKE '%presstv%' THEN 'intl_state'

  END AS media_group,

  -- Source country
  CASE
    -- US
    WHEN SourceCommonName LIKE '%vice.com%' THEN 'US'
    WHEN SourceCommonName LIKE '%salon.com%' THEN 'US'
    WHEN SourceCommonName LIKE '%npr.org%' THEN 'US'
    WHEN SourceCommonName LIKE '%apnews%' THEN 'US'
    WHEN SourceCommonName LIKE '%thehill%' THEN 'US'
    WHEN SourceCommonName LIKE '%newsweek%' THEN 'US'
    WHEN SourceCommonName LIKE '%usatoday%' THEN 'US'
    WHEN SourceCommonName LIKE '%cnbc.com%' THEN 'US'
    WHEN SourceCommonName LIKE '%propublica%' THEN 'US'
    WHEN SourceCommonName LIKE '%foxnews%' THEN 'US'
    WHEN SourceCommonName LIKE '%breitbart%' THEN 'US'
    WHEN SourceCommonName LIKE '%dailycaller%' THEN 'US'
    WHEN SourceCommonName LIKE '%townhall%' THEN 'US'
    WHEN SourceCommonName LIKE '%thefederalist%' THEN 'US'

    -- UK
    WHEN SourceCommonName LIKE '%theguardian%' THEN 'UK'
    WHEN SourceCommonName LIKE '%bbc.%' THEN 'UK'
    WHEN SourceCommonName LIKE '%dailymail%' THEN 'UK'
    WHEN SourceCommonName LIKE '%middleeasteye%' THEN 'UK'

    -- Canada
    WHEN SourceCommonName LIKE '%cbc.ca%' THEN 'CA'
    WHEN SourceCommonName LIKE '%ctvnews%' THEN 'CA'
    WHEN SourceCommonName LIKE '%cp24%' THEN 'CA'
    WHEN SourceCommonName LIKE '%globalnews%' THEN 'CA'

    -- Qatar
    WHEN SourceCommonName LIKE '%aljazeera%' THEN 'QA'

    -- Germany/EU
    WHEN SourceCommonName LIKE '%dw.%' THEN 'DE'
    WHEN SourceCommonName LIKE '%euronews%' THEN 'EU'

    -- India
    WHEN SourceCommonName LIKE '%thehindu%' THEN 'IN'
    WHEN SourceCommonName LIKE '%hindustantimes%' THEN 'IN'
    WHEN SourceCommonName LIKE '%timesofindia%' THEN 'IN'

    -- Russia
    WHEN SourceCommonName LIKE '%ria.ru%' THEN 'RU'
    WHEN SourceCommonName LIKE '%sputnik%' THEN 'RU'

    -- China
    WHEN SourceCommonName LIKE '%xinhuanet%' THEN 'CN'
    WHEN SourceCommonName LIKE '%chinadaily%' THEN 'CN'
    WHEN SourceCommonName LIKE '%globaltimes%' THEN 'CN'

    -- Iran
    WHEN SourceCommonName LIKE '%presstv%' THEN 'IR'

  END AS source_country,

  -- All GDELT GKG fields (raw, unprocessed)
  Counts AS v1_counts,
  V2Counts AS v2_counts,
  Themes AS v1_themes,
  V2Themes AS v2_themes,
  Locations AS v1_locations,
  V2Locations AS v2_locations,
  Persons AS v1_persons,
  V2Persons AS v2_persons,
  Organizations AS v1_organizations,
  V2Organizations AS v2_organizations,
  V2Tone AS v2_tone,
  Dates AS v2_dates,
  GCAM AS gcam,
  SharingImage AS sharing_image,
  RelatedImages AS related_images,
  SocialImageEmbeds AS social_image_embeds,
  SocialVideoEmbeds AS social_video_embeds,
  Quotations AS quotations,
  AllNames AS all_names,
  Amounts AS amounts,
  TranslationInfo AS translation_info,
  Extras AS extras

FROM `gdelt-bq.gdeltv2.gkg_partitioned`

WHERE
  -- ============================================================
  -- MANDATORY PARTITION FILTER
  -- ============================================================
  _PARTITIONTIME >= TIMESTAMP(DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY))
  AND _PARTITIONTIME < TIMESTAMP(CURRENT_DATE())

  -- Web articles only
  AND SourceCollectionIdentifier = 1

  -- Whitelist filter (30 sources)
  AND (
    SourceCommonName LIKE '%theguardian%'
    OR SourceCommonName LIKE '%aljazeera%'
    OR SourceCommonName LIKE '%vice.com%'
    OR SourceCommonName LIKE '%salon.com%'
    OR SourceCommonName LIKE '%cbc.ca%'
    OR SourceCommonName LIKE '%npr.org%'
    OR SourceCommonName LIKE '%thehindu%'
    OR SourceCommonName LIKE '%apnews%'
    OR SourceCommonName LIKE '%bbc.%'
    OR SourceCommonName LIKE '%thehill%'
    OR SourceCommonName LIKE '%newsweek%'
    OR SourceCommonName LIKE '%usatoday%'
    OR SourceCommonName LIKE '%cnbc.com%'
    OR SourceCommonName LIKE '%propublica%'
    OR SourceCommonName LIKE '%dw.%'
    OR SourceCommonName LIKE '%euronews%'
    OR SourceCommonName LIKE '%ctvnews%'
    OR SourceCommonName LIKE '%cp24%'
    OR SourceCommonName LIKE '%globalnews%'
    OR SourceCommonName LIKE '%middleeasteye%'
    OR SourceCommonName LIKE '%hindustantimes%'
    OR SourceCommonName LIKE '%timesofindia%'
    OR SourceCommonName LIKE '%foxnews%'
    OR SourceCommonName LIKE '%breitbart%'
    OR SourceCommonName LIKE '%dailycaller%'
    OR SourceCommonName LIKE '%townhall%'
    OR SourceCommonName LIKE '%thefederalist%'
    OR SourceCommonName LIKE '%dailymail%'
    OR SourceCommonName LIKE '%ria.ru%'
    OR SourceCommonName LIKE '%sputnik%'
    OR SourceCommonName LIKE '%xinhuanet%'
    OR SourceCommonName LIKE '%chinadaily%'
    OR SourceCommonName LIKE '%globaltimes%'
    OR SourceCommonName LIKE '%presstv%'
  )
;
