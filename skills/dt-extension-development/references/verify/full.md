# Full verify

Runs after the light steps in [verify](../verify.md) succeeded (bundle validated, uploaded, listed). It creates a monitoring configuration from a file the user provides, waits for the extension to report, and checks that data arrived. It changes the tenant: confirm the host name again before step 3, as for the upload.

Every timing and message below was observed once, on a platform tenant with a remote Prometheus extension on an ActiveGate. Other datasources and classic tenants are untested; report what you see rather than assuming these values hold.

## Ask once

- **Activation file:** path to the user's `activation.json` (the monitoring configuration: `scope` and `value`). Never open it for secret fields and never print it. If the user has none, offer to write one from the schema (step 1) with placeholders for secrets; they fill the secrets in.
- **Expected data:** the metric keys the check must find. Default: the keys in `extension/extension.yaml` for the feature sets the configuration enables.

## Steps

1. **Read the schema.** `GET <DT_API_URL>/platform/extensions/v2/extensions/<name URL-encoded>/<version>/schema` returns the configuration schema of the uploaded version (`allowedScopes` and the property types). Use it to check the user's file or to write a template. `dtctl apply --dry-run` only echoes the payload; it validates nothing.
2. **Check the runner.** For an ActiveGate scope, `GET …/extensions/<name>/<version>/active-gate-groups` lists each group with `availableActiveGates` and, per ActiveGate, an `errors` array. An empty group list, zero available ActiveGates or a non-empty `errors` means nothing can run the extension: stop and report it ([errors](errors.md)). Local (OneAgent) scopes have no equivalent check; the status in step 4 is the only signal.
3. **Create the configuration.** `dtctl apply extension-config <name> -f <file>` (no `id` in the file). It prints the new configuration `id`. Create only once; later changes are [upgrades](upgrade.md), because `dtctl apply` cannot update one in place. Record the time. A `400 Validation failed` lists `constraintViolations` with a `path` and `message`: fix the file, never the extension, and retry.
4. **Poll.** Bounded, see below. Read both sources each round.
5. **Check data.** Query each expected metric key, filtered on `dt.extension.config.id`, with `dtctl query` (see the dt-dql-essentials skill for syntax). Metric present with values: pass. Present only as nulls: report "not yet"; the first points can lag the status by a minute.
6. **Report:** tenant host, extension name and version, configuration id, final status, time to first data, keys found and missing, and every check not run.

To test a later change, do not remove and recreate the configuration: [upgrade it in place](upgrade.md). Remove the configuration only when the user asks, naming its id first: [removing a configuration](deploy.md#removing-a-test-configuration).

## Polling

Two sources, read in this order each round (every 30 seconds):

1. **Events:** `fetch dt.system.events` filtered on `event.type == "SFM"`, `dt.extension.name` and `dt.extension.config.id` (rows without a config id carry environment-level messages). Shows each stage with a message. Redact anything that looks like a credential, token or password before showing or reporting a message: Python exception text can contain one. `dt.extension.status` is `OK` or `CUSTOM_ERROR`; `loglevel` is `INFO` or `ERROR`. Read it with `dtctl query` (its own login); the platform API query needs `storage:system:read` in addition to the platform token scopes ([deploy](deploy.md#token-scopes)).
2. **Status API:** `GET …/monitoring-configurations/<id>/status` (or `…/statuses` for all configurations of the extension). Returns `{"timestamp", "status"}` with `UNKNOWN`, `OK` or `ERROR`. It is a snapshot, and it lags the events (below).

Send the token from the environment without putting it on a command line or in output, for example `printf 'header = "Authorization: Bearer %s"\n' "$DT_PLATFORM_TOKEN" | curl -s -K - <url>`. The status and schema calls worked with the platform token scopes in [deploy](deploy.md#token-scopes). `dtctl` uses its own login.

Observed order, remote Prometheus on an ActiveGate:

| After creation | Event | Status API |
|---|---|---|
| about 1 s | `Monitoring configuration created in version <v>` (`OK`) | `UNKNOWN` |
| about 1 min | `Failed to assign … not available in cache yet (queued for download)` (`CUSTOM_ERROR`): transient | `UNKNOWN` |
| about 3 min | `Successfully assigned monitoring configuration to ActiveGate` (`OK`) | `OK` |
| about 3.5 min | `Loaded configuration: <id>`, `Starting <datasource> datasource` | `OK` |
| about 4 min | first data points queryable | `OK` |

Rules:

- **Bound:** stop after 8 minutes from creation, or earlier on a persistent failure. Report "not yet reporting" at the bound; it is not a failed check.
- **One round per command:** run the two reads, read the output, then decide whether to run the next round (after about 30 seconds). Do not wrap rounds in a loop: a loop cannot react to the first persistent failure and runs to the bound.
- **Transient error:** `queued for download` is expected on a fresh upload. Do not stop on it; if it is still the latest event after 3 minutes, report it.
- **Persistent failure:** any other `CUSTOM_ERROR` or `ERROR`, for example `No endpoint was able to connect` (first event about 45 s, status `ERROR` only after about 2.5 min). Stop polling at once, show the event message and its `dt.extension.config.id`, and look it up in [errors](errors.md). Do not keep polling to wait for the status API to show `ERROR`: it lags the event by about 2 minutes and adds nothing.
- **Order of truth:** events first. The status API is read for a healthy run, to confirm `OK`; a status of `UNKNOWN` is not a failure.
- Keep the query on `event.type == "SFM"`. Do not widen it to other event types or logs: exception details beyond the SFM message are only in the support archive, which is out of scope.

## What the data check can and cannot show

On the tested extension only `dt.extension.config.id` was populated; `dt.entity.host`, `dt.active_gate.id` and `dt.extension.name` were null on the metric. Filter the check on the configuration id. Entity dimensions come from the extension's own topology and dimension mapping: check them only when the plan declares them, and report "entity dimension not populated" as an observation, not as a verified defect.

## Secrets

Same rules as the light level. Activation files are uploaded as they are. Use the credential vault for secrets in a deployed configuration; a configuration that references a vault credential cannot be tested locally.
