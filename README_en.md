# Phiro Mock API

The mock backend for the Phiro frontend test: 10,000 assets (cursor pagination, filters,
search), a 360° viewer (36 frames for every asset) and simulated long-running jobs.

## Run it (Docker)

You need Docker Desktop

1. Download the image library ZIP from Google Drive: `https://drive.google.com/drive/u/0/folders/1-ndtBh9LZIKL2LDPncBwklS6FVm91qzO`
2. Extract it into this root folder, so that `./assets/manifest.json` exists
   (`./assets` holds about 3,000 PNGs, `manifest.json` and `frames/`).
3. Start the API:

   docker compose up --build -d

4. Open http://localhost:8000/docs for the full API documentation.
   Health check: http://localhost:8000/health returns `{"status": "ok", "assets_loaded": 10000}`.

Port 8000 already in use? Start with another port: `API_PORT=8001 docker compose up -d`
(PowerShell: `$env:API_PORT=8001; docker compose up -d`).

Stop it: `docker compose down`.

### Rebuild after a code change

The image holds the code from build time, so a running container does not pick up new code. After every
code change:

```bash
docker compose up --build -d                        # rebuild the image and replace the old container
docker compose build --no-cache && docker compose up -d   # still old code? rebuild without the cache
docker compose logs -f                              # follow the logs
```

`./assets` is mounted read-only into the container, so changing images needs no rebuild, only
`docker compose restart`.

## Run without Docker (development)

You need [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 if it is missing.

```bash
cp .env.example .env                       # ASSET_DIR=./assets
uv run uvicorn app.main:app --reload       # http://localhost:8000, reloads on code changes
```

Stop it with `Ctrl+C`. Do not run it next to the Docker container on port 8000; add `--port 8001` if needed.

## Tests and checks

```bash
uv run --group dev pytest
uv run --group dev ruff check .
uv run --group dev ruff format --check .
```

Tests build a small temporary image library and do not need `./assets`. The tests against the real
library run on their own when `./assets/manifest.json` exists.

## Endpoints

| Endpoint                                             | What it does                                                     |
| ---------------------------------------------------- | ---------------------------------------------------------------- |
| `GET /api/assets?cursor=&limit=&project=&status=&q=` | One page of assets, newest first, with `next_cursor` and `total` |
| `GET /api/assets/{asset_id}`                         | One asset by id, same fields as a list item (404 if unknown)     |
| `GET /api/products/{asset_id}/frames`                | The 36 frames of an asset's 360° view                            |
| `GET /api/jobs`                                      | All jobs the service keeps, newest first, with their `label`     |
| `POST /api/jobs`                                     | Starts a simulated long-running job (about 60 s)                 |
| `GET /api/jobs/{job_id}`                             | Status and progress of a job                                     |
| `POST /api/jobs/{job_id}/cancel`                     | Cancels a queued or running job                                  |
| `GET /api/jobs/{job_id}/events`                      | Job status as Server-Sent Events                                 |
| `GET /img/...`                                       | Images (URLs come from the API responses)                        |

`/docs` has every field, parameter and error.

## Things your frontend should handle

- **Paging with `next_cursor`.** Each page gives you a `next_cursor`, a bookmark for the next
  page. Send it back as `?cursor=` to get the next page; don't change it or build your own.
  Keep the same filters: when the filters or the search change, start again without a cursor.
  `next_cursor: null` means there are no more pages.
- **Slow responses.** Add `?delay=<ms>` to any `/api` request to simulate latency.
- **Rate limit:** 120 requests per minute per IP on `/api/*`. Over the limit you get
  429 with a `Retry-After` header (seconds). Images are not limited.
- **Errors** always look like `{"error": {"code": "...", "message": "..."}}`.
- **Images** are cached by the browser for a year; every asset and frame has its own URL.

## Troubleshooting

- **The container stops at once, and `docker compose logs` says "Image library not found" or
  "manifest.json not found":** the ZIP is not extracted into `./assets`.
  Check that `./assets/manifest.json` exists (not `./assets/assets/...`).
- **`unhealthy` or no connection:** check `docker compose ps` and `docker compose logs`.
