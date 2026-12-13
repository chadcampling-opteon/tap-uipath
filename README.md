# tap-uipath

Singer tap for **UiPath Orchestrator** (OData / OpenAPI), built with the [Meltano Singer SDK](https://sdk.meltano.com).

One tap discovers every folder the OAuth client can access, then extracts folder-scoped streams per folder using the `X-UIPATH-FolderPath` header. No per-folder extractor configuration is needed.

## Streams

| Stream | Path | Scope | Notes |
|--------|------|-------|-------|
| `folders` | `/Folders` | Tenant | Parent; drives folder iteration |
| `queue_definitions` | `/QueueDefinitions` | Per folder | |
| `queue_items` | `/QueueItems` | Per folder | Incremental on `CreationTime` |
| `jobs` | `/Jobs` | Per folder | Incremental; `$expand=Robot,Machine,Release` |
| `processes` | `/Processes` | Per package feed | Tenant feed once + each unique folder feed (`feedId`) |
| `releases` | `/Releases` | Per folder | |

Schemas are loaded from a vendored Orchestrator OpenAPI 3.0 document (`tap_uipath/openapi/public.json`) via SDK `OpenAPISchema`, with enum/pattern/length-bound stripping for target validation safety (UiPath’s OpenAPI often understates real string lengths). Nested objects are kept as objects.

## Configuration

```bash
uv run tap-uipath --about
```

| Setting | Required | Description |
|---------|----------|-------------|
| `client_id` / `client_secret` | yes | OAuth client credentials |
| `organization` / `tenant` | yes | Cloud URL segments |
| `start_date` | no | Incremental bookmark start |
| `folder_paths` | no | Allowlist of `FullyQualifiedName` values; empty = all accessible |
| `api_url` | no | Full `…/orchestrator_/odata` override |
| `access_token_url` | no | Default Identity token URL |
| `folders_header_path` | no | Header for `/Folders` list (default `Shared`) |
| `skip_forbidden_folders` | no | Log and skip folders that return HTTP 403 instead of failing (default `true`) |

Environment variables use the `TAP_UIPATH_` prefix (see `.env.example`).

## Usage

```bash
uv sync
uv run tap-uipath --config config.json --discover
uv run tap-uipath --config config.json | uv run target-jsonl
```

With Meltano in this repo:

```bash
meltano install
meltano invoke tap-uipath --discover
meltano run tap-uipath target-jsonl
```

## Refresh OpenAPI

```bash
curl -o tap_uipath/openapi/public.json \
  "https://cloud.uipath.com/{org}/{tenant}/orchestrator_/openapi/public.json"
```

## Development

```bash
uv sync
uv run pytest
```
