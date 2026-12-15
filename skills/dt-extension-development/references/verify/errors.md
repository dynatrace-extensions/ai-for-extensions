# Verify errors

Each entry was observed on a tenant with `dt-extensions-sdk` (`400` responses from validate or upload). An error not listed here is not yet catalogued: report the message as it is and do not guess a cause. Configuration errors below were observed with a remote Prometheus extension on an ActiveGate; other datasources are not covered yet.

| Message | Cause | Check | Fix |
|---|---|---|---|
| `Extension signature is not valid` | The tenant does not trust the CA that issued the signing certificate | The CA is not in the credential vault, or `developer.pem` was issued by a different CA than the one uploaded | Upload the matching `ca.pem` ([certificates](../build/certificates.md)), then rebuild and sign again |
| ``Custom extension must have `custom:` name prefix`` | The bundle's name does not start with `custom:` | Built name in `dist/build-report.json` | Build through the stage step ([build](../build.md)) |
| `Extension validation error` with `constraintViolations` (a `path` and a `message`, for example `property 'x' is not defined in the schema`) | The descriptor breaks the extension schema | The `path` names the location | Fix the descriptor, run the phase 8 checks, build again |
| `Failed to import extension: <name> version: <v> already exists` | That version is already on the tenant | `dtctl get extension <name>` | Ask the user for a new version; do not edit it yourself |
| `Extension versions quantity limit of 10 reached. Remove oldest versions to upload new one.` | The tenant keeps at most 10 versions of one extension; validate fails too | `dtctl get extension <name>` lists them | Delete the oldest version no configuration runs, after asking the user ([version limit](upgrade.md#version-limit)). The delete is asynchronous: wait for the list to shrink before retrying. Never delete the active version or one a configuration uses |

## After a configuration is created ([full verify](full.md))

| Message or status | Cause | Check | Fix |
|---|---|---|---|
| `400 Validation failed` with a `constraintViolations` path such as `ext:<name>/0/prometheusRemote/endpoints/0/authentication/skipVerifyHttps` and ``Given property '…' with value: 'null' does not comply with required NonNull of schema`` | The configuration file omits a property the schema marks non-null; the tenant does not fill in defaults | The `path` names the property; the schema endpoint lists its type | Add the property to the file (for `skipVerifyHttps`, `false` unless the user says otherwise), then apply again |
| Event `Failed to assign monitoring configuration to ActiveGate. Reason: Extension <name>(<v>) not available in cache yet (queued for download)`, `CUSTOM_ERROR` | The ActiveGate has not downloaded the new extension yet | A later event `Successfully assigned monitoring configuration to ActiveGate` | None: transient, cleared after about 2 minutes. Report it only if it is still the latest event after 3 minutes |
| Event `Failed to assign monitoring configuration to ActiveGate. Reason: GENERIC_ERROR:No endpoint was able to connect.;`, `CUSTOM_ERROR`; status API `ERROR` | No configured endpoint answered from the ActiveGate | No `Loaded configuration` or `Starting … datasource` event for that configuration id; request the URL from the ActiveGate host | Fix the endpoint URL, port or network path in the configuration, apply again |
| `PUT …/monitoring-configurations/<id>` returns 404 `Environment configuration for extension <name> needs to be active in version equal or higher than <v>` | The new version is uploaded but not active | `GET …/environment-configuration` shows the active version | Activate it with the API first ([upgrade](upgrade.md)) |
| `dtctl apply -f` of an existing configuration: `not found` (file has `objectId`) or a second configuration appears (file has `id`) | `dtctl apply` cannot update a monitoring configuration in place | `dtctl get extension-configs <name>` | Use the API PUT ([upgrade](upgrade.md)); delete the duplicate through the API |
| Upgrade PUT returns 400 `constraintViolations` | The new version cannot take the existing configuration (a breaking change) | The `path` and `message` | Report to the developer; look for a non-breaking form first ([breaking changes](upgrade.md#breaking-changes)) |
| Status `UNKNOWN` | The extension has not reported yet | The events for the configuration id | Keep polling within the bound; not a failure |
| `active-gate-groups` returns no group, `availableActiveGates` 0, or an ActiveGate with a non-empty `errors` array | Nothing in that group can run the extension | The array text | Fix the ActiveGate (module, version, group name) before creating the configuration |
| `dtctl` returns `validation_error` with `token refresh failed … invalid_grant` | The `dtctl` login has expired or been revoked; the API token is not involved | `dtctl` output | The developer logs in to dtctl again (dtctl's own login command, not verified here); the platform API calls keep working meanwhile |

Observed once, not yet reproduced: the metric appears about 4 minutes after creation, and the status API reports `ERROR` about 2.5 minutes after creation while the event appears after about 45 seconds.

## Not an error at upload

A `minDynatraceVersion` or `minEECVersion` higher than the tenant supports passes validate and upload. A newer requirement only shows up later, so a successful upload does not prove the tenant can run the extension.
