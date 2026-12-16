# Verify (phase 9)

Validates the signed bundle from [phase 8](build.md) on a development tenant, uploads it, and confirms it is there. It never builds, signs or edits the bundle or the descriptor.

## Levels

- **Light (default):** validate, upload, confirm.
- **Full:** also create a configuration from the user's file, poll status and events, and check data: [full](verify/full.md). Only when the user asks for it. It changes the tenant beyond the upload.
- **Upgrade in place:** for every change after a full verify, upload the new version, activate it and move the existing configuration to it. Never delete versions or configurations to retest: [upgrade](verify/upgrade.md). Python extensions: [python](verify/python.md).

State the level reached and every check that did not run, with the missing prerequisite (no bundle, no tenant variables, no `dtctl` context). Without a tenant, phase 8 is still complete and this phase is reported as not run.

## Preconditions

Run `uv run <skill-dir>/scripts/bundle.py check .` first. If it prints anything but `ok`, stop, give its lines to the user and run [phase 8](build.md) again. Do not upload a bundle that fails the check.

Then check, without printing values, that the variables for the tenant type are set ([tooling](build/tooling.md#environment)). Ask once:

- **Tenant:** show the host name from `DT_API_URL` and get confirmation before any upload. Never default a tenant.
- **Level:** light unless the user asks for more.

## Steps

Before step 1, confirm `dt-sdk` is the version from [tooling](build/tooling.md): `dt-sdk upload --help` must list `--active` (1.11.1 or newer). Check the one that is actually first on PATH (`which -a dt-sdk`): a machine can have an old one (1.0.4 has no `--validate` or `--active`). Use the full path of a current install, for example one in a venv. An older `dt-sdk` earlier on PATH lacks it, and on a platform tenant it sends requests to the wrong domain (404 on `/api/v2/extensions`) or passes the URL where the token belongs.

Never run `dt-sdk upload` with its raw output visible: a failure traceback can print the token. Redirect both streams to a file, then print the file with every set tenant variable value (`DT_PLATFORM_TOKEN`) replaced. Skip the variable if it is unset: an empty value breaks the substitution. For example: `dt-sdk upload <bundle> > upload.log 2>&1; for v in "$DT_PLATFORM_TOKEN"; do [ -n "$v" ] && TOKEN="$v" awk '{ while ((i = index($0, ENVIRON["TOKEN"])) > 0) $0 = substr($0, 1, i - 1) "<redacted>" substr($0, i + length(ENVIRON["TOKEN"])) } 1' upload.log > upload.log.tmp && mv upload.log.tmp upload.log; done; cat upload.log`. Delete the log afterwards. If a token still appears in output, tell the user to rotate it.

1. `dt-sdk upload <bundle> --validate` (bundle path from `dist/build-report.json`). Nothing changes on the tenant. On failure see [errors](verify/errors.md); do not upload.
2. `dt-sdk upload <bundle>`. Versions cannot be overwritten: a second upload of the same version fails. If it does, report it and ask the user for the version bump; never edit the version to make an upload pass.
3. `dtctl get extension <built_name>` lists the uploaded versions; the version is available through the API almost immediately. Do not use `dtctl get extensions`, which returns only the first page. If the version is missing, check again after a few seconds, then report the issue.
4. Report: tenant host, the name that was uploaded (the `custom:` name), version, level, and what was skipped.

Activation: an uploaded version is inactive and the extension is not usable on the tenant until one is active. Pass `--active` on the first upload of an extension (`dt-sdk upload <bundle> --active`). On later uploads do not pass it; setting the active version changes what the environment runs, so do it only when the user asks. An already-uploaded version cannot be activated by re-uploading (`version already exists`); it needs a version bump and a new upload with `--active`. `dtctl` cannot activate.

Uploaded versions stay on the tenant, and a tenant keeps at most 10 per extension. Deleting one is the user's decision (ask first, unless they gave a standing OK for a local development tenant): [version limit](verify/upgrade.md#version-limit).

## Secrets

Never read, print or write token values. Activation files are never opened for their secret fields. Once an extension is deployed, secrets belong in the tenant's credential vault; a local run cannot resolve vault references, so say so instead of reporting a failure.

