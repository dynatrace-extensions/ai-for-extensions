# Build and verify tooling

Tested with `dt-extensions-sdk` 1.11.1 to 1.11.3. The old `dt` command (the `dt-cli` package) is deprecated; this skill uses `dt-sdk` only, for every extension type.

## Install and detect

```bash
pip install "dt-extensions-sdk[cli]"      # a virtual environment is fine; needs Python 3.10 to 3.14
pip show dt-extensions-sdk                 # version; dt-sdk has no --version flag
dt-sdk --help
```

If `dt-sdk` is missing, offer to install it and install only if the user agrees. `dt-sdk` is not the same as the extension's own `dt-extensions-sdk` runtime dependency; installing the CLI does not change the extension.


`dtctl` is used read-only in phase 9 to confirm the upload (`dtctl --help`). It needs a context for the tenant (`dtctl ctx`) and is optional: without it the upload still runs and the confirmation is reported as not run.

## Commands used

| Task | Command |
|---|---|
| Stage (temp directory), record and remove the stage, check the hand-off | `scripts/bundle.py stage`, `report --remove-stage`, `check` |
| Build and sign (all extension types) | `dt-sdk build <dir> -k <developer.pem> [-e <platform>]` |
| Generate certificates (the user runs it) | `dt-sdk gencerts` |
| Validate only, no change on the tenant | `dt-sdk upload <bundle> --validate` |
| Upload | `dt-sdk upload <bundle>` |
| Confirm an upload | `dtctl get extension <name>` |

`dt-sdk upload --active` is used on the first upload of an extension and afterwards only when the user asks (it changes which version the environment runs). Not used: `dt-sdk run`, `fmt`, `lint`.

## Environment

The tenant URL and token come from the environment, never from the command line:

Managed (classic) environments are not fully supported. Upload, activation, upgrade and the data checks call the platform API, so they need a platform tenant (URL contains `.apps.dynatrace`) and the platform token, and cannot run on a managed environment. The build and the offline checks do not need a tenant and still apply there ([deploy](../verify/deploy.md#checks-that-need-nothing-from-the-tenant)).

| Variable | Value |
|---|---|
| `DT_API_URL` | The platform tenant URL |
| `DT_PLATFORM_TOKEN` | Platform token with the scopes in [deploy](../verify/deploy.md#token-scopes) |

`dt-sdk` must be 1.11.1 or newer. Versions up to 1.10.2 list `--validate` but send platform-tenant requests to the `apps` domain and fail with a 404 on `/api/v2/extensions`; 1.11.1 is the first with `--active` and working platform upload (tested with 1.11.1, 1.11.2, 1.11.3; 1.10.2 and 1.9.8 fail). A machine can have an old `dt-sdk` earlier on PATH (1.0.4 was seen: no `--validate`, no `--active`; `which -a dt-sdk` shows them all), so call the current one by full path. Check that `dt-sdk upload --help` lists `--active` (`dt-sdk` has no reliable `--version`); if it does not, install `dt-extensions-sdk[cli]>=1.11.1` into a venv and call that `dt-sdk`.

`DT_CERTIFICATES_FOLDER` overrides the certificate folder. Check that a variable is set without printing it, for example `[ -n "$DT_API_URL" ]` in bash or `[bool]$env:DT_API_URL` in PowerShell. Never echo a token.
