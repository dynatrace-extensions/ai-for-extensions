# Python extensions: read errors and fix them

Applies to extensions with a `python:` datasource, during [full verify](full.md) and [upgrade in place](upgrade.md). The loop: read the status, read the datasource log events, change the module or the configuration, bump the version, upgrade in place, and watch whether the error is gone.

The causes below are a starting point. Report the message as it is when it matches none of them.

## Read the error

1. **Statuses the module reports.** `StatusValue` in `query()` ([datasource-python](../datasource-python.md#status)) shows up as the configuration status and in the events: `INVALID_CONFIG_ERROR`, `AUTHENTICATION_ERROR`, `DEVICE_CONNECTION_ERROR`, `GENERIC_ERROR`, `WARNING`. The message is the one the module passed.
2. **Unhandled exceptions** are caught by the SDK and reported as a status: the SFM event reads `query: GENERIC_ERROR - KeyError('response')` (`dt.extension.status` `GENERIC_ERROR`), the exception type and message only, no traceback. Observed about 3 minutes after the upgrade; the status API followed about 1 minute later (`ERROR`).
3. **Environment events** (no config id): the module failed to start, wheel or Python version problems. Check these before changing code.

**Query only `event.type == "SFM"`.** Do not widen the query to other event types, `fetch logs` or other sources hoping for more detail. Tracebacks and `self.logger` output are only in the extension's support archive, which has to be downloaded and is out of scope for this skill. Work from the exception type and message in the SFM event: find where the module can raise it (here, a `KeyError` on `response` means a dictionary read with a key that is not there), reproduce with `dt-sdk run` when no vault secret is needed, and if that is not enough, tell the user the support archive holds the traceback.

## Common causes and fixes

| Seen | Likely cause | Fix |
|---|---|---|
| `INVALID_CONFIG_ERROR` | The module rejects a value it reads from `self.activation_config` | Fix the configuration, or the key the module reads: bound fields are unwrapped (`self.activation_config.get("host")`, not `["pythonRemote"]["host"]`) |
| `AUTHENTICATION_ERROR` | Credential missing, wrong, or a vault reference that was not resolved | Fix the configuration; the module must not log the credential |
| `DEVICE_CONNECTION_ERROR` | Endpoint, port or network path | As the Prometheus case in [errors](errors.md): test the URL from the ActiveGate host |
| `GENERIC_ERROR` with an exception such as `KeyError('x')` | Unhandled exception in the module | Find the code that can raise it from the type and message. Reproduce first with `dt-sdk run` when it needs no vault secret |
| Status `OK` but no metric | `report_metric` not called for the key, key missing from the feature set, wrong `metric_type` | Compare the plan's metric list with the call sites (`check.py python-module`) |
| Module fails to import after upload | Dependency missing from `setup.py`, or wheel built for another platform | Add the dependency; build with `-e <platform>` for the ActiveGate's platform |
| Python version error | `python.runtime.version.min` above what the runner has | Lower it, or report that the runner needs updating |

## After the fix

Bump the version and upgrade in place ([upgrade](upgrade.md)). Success is the error event no longer appearing for that configuration after the upgrade time, and the expected data arriving.

Observed: after the upgrade with the fix, the framework event `Monitoring configuration updated` came within 2 seconds, and about 80 seconds later the extension reported a new SFM event with `OK` status and content `OK`; the status API went from `ERROR` to `OK` about 1 minute after that. The old `GENERIC_ERROR` event stays in the history, so compare timestamps with the upgrade time. The error appeared about 3 minutes after the faulty upgrade, so allow for that when waiting to see an error does not occur. If the fix needs a new required activation property, expect the [breaking-change](upgrade.md#breaking-changes) path.
