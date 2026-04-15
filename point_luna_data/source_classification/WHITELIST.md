# Point Luna — Source Whitelist

**Last updated**: 2026-04-14

---

## Overview

This whitelist defines the 72 trusted news sources for Point Luna's production pipeline.

**Total**: 72 sources (59 news + 13 state media)

All bias ratings from **AllSides.com** (credible third-party ratings), not LLM-generated.

---

## By Bias Category (Non-State Media)

| Bias | Count | Examples |
|------|-------|----------|
| **L** (Left) | 10 | The New Yorker, Vox, Slate, Salon, HuffPost, Mother Jones, MSNBC, Vice |
| **CL** (Center-Left) | 17 | NYT, WaPo, CNN, NBC, ABC, CBS, NPR, PBS, Politico, The Atlantic, ProPublica, LAist |
| **C** (Center) | 19 | WSJ, AP, Reuters, BBC, Bloomberg, Axios, The Hill, Newsweek, TIME, USA Today, CNBC, Financial Times |
| **CR** (Center-Right) | 2 | Washington Examiner, NY Post |
| **R** (Right) | 11 | Fox News, Breitbart, Daily Caller, The Blaze, Townhall, National Review, The Federalist, Daily Wire, OAN, Epoch Times, Daily Mail |

---

## Major US Outlets (All Included)

### Broadcast Networks ✅
- Fox News (R)
- CNN (CL)
- MSNBC (L)
- NBC News (CL)
- ABC News (CL)
- CBS News (CL)
- NPR (CL)
- PBS (CL)

### Print/Digital Flagship ✅
- New York Times (CL)
- Washington Post (CL)
- Wall Street Journal (C)
- USA Today (C)
- Los Angeles Times (CL)
- Chicago Tribune (C)
- New York Post (CR)
- Washington Examiner (CR)

### Wire Services ✅
- Associated Press (C) - AGGREGATOR
- Reuters (C) - AGGREGATOR

### Digital ✅
- Axios (C)
- Politico (CL)
- The Hill (C)
- Breitbart (R)
- Daily Caller (R)
- The Blaze (R)
- Daily Wire (R)
- Vox (L)
- Slate (L)
- Salon (L)

---

## State Media (13 sources - tracked separately)

### Russia (4)
- RT (Russia Today)
- Sputnik
- TASS
- RIA Novosti

### China (4)
- Xinhua
- CGTN
- China Daily
- Global Times

### Iran (5)
- Press TV
- Tasnim News
- Mehr News
- IRNA

**State media is NOT included in L/R bias scoring.** These are tracked separately to show narrative divergence (e.g., "Russia says X, but Western outlets report Y").

---

## Aggregators (3 sources)

These outlets syndicate at massive scale. Count as **1 source per story** for bias scoring:

1. **iHeart Radio** - ~850 US radio station websites
2. **Associated Press** - Wire service syndicated everywhere
3. **Reuters** - Wire service syndicated everywhere

---

## Parent-Only Policy

**All 72 sources are parent outlets.** Affiliates roll up to their parent:

| Parent | Affiliates Included |
|--------|-------------------|
| NPR | All NPR affiliates (WBUR, KQED, WNYC, etc.) count as NPR |
| Fox News | All Fox affiliates (Fox 5 DC, Fox 11 LA, etc.) count as Fox News |
| NBC News | All NBC affiliates count as NBC News |
| ABC News | All ABC affiliates count as ABC News |
| CBS News | All CBS affiliates count as CBS News |

This prevents double-counting when Fox 5, Fox 11, and Fox 32 all cover the same story.

---

## Paywalled Sources (6 total)

These outlets have paywalls that prevent full article scraping:

1. New York Times (CL)
2. Washington Post (CL)
3. Wall Street Journal (C)
4. Financial Times (C)
5. The New Yorker (L)
6. The Atlantic (CL)

**Pipeline handling**: Skip article scraping, use headlines + GDELT metadata only.

---

## Blacklist (Not Included)

- **Entertainment** (Bleeding Cool, Bored Panda, etc.)
- **Fake local paper networks** (austinglobe.com, heraldglobe.com, etc.)
- **Pure aggregators with no editorial value** (zazoom.it, wn.com)
- **SEO spam domains**
- **UK local paper networks** (index.hr, malverngazette.co.uk, surreycomet.co.uk, etc.)

---

## Data Sources

| Source | Count | Notes |
|--------|-------|-------|
| AllSides 2019 | 50 | Credible third-party bias ratings |
| Manual State Media | 13 | State-controlled outlets |
| Manual Supplements | 9 | Canadian/international outlets not in AllSides |

---

## Pipeline Integration

```python
import json

# Load registry
with open('source_classification/source_registry.json', 'r') as f:
    registry = json.load(f)

# Check if domain is whitelisted
domain = "foxnews.com"
if domain in registry:
    source = registry[domain]
    print(f"Outlet: {source['outlet_name']}")
    print(f"Bias: {source['lean']}")
    print(f"Aggregator: {source['aggregator']}")
    print(f"State media: {source['state_media']}")
    print(f"Paywall: {source['paywall']}")
else:
    print("Not whitelisted - drop this article")
```

---

## Outlet Selection Buckets

For story generation, outlets are grouped into 5 buckets:

```python
OUTLET_BUCKETS = {
    "US_LEFT": ["msnbc.com", "cnn.com", "npr.org", "nytimes.com", "washingtonpost.com", ...],
    "US_CENTER": ["apnews.com", "reuters.com", "axios.com", "politico.com", "bloomberg.com", ...],
    "US_RIGHT": ["foxnews.com", "wsj.com", "nypost.com", "washingtonexaminer.com", "breitbart.com", ...],
    "WESTERN_INTL": ["bbc.com", "theguardian.com", "aljazeera.com", "cbc.ca", "dw.com", ...],
    "STATE_MEDIA": ["rt.com", "cgtn.com", "presstv.ir", "xinhuanet.com", "tass.com", ...]
}
```

**Story pipeline**: Select 1 outlet per bucket (5 total per story).

---

## GDELT Coverage Validation

**7-day GDELT sample** (April 7-14, 2026):
- Total articles: 10,000
- Unique domains: 1,858
- **Whitelisted articles: 3,046 (30.5%)**
- Whitelisted domains present: ~25 of 72 sources

**Coverage breakdown**:
- iHeart: 2,897 articles (29% of all data - validates aggregator strategy)
- Al Jazeera: 46 articles
- RIA Novosti: 26 articles
- Other whitelisted sources: long tail

**70% non-whitelisted** is expected:
- UK local paper networks (index.hr, malverngazette, etc.)
- Italian aggregators (zazoom.it, wn.com)
- SEO spam (businessdailynetwork.com)
- Foreign language outlets (birgun.net)

---

## Version History

- **v1.0** — April 2026 — Initial list built from AllSides 2019 + manual state media
- **v1.1** — April 2026 — Added paywall flags, consolidation from 3 docs into 1

---

## Next Steps

1. ✅ Whitelist complete (72 sources)
2. ✅ Validation complete (30.5% GDELT coverage)
3. ⏳ Implement blacklist filtering in GDELT ingestion SQL
4. ⏳ Add US local TV affiliate detection (cbs2iowa.com → cbsnews.com)
5. ⏳ Contact AllSides for 2024-2026 updated data (if budget allows)
