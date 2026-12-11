# Requirements

What each resource needs, and what it needs only for some steps. The resources ship no credentials: you supply access to your own Dynatrace environment and signing material.

Requirements shared by several resources go under [All resources](#all-resources). Each resource gets its own section below. A section lists everything that resource needs, even when another resource also needs it.

## All resources

| Requirement | Notes |
|---|---|
| An AI coding assistant that loads the resource types in this repository (currently agent skills, from `SKILL.md` folders) | The install steps in the README use Claude Code's skill paths. |
| Bash or PowerShell | Example commands are written for bash. The skills give PowerShell equivalents for environment checks. |
| Python 3.10 to 3.14 | The range the Extensions SDK supports. The helper scripts declare 3.9 or newer. |
| [`uv`](https://docs.astral.sh/uv/) | Strongly recommended, not required. `uv` runs the helper scripts and installs their dependencies. Without it, see [Without uv](#without-uv). |

## dt-extension-plan

| Requirement | Needed for | Required |
|---|---|---|
| Access to vendor documentation: web access, or the docs, MIBs or API references you supply | Research: every metric needs a source that was read | Yes |
| Sample output from the monitored technology | Plan: authoritative for metric names and units when present | Optional |

No Dynatrace tenant, CLI or token is required for planning. Where the plan suggests checking a name against live data, that check is optional.

## dt-extension-development

### Tools

| Tool | Needed by | Required |
|---|---|---|
| `uv` | Every phase that runs a script in `scripts/` | Strongly recommended; see [Without uv](#without-uv) |
| `dt-extensions-sdk[cli]` 1.11.1 or newer (`dt-sdk` command) | Phase 8 (build and sign), phase 9 (validate and upload) | Yes for phases 8 and 9 |
| A signing key `developer.pem` | Phase 8 build | Yes for phase 8 |
| A CA certificate `ca.pem` trusted by the tenant | Phase 9 upload (signature validation) | Yes for phase 9 |
| `dynatrace-otel-collector` | Phase 7 validation | Only for extensions with a collector config |
| `dtctl` with a context for the tenant | Phase 9 upload confirmation; DQL checks in phases 6 and 9 | Optional. Without it those checks are reported as not run |
| Dynatrace MCP server | DQL checks for screens and dashboards in phase 6 | Optional. Without it those steps are left to you |
| `yq` | Extracting `spec.config` from a Kubernetes manifest for the collector | Optional; only for Kubernetes collector configs |

Details for each tool are in [`references/build/tooling.md`](skills/dt-extension-development/references/build/tooling.md) and [`references/otel/kubernetes.md`](skills/dt-extension-development/references/otel/kubernetes.md).

### Python packages

| Script | Needs | Installed by |
|---|---|---|
| `schema.py`, `scaffold.py` | Python standard library only | Nothing |
| `check.py` | `pyyaml` | `uv` (inline script metadata), or `pip install pyyaml` |
| `validate.py` | `pyyaml`, `jsonschema>=4.18`, `referencing` | `uv` (inline script metadata), or `pip install pyyaml jsonschema referencing` |

### Signing and certificates

- `developer.pem` (developer certificate and key) is created with `dt-sdk gencerts`. The command prompts for passphrases, so you run it in your own terminal.
- The tenant must trust the CA (`ca.pem`). Add it in the tenant's credential vault as a **Public certificate** credential with the **Extension validation** scope. This is a tenant administration step.
- An ActiveGate or OneAgent that runs the extension needs `ca.pem` on that host. Upload and validation do not need it.
- Keep `ca.key`, `developer.pem` and `ca.pem` outside the repository.

### Dynatrace tenant

Phases 8 and 9 need a **platform** development tenant (its URL contains `.apps.dynatrace`). Managed (classic) environments are not fully supported: upload, activation, upgrade and data checks call the platform API and cannot run there. The build and the offline checks still apply.

| Variable | Value |
|---|---|
| `DT_API_URL` | Tenant URL |
| `DT_PLATFORM_TOKEN` | Platform token with the scopes below |
| `DT_CERTIFICATES_FOLDER` | Optional: overrides the certificate folder |

Set the variables in your environment. Never put a token on a command line or in a file that is committed.

**Platform token scopes for upload, configuration and upgrade** (exactly these four):

- `extensions:definitions:read`
- `extensions:definitions:write`
- `extensions:configurations:read`
- `extensions:configurations:write`

**Additional scopes for data queries made directly through the platform API:**

- `storage:buckets:read` for metric queries
- `storage:system:read` for Dynatrace system events (`dt.system.events`)

`dtctl` uses its own login and needs neither of these scopes.

### Collector configuration (phase 7 only)

- `dynatrace-otel-collector validate --config=file:<path>` checks the configuration. The skill does not cover installing the binary. The container image is referenced in [`references/otel/kubernetes.md`](skills/dt-extension-development/references/otel/kubernetes.md).
- A Kubernetes deployment reads `DT_ENDPOINT` and `DT_API_TOKEN` from a secret that you create.

## Without uv

If `uv` is not installed or you decline to install it, use plain Python. Create a virtual environment if you like, then:

```bash
python -m pip install pyyaml jsonschema referencing
```

Then call each script with `python` instead of `uv run`. The results are the same.

## Not provided

- Dynatrace credentials, tenants or certificates.
- The `dt-dql-essentials` skill (see below).

## Known gap

`dt-extension-development` directs DQL syntax questions to the `dt-dql-essentials` skill, which is not part of this repository yet. Install it alongside these skills, or DQL syntax guidance is missing.

## Status

These requirements follow the resource references as they stand at the time of writing. The token-scope and build-tooling references are under review in an open change; re-check them after that change merges.

## Adding a resource

When a resource is added, give it its own section here with its requirements. Move any requirement that two or more resources share into [All resources](#all-resources).
