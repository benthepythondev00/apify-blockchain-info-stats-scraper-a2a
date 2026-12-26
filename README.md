# Blockchain Info Stats A2A Agent — Bitcoin price, hash rate and difficulty via A2A

This repository is a self-hostable [Agent-to-Agent (A2A) protocol v1.0](https://a2a-protocol.org/latest/) Agent Card and JSON-RPC 2.0 server for the public [Blockchain Info Stats Scraper Apify Actor](https://apify.com/benthepythondev/blockchain-info-stats-scraper). AI agents discover the card at `/.well-known/agent-card.json`, read its two skills, and send tasks to `POST /a2a` to get the current Blockchain.com Stats snapshot — Bitcoin market price in USD, hash rate, difficulty, miners' revenue, transaction count and block data — or deterministic aggregates computed from the returned rows. The server is the published, citable interface to the live Actor; pricing and terms are on the [Apify product page](https://apify.com/benthepythondev/blockchain-info-stats-scraper).

What does this agent return? One structured row per run from `https://api.blockchain.info/stats` with `market_price_usd`, `hash_rate`, `total_fees_btc`, `n_btc_mined`, `n_tx`, `n_blocks_mined`, `minutes_between_blocks`, `totalbc`, `n_blocks_total`, `estimated_transaction_volume_usd`, `blocks_size`, `miners_revenue_usd`, `nextretarget`, `difficulty`, `estimated_btc_sent`, `miners_revenue_btc`, `total_btc_sent`, `trade_volume_btc`, `trade_volume_usd`, `timestamp`, `source` and `scraped_at`. No login or API key is needed for the underlying Actor. Everything here uses the Python standard library (Python 3.9 or newer); there are no third-party dependencies.

## What is in this repository?

| File | Purpose |
| --- | --- |
| `server.py` | A2A v1.0 HTTP server: `GET /.well-known/agent-card.json`, `GET /.well-known/agents.json`, `POST /a2a` (JSON-RPC 2.0), `GET /health`. |
| `agent-card.json` | Committed A2A v1.0 Agent Card for the Blockchain Info Stats agent. |
| `agents.json` | `agents.json` catalog entry (array format) with both capabilities and JSON Schemas. |
| `data/blockchain-info-stats-scraper-actor.json` | Snapshot of the live Apify Store metadata used to build the card. |
| `scripts/generate_card.py` | Regenerates the card, catalog and snapshot from the public Apify Store API (`--write`, `--check`). |
| `tests/test_server.py` | Offline test suite: card schema, JSON-RPC methods, task lifecycle, cancellation, auth, text intent parsing, input validation, summary math and a local mock of the Apify API. |
| `examples/sample-input.json`, `examples/sample-output.json` | Actor input and one real row fetched from `https://api.blockchain.info/stats` on 2026-12-26. |
| `llms.txt` | Machine-readable map of the card, skills and live Actor link for AI crawlers. |
| `Dockerfile` | Container entry point for the server. |

## How do I run the server locally?

```bash
git clone https://github.com/benthepythondev00/apify-blockchain-info-stats-scraper-a2a.git
cd apify-blockchain-info-stats-scraper-a2a
python3 -m unittest discover -s tests -v

export APIFY_TOKEN=<your Apify API token>
export A2A_PUBLIC_URL=https://your-agent-host.example
python3 server.py --host 127.0.0.1 --port 8787
```

`GET /health` returns `{"status": "healthy", ...}`. The Agent Card is served at `http://127.0.0.1:8787/.well-known/agent-card.json`.

## Which environment variables are required?

| Variable | Required | Purpose |
| --- | --- | --- |
| `APIFY_TOKEN` | yes for live runs | Apify API token used to run `benthepythondev/blockchain-info-stats-scraper`. |
| `A2A_PUBLIC_URL` | recommended | Public HTTPS origin baked into the served card and catalog URLs. |
| `A2A_BEARER_TOKEN` | when exposed publicly | When set, `POST /a2a` requires `Authorization: Bearer <token>` and the served card declares the bearer scheme. |
| `APIFY_BASE_URL` | no | Override the Apify API base (default `https://api.apify.com`). |
| `A2A_ACTOR_ID` | no | Override the Actor id (default `benthepythondev~blockchain-info-stats-scraper`). |
| `A2A_RUN_TIMEOUT` | no | Seconds to wait for one Actor run (default `240`). |

The committed `agent-card.json` and `agents.json` use the RFC 2606 reserved host `https://apify-blockchain-info-stats-scraper-a2a.example.com` as the deployment placeholder. The server replaces that origin at request time with `A2A_PUBLIC_URL` (or the request `Host` header), so the served card at `/.well-known/agent-card.json` always advertises the real endpoint.

## What is in the Agent Card?

The card at `GET /.well-known/agent-card.json` follows the A2A v1.0 AgentCard shape: one JSON-RPC interface (`protocolBinding: "JSONRPC"`, `protocolVersion: "1.0"`) at `/a2a`; provider `benthepythondev`; `documentationUrl` pointing at the live Apify product page; `capabilities` with `streaming`, `pushNotifications` and `extendedAgentCard` all `false`; skills `blockchain.get_stats` and `blockchain.stats_summary`; caching headers `Cache-Control: public, max-age=3600` and an `ETag` (conditional `If-None-Match` returns 304). The same server serves `GET /.well-known/agents.json`, an array-based multi-agent catalog entry with each capability's `input_schema` and `output_schema`.

## Which skills does the agent expose?

### `blockchain.get_stats`

Fetches the current Blockchain.com Stats snapshot through the Apify Actor. Input: `maxResults` (integer, 1 to 1000, default 1). The source returns one current snapshot row per run, so `1` is the useful default; larger values are accepted to match the Actor input schema. Plain-text messages such as `Get the current Bitcoin stats, maxResults 1` map deterministically to the same input. Output artifact: JSON with `skill`, `input`, `count`, `items`, `runId`, `datasetId` and `source` (the apify.com product URL), plus a plain-text summary part. Missing fields stay `null` so source data is never confused with assumptions.

### `blockchain.stats_summary`

Runs the same fetch and computes aggregates from the returned rows only: `row_count`, per-field `count`/`min`/`max`/`mean`/`sum` for every numeric field, `field_coverage` counts for all fields, and the mean `market_price_usd`, plus a `note` stating that aggregates cover returned rows at run time. No figure is estimated or invented. Say `Summarize current Bitcoin stats` or include `"skill": "blockchain.stats_summary"` in the data part.

## How do I call the JSON-RPC endpoint?

Send JSON-RPC 2.0 requests to `POST /a2a` with the `A2A-Version: 1.0` header. Methods implemented: `SendMessage`, `GetTask`, `ListTasks`, `CancelTask`. Unsupported capabilities return A2A error codes (`-32004` streaming/extended card, `-32003` push notifications, `-32001` unknown task, `-32002` canceling a finished task, `-32009` unsupported `A2A-Version`).

```bash
curl -s -X POST http://127.0.0.1:8787/a2a \
  -H 'Content-Type: application/json' -H 'A2A-Version: 1.0' \
  -d '{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":{"message":{"messageId":"msg-1","role":"ROLE_USER","parts":[{"data":{"maxResults":1}}]}}}'
```

The response is `{"result": {"task": {...}}}` with `status.state` set to `TASK_STATE_COMPLETED` and the rows in `artifacts[0].parts[0].data`. Add `configuration.returnImmediately: true` to return before the Actor finishes, then poll `GetTask` or call `CancelTask` with `{"id": "<taskId>"}`. Tasks are kept in process memory (last 500) and are not persisted across restarts. When a run returns only a `no_results` marker, the task completes with `count: 0` and the marker message in `note`; a `FAILED`, `ABORTED` or `TIMED-OUT` run ends the task `TASK_STATE_FAILED` with the run message and no artifacts.

## How do I deploy the server?

Run behind an HTTPS reverse proxy, set `A2A_PUBLIC_URL` to the public origin, and set `A2A_BEARER_TOKEN` whenever the endpoint is reachable from the public internet, because every request runs the paid Apify Actor on the server's Apify account.

```bash
docker build -t blockchain-info-stats-a2a .
docker run --rm -p 8787:8787 \
  -e APIFY_TOKEN=<your Apify token> \
  -e A2A_PUBLIC_URL=https://your-agent-host.example \
  -e A2A_BEARER_TOKEN=<random token> \
  blockchain-info-stats-a2a
```

## How do agents discover the card?

- Agent Card: `https://<your-host>/.well-known/agent-card.json`
- Multi-agent catalog: `https://<your-host>/.well-known/agents.json`
- Public A2A registries can index the card URL once the server is reachable; see the A2A discovery guide: https://a2a-protocol.org/latest/topics/agent-discovery/

## How do I keep the card current?

```bash
python3 scripts/generate_card.py --check   # compares live Apify Store metadata with the committed files
python3 scripts/generate_card.py --write   # refreshes data/blockchain-info-stats-scraper-actor.json, agent-card.json and agents.json
```

The generator reads the public Apify Store API and needs no key. `--check` exits non-zero if the Actor title, description, version or pricing record drifts from the committed snapshot.

## What does the Actor cost?

The Blockchain Info Stats Scraper Actor is pay-per-event on Apify: `apify-actor-start` at $0.00005 per event (Free tier, one event per GB, minimum one) and `apify-default-dataset-item` (`result`) at $0.003 per saved record on Free. A default run saving one snapshot row costs about $0.00305 at Free list prices. Live prices, plan discounts and terms are on the product page: https://apify.com/benthepythondev/blockchain-info-stats-scraper

## FAQ

**Do I need an account or API key to use the underlying Actor?** No. The Actor reads the public `https://api.blockchain.info/stats` endpoint without a login. The A2A server itself needs an Apify token to run the Actor on your behalf.

**How fresh is the data?** Each run fetches the current snapshot at run time; `timestamp` is the source-reported value (milliseconds since epoch) and `scraped_at` is the Actor's scrape time. Values change between runs.

**Can I use this for trading decisions?** The snapshot is public Blockchain.com statistics data, not financial advice. Verify consequential decisions against the source at https://api.blockchain.info/stats and official market data.

## Who maintains this project?

An independent A2A wrapper around the public Apify Actor by benthepythondev. It is not endorsed by Apify or Blockchain.com. The Actor page on apify.com is the authoritative source for pricing and terms.

## License

MIT. See `LICENSE`.
