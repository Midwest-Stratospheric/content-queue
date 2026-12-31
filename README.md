# Aerostratospheric Automated Content Queue

Free, Grok-independent, **zero-secrets** 12-month automated publishing pipeline for [www.aerostratospheric.com](https://www.aerostratospheric.com).

## Pull-Based Architecture (No Manual GitHub Secrets)

No FTP credentials or API tokens are stored in GitHub. Instead, the pipeline uses a verified pull model:

1. **Daily GitHub Action (`.github/workflows/daily-publish.yml`)** runs at **7:00 AM Central (13:00 UTC)** using only GitHub's built-in `GITHUB_TOKEN`:
   - Renders all due Markdown items in `queue/` (`publish_date <= today`) into `dist/<slug>.html` using `templates/article.html` (canonical on `www`, Return Home link, `/js/site-a11y-translate.js?v=20261230search`, RSS/Atom autodiscovery, Article + BreadcrumbList + FAQPage JSON-LD, and automatic reciprocal Related links).
   - Generates a unique 1200x630 Open Graph share image (`dist/images/og/<slug>.jpg`) via `og/card.py` branded `aerostratospheric.com`.
   - Builds sitewide and per-hub RSS 2.0 + Atom 1.0 feeds covering both existing site pages (`data/existing-pages.json`) and published queue articles.
   - Writes `dist/manifest.json` with SHA-256 checksums for every file, commits `dist/` to `main`, and pings `https://www.aerostratospheric.com/api/content-pull.php?sha=<commit_sha>`.
   - Pings IndexNow (`https://api.indexnow.org/indexnow`) for instant search indexing.
2. **Server-Side Pull Endpoint (`/api/content-pull.php`)**:
   - Verifies the latest `main` commit SHA directly against the public GitHub API (`api.github.com/repos/Midwest-Stratospheric/content-queue/commits/main`).
   - Downloads `manifest.json` and files **only** from `raw.githubusercontent.com/Midwest-Stratospheric/content-queue/<verified_sha>/dist/`.
   - Enforces a strict path allowlist (no `..`, only new queue `.html` articles, `images/og/*.jpg`, and allowlisted RSS/Atom feeds), verifies every file's SHA-256 checksum before atomic rename, never overwrites pre-existing non-queue pages, and never deletes files.
   - Safely merges new entries into live `/sitemap.xml` and `/search-index.json` with file locking (`flock`).
   - Idempotent, rate-limited, and logged to `/data/content-pull.log`.
3. **Server-Side Fallback Trigger**:
   - Even if the GitHub Action ping ever fails, `/js/site-a11y-translate.js` sends a lightweight once-per-day visitor beacon (`/api/content-pull.php?beacon=1`). If a pull already ran within 12 hours, the server returns `204 No Content` immediately; otherwise it pulls the latest verified commit automatically.

## Live RSS & Atom Feeds

- Sitewide RSS 2.0: `https://www.aerostratospheric.com/feed.xml`
- Sitewide Atom 1.0: `https://www.aerostratospheric.com/atom.xml`
- Space Program RSS: `https://www.aerostratospheric.com/feeds/space.xml`
- Stratosphere & Flight Ops RSS: `https://www.aerostratospheric.com/feeds/stratosphere.xml`
- Open Data & UOGW RSS: `https://www.aerostratospheric.com/feeds/data.xml`
- xBioNexus & Biologics RSS: `https://www.aerostratospheric.com/feeds/biologics.xml`
- STEM, Academy & Ham Radio RSS: `https://www.aerostratospheric.com/feeds/stem.xml`
- Knowledge Base & Guides RSS: `https://www.aerostratospheric.com/feeds/kb.xml`

## Queue & 365-Day Calendar

- `queue/`: First **90 days (180 articles, 2 per day)** from `2026-12-31` through `2027-03-30`.
- `CALENDAR-365.md` & `calendar-365.json`: Full **365-day topic calendar (730 items)** through `2027-12-30`.
