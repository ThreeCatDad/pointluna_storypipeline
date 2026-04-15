-- Create and populate source registry
-- This table defines which outlets we track

CREATE OR REPLACE TABLE `pointluna-493214.sandbox.source_registry` (
  domain              STRING,
  outlet_name         STRING,
  tier                INT64,        -- 1 = flagship, 2 = significant
  political_lean      STRING,       -- left, lean_left, center, lean_right, right
  lean_score          FLOAT64,      -- -6 (left) to +6 (right)
  reliability_score   FLOAT64,      -- Ad Fontes: 0-64 (higher = better)
  country             STRING,
  is_paywalled        BOOL,
  active              BOOL
);

-- Tier 1: National flagship outlets (19 outlets)
INSERT INTO `pointluna-493214.sandbox.source_registry` VALUES
-- Center
('apnews.com', 'Associated Press', 1, 'center', 0.0, 58, 'US', FALSE, TRUE),
('reuters.com', 'Reuters', 1, 'center', 0.0, 56, 'UK', FALSE, TRUE),
('bbc.com', 'BBC', 1, 'center', 0.0, 54, 'UK', FALSE, TRUE),
('npr.org', 'NPR', 1, 'lean_left', -1.5, 52, 'US', FALSE, TRUE),
('pbs.org', 'PBS', 1, 'lean_left', -1.0, 52, 'US', FALSE, TRUE),
('usatoday.com', 'USA Today', 1, 'center', 0.5, 48, 'US', FALSE, TRUE),

-- Left / Lean Left
('nytimes.com', 'New York Times', 1, 'lean_left', -2.5, 50, 'US', TRUE, TRUE),
('washingtonpost.com', 'Washington Post', 1, 'lean_left', -2.5, 48, 'US', TRUE, TRUE),
('cnn.com', 'CNN', 1, 'left', -3.5, 42, 'US', FALSE, TRUE),
('msnbc.com', 'MSNBC', 1, 'left', -4.0, 38, 'US', FALSE, TRUE),
('theguardian.com', 'The Guardian', 1, 'lean_left', -2.0, 46, 'UK', FALSE, TRUE),
('huffpost.com', 'HuffPost', 1, 'left', -4.5, 36, 'US', FALSE, TRUE),
('vox.com', 'Vox', 1, 'left', -3.5, 42, 'US', FALSE, TRUE),

-- Right / Lean Right
('wsj.com', 'Wall Street Journal', 1, 'lean_right', 2.0, 52, 'US', TRUE, TRUE),
('foxnews.com', 'Fox News', 1, 'right', 4.0, 38, 'US', FALSE, TRUE),
('nypost.com', 'New York Post', 1, 'lean_right', 3.0, 36, 'US', FALSE, TRUE),
('breitbart.com', 'Breitbart', 1, 'right', 5.5, 28, 'US', FALSE, TRUE),
('dailywire.com', 'Daily Wire', 1, 'right', 5.0, 32, 'US', FALSE, TRUE),
('newsmax.com', 'Newsmax', 1, 'right', 5.5, 30, 'US', FALSE, TRUE);

-- Tier 2: Significant national outlets (28 outlets)
INSERT INTO `pointluna-493214.sandbox.source_registry` VALUES
-- Center / Lean Left
('politico.com', 'Politico', 2, 'center', -0.5, 48, 'US', FALSE, TRUE),
('thehill.com', 'The Hill', 2, 'center', 0.0, 46, 'US', FALSE, TRUE),
('axios.com', 'Axios', 2, 'center', 0.5, 46, 'US', FALSE, TRUE),
('newsweek.com', 'Newsweek', 2, 'lean_left', -1.5, 42, 'US', FALSE, TRUE),
('cbsnews.com', 'CBS News', 2, 'lean_left', -1.0, 46, 'US', FALSE, TRUE),
('abcnews.go.com', 'ABC News', 2, 'lean_left', -1.0, 46, 'US', FALSE, TRUE),
('nbcnews.com', 'NBC News', 2, 'lean_left', -1.5, 44, 'US', FALSE, TRUE),
('bloomberg.com', 'Bloomberg', 2, 'lean_left', -0.5, 50, 'US', TRUE, TRUE),
('latimes.com', 'LA Times', 2, 'lean_left', -2.0, 44, 'US', TRUE, TRUE),
('chicagotribune.com', 'Chicago Tribune', 2, 'lean_left', -1.0, 42, 'US', TRUE, TRUE),
('theatlantic.com', 'The Atlantic', 2, 'lean_left', -2.5, 48, 'US', TRUE, TRUE),
('slate.com', 'Slate', 2, 'left', -3.5, 40, 'US', FALSE, TRUE),
('motherjones.com', 'Mother Jones', 2, 'left', -4.5, 40, 'US', FALSE, TRUE),
('time.com', 'Time', 2, 'lean_left', -1.0, 44, 'US', FALSE, TRUE),

-- Right / Lean Right
('washingtonexaminer.com', 'Washington Examiner', 2, 'lean_right', 2.5, 38, 'US', FALSE, TRUE),
('dailycaller.com', 'Daily Caller', 2, 'right', 4.0, 34, 'US', FALSE, TRUE),
('forbes.com', 'Forbes', 2, 'lean_right', 1.0, 44, 'US', FALSE, TRUE),
('cnbc.com', 'CNBC', 2, 'center', 0.5, 46, 'US', FALSE, TRUE),
('nationalreview.com', 'National Review', 2, 'right', 4.5, 38, 'US', FALSE, TRUE),
('theamericanconservative.com', 'The American Conservative', 2, 'right', 3.5, 40, 'US', FALSE, TRUE),
('reason.com', 'Reason', 2, 'lean_right', 2.0, 42, 'US', FALSE, TRUE),
('spectator.us', 'The Spectator', 2, 'right', 3.5, 38, 'US', FALSE, TRUE),
('nypost.com', 'New York Post', 2, 'lean_right', 3.0, 36, 'US', FALSE, TRUE),
('oann.com', 'One America News', 2, 'right', 6.0, 26, 'US', FALSE, TRUE),
('thefederalist.com', 'The Federalist', 2, 'right', 4.5, 34, 'US', FALSE, TRUE),
('theblaze.com', 'The Blaze', 2, 'right', 4.0, 32, 'US', FALSE, TRUE),
('townhall.com', 'Townhall', 2, 'right', 5.0, 30, 'US', FALSE, TRUE),
('redstate.com', 'RedState', 2, 'right', 5.0, 28, 'US', FALSE, TRUE);

-- Verify inserts
SELECT
  tier,
  political_lean,
  COUNT(*) AS outlet_count,
  COUNTIF(is_paywalled) AS paywalled_count
FROM `pointluna-493214.sandbox.source_registry`
WHERE active = TRUE
GROUP BY tier, political_lean
ORDER BY tier, political_lean;
