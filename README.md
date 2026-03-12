# Finance Visual News Agent 🗞️📈

A production-minded, end-to-end **Python AI automation pipeline** that scrapes finance news from multiple sources, generates professional Reuters-style headlines using an LLM, creates finance-themed images, and stores structured output bundles — all orchestrated via **FastMCP (Model Context Protocol)**.

---

## Architecture Overview

```
Scheduler / Manual Run
        │
        ▼
  FastMCP Agent (MCP Server)
        │
  ┌─────┴─────────────────────────────┐
  │        run_full_pipeline          │
  └──────────────┬────────────────────┘
                 │
    ┌────────────▼────────────┐
    │   scrape_finance_news   │  RSS + Web scraping
    └────────────┬────────────┘
    ┌────────────▼────────────┐
    │     clean_articles      │  HTML strip, boilerplate removal
    └────────────┬────────────┘
    ┌────────────▼────────────┐
    │  deduplicate_articles   │  URL/title/content hash + fuzzy
    └────────────┬────────────┘
    ┌────────────▼────────────┐
    │   filter_new_articles   │  Cap to MAX_ARTICLES_PER_RUN
    └────────────┬────────────┘
          ┌──────┴──────────────────────── (per article)
    ┌─────▼──────────┐
    │summarize_article│  LLM (Groq / OpenRouter / Ollama)
    └─────┬──────────┘
    ┌─────▼──────────┐
    │generate_headline│  LLM → Reuters-style headline
    └─────┬──────────┘
    ┌─────▼──────────────┐
    │ build_image_prompt  │  Keyword-enriched SD prompt
    └─────┬──────────────┘
    ┌─────▼──────────┐
    │ generate_image  │  HuggingFace API or Pillow fallback
    └─────┬──────────┘
    ┌─────▼──────────┐
    │save_news_package│  Structured output folder
    └─────┬──────────┘
    ┌─────▼───────────────────┐
    │mark_article_processed   │  SQLite state DB
    └─────────────────────────┘
```

---

## What is MCP?

**Model Context Protocol (MCP)** is an open standard (by Anthropic) that allows AI models to call structured **tools** via a client-server protocol. This project uses **FastMCP** — a Python library that makes it trivial to build MCP servers:

```python
from fastmcp import FastMCP

mcp = FastMCP("Finance Visual News Agent")

@mcp.tool()
def scrape_finance_news(inp: ScrapeInput) -> list[dict]:
    ...

mcp.run()  # Starts the MCP server
```

Any MCP-compatible client (Claude Desktop, custom agents, etc.) can then call these tools.

---

## Project Structure

```
finance-visual-news-agent/
├── main.py                      # Unified CLI entry point
├── requirements.txt
├── .env.example                 # ← Copy to .env and fill in keys
│
├── mcp_server/
│   ├── server.py                # FastMCP server — all tools registered here
│   └── tools/
│       ├── scrape.py            # scrape_finance_news tool
│       ├── clean.py             # clean_articles tool
│       ├── dedup.py             # deduplicate_articles, filter_new_articles tools
│       ├── summarize.py         # summarize_article tool
│       ├── headline.py          # generate_headline tool
│       ├── image_prompt.py      # build_image_prompt tool
│       ├── image_gen.py         # generate_image tool
│       ├── storage.py           # save_news_package tool
│       └── pipeline.py         # run_full_pipeline tool
│
├── core/
│   ├── config.py               # Environment config loader
│   ├── logger.py               # Dual console+file logger
│   ├── utils.py                # Date, JSON, file helpers
│   ├── hashing.py              # URL, content, title hashing
│   ├── text_utils.py           # Text normalisation and cleaning
│   ├── llm_client.py           # Multi-provider LLM client
│   ├── image_client.py         # Image generation + Pillow fallback
│   └── state_manager.py        # SQLite persistent state
│
├── scripts/
│   ├── run_pipeline.py         # Standalone CLI pipeline runner
│   └── test_sources.py         # News source diagnostics
│
├── data/
│   ├── raw_articles/
│   ├── cleaned_articles/
│   ├── processed/
│   └── state/
│       └── processed_articles.db   # SQLite deduplication DB
│
└── outputs/
    └── YYYY-MM-DD/
        └── article_001/
            ├── raw.json
            ├── cleaned.json
            ├── summary.txt
            ├── headline.txt
            ├── image_prompt.txt
            ├── image.png
            └── metadata.json
```

