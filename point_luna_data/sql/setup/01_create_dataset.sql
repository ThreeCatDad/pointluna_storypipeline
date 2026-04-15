-- Create Point Luna BigQuery dataset
-- Run this first before any other queries

-- Create dataset (run in BigQuery console or via bq CLI)
CREATE SCHEMA IF NOT EXISTS `point_luna`
OPTIONS(
  description = "Point Luna news aggregation data pipeline",
  location = "us"  -- Must be 'us' to match GDELT location (avoid transfer costs)
);
