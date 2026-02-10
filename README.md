# Vibecode

Vibecode is a beginner-friendly Python project that collects internship/externship/research opportunities and filters them for:

- non-U.S.-citizen friendliness
- high school eligibility
- clear requirements and deadlines

It saves results to **both**:
- `vibecode_results.csv`
- `vibecode.db` (SQLite)

---

## 1) Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
```

This project runs with Python standard library only (using mock data by default).

If you want to add real web scraping later, install:

```bash
pip install beautifulsoup4 requests
```

## 2) Run

```bash
python3 vibecode.py
```

After running, you should see a summary in the terminal and output files in the project folder.

---

## What the script does

1. Collects source records (currently mock data).
2. Normalizes each record into a common schema (`Opportunity`).
3. Applies strict filtering:
   - excludes explicit U.S.-citizen-only opportunities
   - includes clear inclusive phrases
   - excludes degree-required roles unless clearly open to high school students
   - prioritizes remote/hybrid and research/lab/nonprofit opportunities
4. Saves filtered results to CSV and SQLite.
5. Upserts into SQLite so weekly reruns update existing opportunities.

---

## Weekly rerun workflow

You can run this weekly using cron, GitHub Actions, or any scheduler:

```bash
python3 vibecode.py
```

Because SQLite uses an upsert on `(title, source_url)`, existing records are refreshed instead of duplicated.

---

## How to add new sources later

Open `vibecode.py` and update `run_pipeline()`.

### Option A: Add mock/sample data quickly
Add dictionaries to `fetch_mock_sources()` with keys:
- `title`
- `organization`
- `field`
- `description`
- `requirements_raw`
- `citizenship_info`
- `grade_eligibility`
- `location`
- `application_deadline`
- `source_url`

### Option B: Add real scraping source with BeautifulSoup
Create a new scraper function using `requests + bs4` and return a list of dictionaries in the same schema as above.

Best practices:
- Keep scraping public pages only
- Respect robots/terms of service
- Add delays/rate limiting
- Use clear user-agent
- Handle errors gracefully

Then in `run_pipeline()`, append scraped records:

```python
raw_records.extend(scrape_your_source("https://example.edu/opportunities"))
```

---

## High-school-only filter

Use this function from the script:

```python
filter_high_school_eligible(opportunities)
```

It returns opportunities marked `high school` / `both` or those whose requirements mention high school eligibility.