---

## Setup

### 1. Clone / Navigate to the project

```bash
cd finance-visual-news-agent
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
copy .env.example .env   # Windows
# or
cp .env.example .env     # Linux/Mac
```

Then edit `.env` and fill in your API keys.

---

## Environment Variables

| Variable | Description | Required |
|---|---|---|
| `LLM_PROVIDER` | `groq` / `openrouter` / `ollama` | Yes |
| `GROQ_API_KEY` | Groq API key (free tier available) | If using Groq |
| `GROQ_MODEL` | Groq model name (default: `llama3-8b-8192`) | No |
| `OPENROUTER_API_KEY` | OpenRouter API key | If using OpenRouter |
| `OPENROUTER_MODEL` | OpenRouter model | No |
| `IMAGE_PROVIDER` | `huggingface` / `pillow` | No |
| `HF_API_KEY` | HuggingFace Inference API key | If using HuggingFace |
| `MAX_ARTICLES_PER_RUN` | Max articles per pipeline run | No (default: 10) |
| `DRY_RUN` | `true` = scrape only, no LLM/image | No |
| `ENABLED_SOURCES` | Comma-sep source list | No |

### Getting a Free Groq API Key

1. Go to [https://console.groq.com/](https://console.groq.com/)
2. Sign up for free
3. Create an API key
4. Paste it into `.env` as `GROQ_API_KEY`

---

## Running the Pipeline

### Option A — Direct CLI (recommended for getting started)

```bash
# Full pipeline
python main.py

# Dry run (scraping only — no LLM or image calls)
python main.py pipeline --dry-run

# Limit to 5 articles
python main.py pipeline --max-articles 5

# Only specific sources
python main.py pipeline --sources yahoo_finance reuters

# Using the scripts/ runner directly
python scripts/run_pipeline.py --max-articles 3
```

### Option B — MCP Server + Client

Start the server:
```bash
python main.py server
# or
python mcp_server/server.py
```

The server exposes all tools over MCP. You can then connect any MCP-compatible client.

### Testing Sources

```bash
python main.py test
# or
python scripts/test_sources.py --source reuters
```

### View Processing Status

```bash
python main.py status
```

---

## MCP Tool Reference

| Tool | Input | Output |
|---|---|---|
| `scrape_finance_news` | sources, max_per_source | `list[dict]` raw articles |
| `clean_articles` | articles | `list[dict]` cleaned articles |
| `deduplicate_articles` | articles | `list[dict]` unique articles |
| `filter_new_articles` | articles, max_articles | `list[dict]` capped unique |
| `summarize_article` | article dict | `str` summary |
| `generate_headline` | summary | `str` headline |
| `build_image_prompt` | headline, source | `str` image prompt |
| `generate_image` | prompt, headline, source, output_path | `str` image path |
| `save_news_package` | raw, cleaned, summary, headline, prompt, image_path | `str` output dir |
| `mark_article_processed` | url, hashes, metadata | `str` confirmation |
| `run_full_pipeline` | sources, max_articles, dry_run | `dict` stats + results |

---

## Deduplication

The pipeline uses **4 deduplication strategies** to prevent reprocessing articles:

1. **URL Hash** — normalised URL is hashed with MD5 and checked against SQLite
2. **Content Hash** — SHA-256 of normalised article body text
3. **Title Hash** — MD5 of normalised (lowercase, de-punctuated) title
4. **Fuzzy Title Similarity** — RapidFuzz `token_sort_ratio` with 85% threshold for near-duplicates within the same batch

All hashes are stored in `data/state/processed_articles.db` and loaded into memory at the start of each run for fast O(1) lookup.

---

## Image Generation & Fallback

**Primary**: HuggingFace Inference API (Stable Diffusion 2.1)
- Requires `HF_API_KEY` in `.env`
- Set `IMAGE_PROVIDER=huggingface`

**Mandatory Fallback** (Pillow — always works, no API key needed):
- Automatically activated when HuggingFace fails
- Renders a 1024×576 finance-themed image with:
  - Dark business colour palette (deep navy background)
  - Subtle financial chart lines
  - Bloomberg-terminal style grid overlay
  - Headline text overlay
  - Source attribution bar

The pipeline **never fails due to image generation issues**.

---

## News Sources

| ID | Source | Type |
|---|---|---|
| `yahoo_finance` | Yahoo Finance | RSS |
| `reuters` | Reuters Business | RSS |
| `economic_times` | Economic Times Markets | RSS |
| `moneycontrol` | MoneyControl | RSS |

---

## Output Example

After a successful run:

```
outputs/
  2024-01-15/
    article_001/
      raw.json          ← scraped article as-is
      cleaned.json      ← normalised article
      summary.txt       ← 2-3 sentence LLM summary
      headline.txt      ← "Fed Raises Rates by 25 Basis Points Amid Inflation"
      image_prompt.txt  ← full Stable Diffusion prompt
      image.png         ← generated finance image
      metadata.json     ← full processing metadata
```

---

## 🟢 Beginner Guide: Running Locally on Windows (Step-by-Step)

New to Python? Follow these steps exactly.

---

### Step 1 — Check Python is Installed

Open **Command Prompt** (`Win + R` → type `cmd` → press Enter) and run:

```bash
python --version
```

You should see `Python 3.10.x` or higher.
If you get an error, download Python from [https://python.org/downloads](https://python.org/downloads)
and tick **"Add Python to PATH"** during the installer.

---

### Step 2 — Navigate to the Project Folder

```bash
cd d:\NewsAgent\finance-visual-news-agent
```

---

### Step 3 — Install All Dependencies

```bash
pip install -r requirements.txt
```

Wait for it to finish (may take a minute). You'll see packages being downloaded.

---

### Step 4 — Set Up Your API Key

**4a.** Create your config file from the template:

```bash
copy .env.example .env
```

**4b.** Open it in Notepad:

```bash
notepad .env
```

**4c.** Get a free Groq API key:
1. Go to 👉 [https://console.groq.com](https://console.groq.com)
2. Sign up (free, no credit card needed)
3. Click **"Create API Key"** and copy it

**4d.** In Notepad, find this line:
```
GROQ_API_KEY=your_groq_api_key_here
```
Replace `your_groq_api_key_here` with your actual key. Save the file (`Ctrl + S`).

---

### Step 5 — Test That News Sources Are Reachable

```bash
python main.py test
```

You should see `✓ OK` for each news source.

---

### Step 6 — Do a Dry Run First (Safe — No API Calls)

```bash
python main.py pipeline --dry-run
```

This scrapes articles **without** calling the LLM or generating images — good for verifying everything works before using your API key.

---

### Step 7 — Run the Full Pipeline

```bash
python main.py
```

The pipeline will:
1. Scrape finance news from 4 sources
2. Clean and deduplicate articles
3. Generate summaries + headlines (via Groq)
4. Generate images (Pillow local renderer — no image API key needed)
5. Save everything to the `outputs/` folder

---

### Step 8 — View Your Results

Open the output folder:

```
d:\NewsAgent\finance-visual-news-agent\outputs\2026-03-12\
```

Each article gets a folder like `article_001\`, `article_002\` etc., containing:

| File | Contents |
|---|---|
| `headline.txt` | AI-generated Reuters-style headline |
| `summary.txt` | 2-3 sentence summary |
| `image.png` | Finance-themed generated image |
| `cleaned.json` | Full article text |
| `metadata.json` | All processing metadata |

---

### Quick Command Reference

| What you want | Command |
|---|---|
| Full pipeline | `python main.py` |
| Scrape only (no AI) | `python main.py pipeline --dry-run` |
| Process only 3 articles | `python main.py pipeline --max-articles 3` |
| Specific sources only | `python main.py pipeline --sources yahoo_finance reuters` |
| Test source connectivity | `python main.py test` |
| Show DB stats | `python main.py status` |
| Start MCP server | `python main.py server` |

---

### Common Problems & Fixes

| Problem | Fix |
|---|---|
| `pip` not found | Use `python -m pip install -r requirements.txt` |
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` first |
| LLM error / empty output | Check `GROQ_API_KEY` is correct in `.env` |
| No articles scraped | Run `python main.py test` to check internet/source access |
| `python` not recognised | Reinstall Python and tick "Add to PATH" |
