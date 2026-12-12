# crust-punk-recsys

Monorepo for the crust punk recommendation system: metadata scrapers,
audio/tag ML pipeline, API server, and the web client that does
client-side audio feature extraction.

## Structure

```
crust-punk-recsys/
├── pyproject.toml              # uv workspace root (Python services)
├── package.json                # pnpm workspace root (JS apps)
├── pnpm-workspace.yaml
├── services/
│   ├── scrapers/                # MusicBrainz / Discogs / Last.fm clients
│   │   ├── pyproject.toml
│   │   └── src/scrapers/
│   │       ├── musicbrainz_client.py
│   │       ├── discogs_client.py
│   │       ├── lastfm_client.py
│   │       └── fetch_all.py
│   ├── ml-pipeline/              # feature extraction, embeddings, index, two-tower model
│   │   ├── pyproject.toml
│   │   └── src/ml_pipeline/
│   └── api/                      # FastAPI server
│       ├── pyproject.toml
│       ├── src/api/
│       │   ├── config.py
│       │   ├── database.py
│       │   └── main.py
│       └── tests/
├── compose.yaml                  # Local PostgreSQL
├── apps/
│   └── web/                      # Svelte app: essentia.js client-side extraction, UMAP/D3 similarity map
│       ├── package.json
│       └── src/extractFeatures.js
└── data/
    ├── raw_metadata/              # scraper output (gitignored)
    └── processed/                 # cached feature vectors / trained index (gitignored)
```

Why this split: `services/*` are independent Python packages (each with
its own dependencies) tied together by a single **uv workspace**, so you
install once at the root and every service shares a lockfile but keeps
its own dependency list. `apps/web` is a separate **pnpm workspace** for
the JS/browser side, since it has nothing to do with the Python
dependency graph.

## Install

### Prerequisites
- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Node.js 20+
- [`pnpm`](https://pnpm.io/) — `npm install -g pnpm`

### 1. Python services (scrapers, ml-pipeline, api)

From the repo root:

```bash
uv sync
```

This reads the root `pyproject.toml` workspace config, installs all
three services and their combined dependencies into a single `.venv`,
and creates a lockfile (`uv.lock`).

**Note on `essentia`:** it's a C++ library with Python bindings and can
be finicky to install via plain pip on some systems (missing system
libs like `libyaml`, `fftw`, `taglib` are common culprits). If `uv sync`
fails specifically on `essentia`, install system dependencies first:

```bash
# Debian/Ubuntu
sudo apt-get install build-essential libyaml-dev libfftw3-dev \
  libavcodec-dev libavformat-dev libavutil-dev libavresample-dev \
  libsamplerate0-dev libtag1-dev libchromaprint-dev

# macOS (Homebrew)
brew install libyaml fftw ffmpeg libsamplerate taglib chromaprint
```
Then re-run `uv sync`.

Activate the environment when running scripts directly:

```bash
source .venv/bin/activate   # macOS/Linux
.venv\Scripts\activate      # Windows
```

Or just prefix commands with `uv run`, which handles activation for you:

```bash
uv run --package scrapers python services/scrapers/src/scrapers/fetch_all.py "Amebix"
uv run --package scrapers python services/scrapers/src/scrapers/extract_audio_metadata.py data/audio/test.mp3
uv run --package scrapers python services/scrapers/src/scrapers/build_music_library.py ~/Music --output music_library.json
uv run --package api uvicorn api.main:app --reload --app-dir services/api/src
```

`extract_audio_metadata.py` prints normalized track tags and technical audio
properties as JSON, ready to use as input when looking up a track in configured
music metadata APIs. Pass `--output metadata.json` to save the JSON instead.
`build_music_library.py` recursively scans a music folder and writes all
supported tracks into one JSON file grouped by album artist and album tags.
Tracks without album tags are grouped using their containing folder name.
Unreadable audio files are listed in the JSON `errors` array.
Enrich a generated catalog with album and track metadata from MusicBrainz,
Discogs, and Last.fm while keeping its `albums`/`tracks` organization:

```bash
uv run --package scrapers python services/scrapers/src/scrapers/fetch_all.py --library music_library.json --verbose
```

This writes `music_library_enriched.json` beside the input. Metadata is added
under each album's and track's `sources` object. `--verbose` shows progress and
source lookup status. Individual MusicBrainz and Last.fm track searches are
disabled by default; add `--per-track` to enable them (this takes longer). Use
`--output` to choose a different destination. Album lookups from MusicBrainz,
Discogs, and Last.fm run concurrently.

### 2. Web app (Svelte + essentia.js)

```bash
pnpm install
pnpm dev:web
```

This installs `apps/web`'s dependencies (Svelte, essentia.js, Meyda,
D3, Plotly) and starts the Vite dev server.

### 3. PostgreSQL and environment variables

Copy the example environment file and start PostgreSQL:

```bash
cp .env.example .env
docker compose up -d postgres
```

The default `DATABASE_URL` connects the API to this local database. Change
it in `.env` to use another PostgreSQL instance. Add scraper credentials
to the same `.env` file as needed:

```dotenv
DISCOGS_TOKEN=your_token_here
LASTFM_API_KEY=your_key_here
LASTFM_API_SECRET=your_secret_here
```

MusicBrainz needs no key, just a descriptive User-Agent — edit the
`CONTACT` email constant in `services/scrapers/src/scrapers/musicbrainz_client.py`.

The API reads `DATABASE_URL` from the process environment or the root
`.env` file. SQLAlchemy's async session dependency is available for API
routes, and `/health/db` checks that PostgreSQL is reachable. The basic
`/health` endpoint is independent of database availability.

Run API tests with `uv run --package api --group dev pytest services/api/tests`.

### Streaming audio over Tailscale

Put audio files in `data/audio/`; the API serves supported audio files from
`/audio/{filename}` and supports HTTP byte-range requests for seeking and
streaming. Set `AUDIO_DIR` to use a different local directory when running the
API outside Docker.

To run the API on your tailnet, add a Tailscale auth key to `TAILSCALE_AUTHKEY`
in `.env`, then start the API and its Tailscale sidecar:

```bash
docker compose up --build api
```

The API is available locally at `http://localhost:8000` and on your tailnet at
`http://dislib-api:8000` (or the device's Tailscale IP). The audio directory
is mounted read-only in the API container; files remain on the host. Keep the
Tailscale auth key private. The container requires access to `/dev/net/tun`
and the `NET_ADMIN`/`SYS_MODULE` capabilities.

## Typical workflow

1. `uv run --package scrapers python services/scrapers/src/scrapers/fetch_all.py "Band A" "Band B"` → writes JSON to `raw_metadata/`
2. `uv run --package ml-pipeline python services/ml-pipeline/src/ml_pipeline/reconcile_metadata.py raw_metadata/band_a.json` → writes `band_a_reconciled.json` and `band_a_tag_aliases.json` to `raw_metadata/`
3. Run the ml-pipeline scripts to extract audio features, build tag embeddings, and construct the similarity index → writes to `data/processed/`
4. `uv run --package api uvicorn api.main:app --reload --app-dir services/api/src` → serves recommendations
5. `pnpm dev:web` → web client for uploads + similarity visualization, talking to the API
