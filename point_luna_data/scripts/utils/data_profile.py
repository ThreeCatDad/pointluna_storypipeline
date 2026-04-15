"""
Point Luna — Profile the data in point_luna_test tables.
Run after ingest_test.py to see what data exists.
"""
import os
from google.cloud import bigquery

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")
DATASET = "sandbox"

def run_query(client, sql, description):
    """Run query and print results."""
    print(f"\n{'='*60}")
    print(f"{description}")
    print(f"{'='*60}")
    results = client.query(sql).result()
    for row in results:
        print(dict(row))
    print()

def main():
    if not PROJECT:
        print("❌ GOOGLE_CLOUD_PROJECT environment variable not set")
        return

    client = bigquery.Client(project=PROJECT)

    print(f"\n{'#'*60}")
    print(f"# Point Luna Data Profile")
    print(f"# Project: {PROJECT}")
    print(f"# Dataset: {DATASET}")
    print(f"{'#'*60}")

    # Basic row counts
    run_query(client, f"""
        SELECT
          'events_test' AS table_name,
          COUNT(*) AS row_count
        FROM `{PROJECT}.{DATASET}.events_test`
        UNION ALL
        SELECT 'mentions_test', COUNT(*)
        FROM `{PROJECT}.{DATASET}.mentions_test`
        UNION ALL
        SELECT 'gkg_test', COUNT(*)
        FROM `{PROJECT}.{DATASET}.gkg_test`
        ORDER BY table_name
    """, "📊 Row Counts")

    # Events by QuadClass
    run_query(client, f"""
        SELECT
          QuadClass,
          CASE QuadClass
            WHEN '1' THEN 'Verbal Cooperation'
            WHEN '2' THEN 'Material Cooperation'
            WHEN '3' THEN 'Verbal Conflict'
            WHEN '4' THEN 'Material Conflict'
            ELSE 'Unknown'
          END AS quad_class_name,
          COUNT(*) AS event_count
        FROM `{PROJECT}.{DATASET}.events_test`
        GROUP BY QuadClass
        ORDER BY QuadClass
    """, "📌 Events by QuadClass (Conflict Type)")

    # Events by country (top 10)
    run_query(client, f"""
        SELECT
          ActionGeo_CountryCode AS country,
          COUNT(*) AS event_count
        FROM `{PROJECT}.{DATASET}.events_test`
        WHERE ActionGeo_CountryCode IS NOT NULL
          AND ActionGeo_CountryCode != ''
        GROUP BY ActionGeo_CountryCode
        ORDER BY event_count DESC
        LIMIT 10
    """, "🌍 Top 10 Countries by Event Count")

    # US events by state (top 10)
    run_query(client, f"""
        SELECT
          ActionGeo_ADM1Code AS state,
          ActionGeo_FullName,
          COUNT(*) AS event_count
        FROM `{PROJECT}.{DATASET}.events_test`
        WHERE ActionGeo_CountryCode = 'US'
          AND ActionGeo_ADM1Code IS NOT NULL
          AND ActionGeo_ADM1Code != ''
        GROUP BY ActionGeo_ADM1Code, ActionGeo_FullName
        ORDER BY event_count DESC
        LIMIT 10
    """, "🇺🇸 Top 10 US States by Event Count")

    # Top outlets in Mentions
    run_query(client, f"""
        SELECT
          MentionSourceName AS outlet,
          COUNT(*) AS mention_count
        FROM `{PROJECT}.{DATASET}.mentions_test`
        WHERE MentionSourceName IS NOT NULL
          AND MentionSourceName != ''
        GROUP BY MentionSourceName
        ORDER BY mention_count DESC
        LIMIT 20
    """, "📰 Top 20 Outlets by Mention Count")

    # Mentions by type
    run_query(client, f"""
        SELECT
          MentionType,
          CASE MentionType
            WHEN '1' THEN 'WEB (scrapeable URL)'
            WHEN '2' THEN 'CITATIONONLY (offline)'
            WHEN '3' THEN 'CORE'
            WHEN '4' THEN 'DTIC'
            WHEN '5' THEN 'JSTOR'
            WHEN '6' THEN 'NONTEXTUALSOURCE (TV)'
            ELSE 'Unknown'
          END AS mention_type_name,
          COUNT(*) AS mention_count
        FROM `{PROJECT}.{DATASET}.mentions_test`
        GROUP BY MentionType
        ORDER BY MentionType
    """, "🔗 Mentions by Type")

    # GKG by source collection
    run_query(client, f"""
        SELECT
          SourceCollectionIdentifier,
          CASE SourceCollectionIdentifier
            WHEN '1' THEN 'WEB (scrapeable)'
            WHEN '2' THEN 'CITATIONONLY (offline)'
            WHEN '3' THEN 'CORE'
            WHEN '4' THEN 'DTIC'
            WHEN '5' THEN 'JSTOR'
            WHEN '6' THEN 'NONTEXTUALSOURCE (TV)'
            ELSE 'Unknown'
          END AS source_type,
          COUNT(*) AS article_count
        FROM `{PROJECT}.{DATASET}.gkg_test`
        GROUP BY SourceCollectionIdentifier
        ORDER BY SourceCollectionIdentifier
    """, "📄 GKG Articles by Source Collection Type")

    # Top outlets in GKG
    run_query(client, f"""
        SELECT
          SourceCommonName AS outlet,
          COUNT(*) AS article_count
        FROM `{PROJECT}.{DATASET}.gkg_test`
        WHERE SourceCommonName IS NOT NULL
          AND SourceCommonName != ''
        GROUP BY SourceCommonName
        ORDER BY article_count DESC
        LIMIT 20
    """, "📰 Top 20 Outlets in GKG")

    # Sample event with article count
    run_query(client, f"""
        SELECT
          e.GlobalEventID,
          e.Actor1Name,
          e.Actor2Name,
          e.EventCode,
          e.QuadClass,
          e.GoldsteinScale,
          e.ActionGeo_FullName,
          COUNT(m.MentionIdentifier) AS article_count
        FROM `{PROJECT}.{DATASET}.events_test` e
        LEFT JOIN `{PROJECT}.{DATASET}.mentions` m
          ON e.GlobalEventID = m.GlobalEventID
        WHERE e.QuadClass IN ('3', '4')
          AND e.ActionGeo_CountryCode = 'US'
        GROUP BY 1,2,3,4,5,6,7
        ORDER BY article_count DESC
        LIMIT 5
    """, "🔥 Top 5 US Conflict Events by Article Coverage")

    # Sample GKG tone analysis
    run_query(client, f"""
        SELECT
          DocumentIdentifier AS article_url,
          SourceCommonName AS outlet,
          V2Tone,
          SPLIT(V2Tone, ',')[SAFE_OFFSET(0)] AS tone_overall,
          SPLIT(V2Tone, ',')[SAFE_OFFSET(3)] AS tone_polarity,
          SPLIT(V2Tone, ',')[SAFE_OFFSET(6)] AS word_count
        FROM `{PROJECT}.{DATASET}.gkg_test`
        WHERE V2Tone IS NOT NULL
          AND V2Tone != ''
        LIMIT 5
    """, "🎭 Sample GKG Tone Data")

    print(f"\n{'#'*60}")
    print(f"# Profile complete!")
    print(f"# Next: Query {DATASET}.* in BigQuery console to explore")
    print(f"{'#'*60}\n")

if __name__ == "__main__":
    main()
