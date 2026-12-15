# Deploy details

## Token scopes

Platform token (`DT_PLATFORM_TOKEN`) needs exactly these four scopes:

- `extensions:definitions:read`
- `extensions:definitions:write`
- `extensions:configurations:read`
- `extensions:configurations:write`

Verified with only these four: upload and validate; read the schema, the environment configuration, the active-gate groups, the configuration list and the configuration status; set the active version (`PUT …/environment-configuration`); upgrade a configuration (`PUT …/monitoring-configurations/<id>`); create a configuration (`POST …/monitoring-configurations`, 201); delete a configuration (`DELETE …/monitoring-configurations/<id>`, 204); delete a version (`DELETE …/<version>`, 202, gone from the list within 5 seconds). Each returned the status shown.

Data queries through the platform API need more than the four scopes above:

Both queries run through `POST /platform/storage/query/v1/query:execute` (returns 202 with a `requestToken` when not yet finished), then `GET /platform/storage/query/v1/query:poll?request-token=<token>` until `state` is `SUCCEEDED` (the result is in `result.records`). Polling the token as a path returns 404.

- Metric query (`timeseries` on a metric key): needs `storage:buckets:read`. With the four scopes alone it returns 403 `Insufficient permission to access the tenant`, which does not name the scope. Verified with the scope added.
- SFM events (`fetch dt.system.events`): needs `storage:system:read`. Without it the 403 names it: `Missing OAuth scope 'storage:system:read' on table 'dt.system.events'`. Verified with the scope added; the three configuration events came back.

The metric check and the SFM event reads in [full](full.md) use `dtctl`, which has its own login and works without either scope.

`dtctl` uses its own login, so listing and queries need no token scope here.

The platform token is required. The SDK treats a tenant URL containing `.apps.dynatrace` as a platform tenant and refuses a classic API token there. Managed (classic) environments are not fully supported: the steps that call the platform API cannot run there. The build and the offline checks in this file do not need a tenant and still apply.

## Checks that need nothing from the tenant

`bundle.py check` and the phase 8 offline checks. Run them even when no tenant is available.

## Removing a test upload

`dtctl` cannot delete an extension and the SDK has no delete command. Removing a version is a request to the platform API, one version at a time, with a token that can write extensions: `DELETE <DT_API_URL>/platform/extensions/v2/extensions/<name URL-encoded>/<version>`. Do it only when the user asks (or has given a standing OK for a local development tenant), name the exact extension and versions first, and never remove one the user did not create for testing. A version that a configuration uses, or that is active, is not removed. The call answers `202` and the removal finishes asynchronously: wait until `dtctl get extension <name>` no longer lists it before uploading. See [version limit](upgrade.md#version-limit).

## Removing a test configuration

`dtctl delete` is not used here. A monitoring configuration is removed with `DELETE <DT_API_URL>/platform/extensions/v2/extensions/<name URL-encoded>/monitoring-configurations/<id>` (204 on success), with a token that can write configurations. Do it only when the user asks, name the exact configuration ids first, and never remove one the user did not create for testing. Afterwards `dtctl get extension-configs <name>` shows what is left.

## Naming on the tenant

The uploaded name is the `custom:` name from the build report. Anything that embeds the extension name (configurations, queries filtering on it) uses that name, not the project's.
