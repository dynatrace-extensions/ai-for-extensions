# Test a change: upgrade in place

Use this after the first [full verify](full.md), for every later fix or change. Do not delete the configuration or the old version and recreate them. Upload the new version, make it active, move the existing monitoring configuration to it, wait for it to take effect, then check the fix. This is how a customer upgrades, so it also surfaces a change that cannot be upgraded to.

Timing and messages below come from one test: a Python extension, remote scope, on a platform tenant. Report what you see; do not assume these values hold elsewhere. Waiting matters: taking effect can take as long as the first activation.

## Ask once

- **Configuration to upgrade:** the id from `dtctl get extension-configs <name>` (the one created by full verify). Never pick one the user did not create for testing.
- **Activation:** step 3 changes the environment's active version, which changes what the environment runs. Ask for consent before it, unless the user has asked in this request for the change to be deployed and tested on the tenant.
- **Version-limit cleanup:** a standing OK, given once, covers only the versions the user names. Default: ask each time, naming the version.

## Steps

1. **Bump the version** in `extension/extension.yaml` (never reuse one). Run [phase 8](../build.md): an ephemeral stage, signed bundle, build report.
2. **Validate and upload** without `--active`: `dt-sdk upload <bundle> --validate`, then `dt-sdk upload <bundle>` ([verify](../verify.md)). If this fails with the version limit, see [version limit](#version-limit).
3. **Activate the new version** (after the consent in [Ask once](#ask-once)). `dt-sdk upload --active` cannot do it for an already-uploaded version, and `dtctl` cannot. Use the API: `PUT <DT_API_URL>/platform/extensions/v2/extensions/<name URL-encoded>/environment-configuration` with body `{"version": "<new>"}` (200 and the version echoed). Without this step the next one fails: `Environment configuration for extension <name> needs to be active in version equal or higher than <new>` (404).
4. **Upgrade the configuration.** Read it (`dtctl get extension-config <name> --config-id <id> -o json`), change only `value.version` and any field the change requires, keep `scope` and every other value, then `PUT …/monitoring-configurations/<id>` with `{"scope": …, "value": …}` (200, `{"objectId", "code": 200}`). Record the time. Send the token with `curl -K -` as in [full](full.md#polling).
   - The configuration can hold secret fields. Keep it in a temporary file, not in the console: edit `value.version` in the file, send it with `curl --data @file`, never print it, and delete the file afterwards.
   - A secret field comes back masked: the value starts and ends with `***`, and it is not the stored secret. Send the masked value back unchanged. Tested on a development tenant with a Python extension: after a PUT that sent the masked value back, the module still received the original secret (same length), both with the other values unchanged and with a changed description. Do not replace a masked value with a made-up one; if the module then reports a missing or different secret, stop and report it.
   - Do not use `dtctl apply -f` for this. With `objectId` in the file the dry run says "would update" but the real run fails with `monitoring configuration … not found`; with `id` in the file it creates a second configuration (two copies collect data until one is removed). The API call is the only in-place update that worked.
   - If the PUT is rejected, see [breaking changes](#breaking-changes).
5. **Wait and watch.** Poll as in [full](full.md#polling) (one round per command, 30 seconds, events first, SFM events only). The event `Monitoring configuration updated` (`OK`) appears within about 2 seconds. It only means the framework stored the update, not that the new version runs: wait for new statuses from the extension itself (about 3 minutes in the Python test). The status API keeps the previous value for about 1 minute longer, so a stale `OK` proves nothing. Wait for what the change affects, with the same 8-minute bound:
   - a fix for an error: the error event stops appearing, and `Loaded configuration` / a healthy status follows for that configuration id;
   - a new or changed metric: the key or dimension is queryable for `dt.extension.config.id`;
   - no change in behaviour expected: data keeps arriving after the upgrade.
   Compare against the time recorded in step 4, not against older rows.
6. **Report:** version before and after, configuration id, events seen, whether the target behaviour was observed within the bound, and every check not run.

Stop at the first persistent failure, as in full verify. When a fix did not work, go back to step 1 with a new version. For a Python extension, see [python](python.md) first.

## Breaking changes

A change can make the existing configuration impossible to upgrade, for example a required activation property added, or a property removed or retyped. The PUT then returns `400` with `constraintViolations`, or the configuration reports an error after the upgrade.

- Do not delete and recreate the configuration to get past it. Report it: the violation `path` and `message`, which change in the descriptor or activation schema caused it, and that existing customers would hit the same error.
- Look for a way that avoids the break first: make the new property optional (`nullable: true`, no `default`: optional fields cannot carry a default, so the value stays null and the Python handles null itself, for example `x = self.activation_config.get("x"); if x is None: x = <fallback>`, since `or` would also replace `0` and `false`), keep the old property and deprecate it, or add a new feature set instead of changing an existing one. Usually one exists.
- Only when the developer decides the break is acceptable, recreate the configuration, and say that this was the decision.

## Version limit

A tenant keeps at most 10 versions of an extension. Validate and upload of an 11th fail with `Extension versions quantity limit of 10 reached. Remove oldest versions to upload new one.` (400). Many fix-and-retest rounds reach it.

1. List versions: `dtctl get extension <name>`. List what runs: the `version` of every configuration (`dtctl get extension-configs <name>`) and the active version (`GET …/environment-configuration`). A version used by a configuration or active cannot be removed.
2. Pick the **oldest version that is not in use**. Name it to the user and ask before deleting. A standing OK covers only versions the user has named, and never a version in use or one the user did not create for testing.
3. `DELETE …/extensions/<name URL-encoded>/<version>`. It answers `202` with the version's metadata: deletion is asynchronous, and an upload sent right away still fails with the same limit error. Poll `dtctl get extension <name>` until the version is gone (it took under 15 seconds), then upload again.
4. Report which version was removed.
