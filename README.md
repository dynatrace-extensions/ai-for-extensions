# Dynatrace Extensions 2.0 skills

AI resources for building [Dynatrace Extensions 2.0](https://docs.dynatrace.com) extensions with an AI coding assistant, from researching the technology to a build verified on a development tenant.

Resources are added to this repository over time. Today they are agent skills: portable knowledge packages in the [Agent Skills](https://agentskills.io) format, each a folder with a `SKILL.md` and reference files that the assistant loads on demand.

## Resources

| Resource | Description |
|----------|-------------|
| [dt-extension-plan](skills/dt-extension-plan/SKILL.md) (skill) | Research a technology and write the extension plan: metrics, entities, ingest path, deployment target and artifact checklist. Run this first. |
| [dt-extension-development](skills/dt-extension-development/SKILL.md) (skill) | Build the extension from the plan: scaffold, datasource, topology, screens, dashboards, alerts, collector configuration, build, and verification on a development tenant. |

The two extension skills form a workflow: `dt-extension-plan` writes `{technology}-extension-plan.md`, and `dt-extension-development` builds from it. Install both to follow it. Other resources are independent, and each one's own page says what it needs.

## What the skills do

Both extension skills work in phases. Each phase reads its own reference file, produces named files, and checks them before the next phase starts. The assistant asks its questions before a phase begins, runs the phase, then confirms before moving on.

### dt-extension-plan

| Phase | What it does | Produces |
|---|---|---|
| 1. Research | Establishes what the technology exposes: metrics, dimensions, units, feature sets and the datasource to use. Every metric carries a source that was read. Anything unverified is labelled as such. | Research report (`*-research*.md`) |
| 2. Plan | Turns the research into the plan the build follows: extension kind, datasource, metrics by feature set, entity model, deployment target (Classic, Platform or Both), artifact checklist and open questions. Stops on blocking questions rather than assuming answers. | `{technology}-extension-plan.md` |

The plan can start from a technology name, an existing research report, or an existing extension directory. From an existing extension, it plans from the descriptor, dashboards and alerts already there.

### dt-extension-development

| # | Phase | What it does | Produces |
|---|---|---|---|
| 3 | Scaffold | Creates the project layout from a template. Python extensions get a module skeleton. | `extension/extension.yaml` and project tree |
| 4 | Datasource and metrics | Writes the datasource for the technology: SQL, SNMP, JMX, Prometheus, WMI, PMI or Python. Metadata extensions get metric definitions only, never a datasource. | `metrics:` and datasource blocks |
| 5 | Topology | Defines entities and their relationships, as a classic `topology:` block or platform OpenPipeline files. | `topology:` block or `openpipeline/*.pipeline.json` |
| 6 | Screens, dashboards, alerts | Builds the views and alerts for the deployment target, in classic or platform form. Checks DQL against a tenant when the Dynatrace MCP server or `dtctl` is available. | `screens/`, `dashboards/` or `documents/`, `alerts/` |
| 7 | Collector config | Writes an OpenTelemetry collector configuration for `dynatrace-otel-collector` and validates it. Skipped when the extension needs no collector. | `otel/*-collector.yaml` |
| 8 | Build | Builds and signs the `custom:` bundle with `dt-sdk`, then runs offline checks on it. | Signed bundle and `dist/build-report.json` |
| 9 | Verify | Validates and uploads the bundle to a development tenant. Full verify also creates a monitoring configuration, then checks its status and data. Later changes are tested by upgrading in place. | Upload result and check results |

Phases 3 to 9 resume from the files already present. "Where was I?" checks each phase in order and restarts at the first one that is incomplete. A phase that needs a tenant or a tool that is not installed is reported as not run, with the missing prerequisite named.

### Other tasks

The development skill also handles these without running the full phase sequence:

- **Upgrade a shipping classic extension** to the latest Dynatrace. It adds Platform artifacts, keeps the classic ones, raises `minDynatraceVersion` with a stated reason, and works on a branch. The pull request description becomes the review document.
- **Convert classic screens** to platform screens, add a missing tab, or fix broken or empty queries.
- **Review existing screens and dashboards** against a layout standard, or apply a documented update.

## Installation

You can direct your AI coding assistant at this repository to have the skills installed or install it manually. To install it manually, copy the folders you want into your assistant's skills directory. Each resource's folder and its own documentation say where it goes.

From a local copy of this repository, with Claude Code, for the two skills:

```bash
cp -r skills/dt-extension-plan skills/dt-extension-development ~/.claude/skills/
```

For a single project instead, copy into `<project>/.claude/skills/`. Restart the assistant session so it picks up the new resources. Other assistants that read `SKILL.md` folders use their own skills directory.

## Requirements

- An AI coding assistant with skill support.
- Python 3.10 to 3.14, and [`uv`](https://docs.astral.sh/uv/) strongly recommended. `uv` runs the helper scripts and installs their dependencies.
- For building and verifying an extension: the Extensions SDK CLI `dt-sdk` (`pip install "dt-extensions-sdk[cli]>=1.11.1"`), a signing certificate, and a Dynatrace platform development tenant with a platform token.

Planning does not require Dynatrace access. `dtctl` and the Dynatrace MCP server are optional.

Full details, including token scopes and environment variables, are in [REQUIREMENTS.md](REQUIREMENTS.md).

## Usage

Ask in plain language. The skill descriptions trigger on requests such as:

- "Research a technology and write an extension plan for it" starts `dt-extension-plan`.
- "Build the extension from this plan", "add a dashboard", "add an alert", "add topology" and "upgrade this extension to the latest Dynatrace" start `dt-extension-development`.
- "Where was I?" or "what is the next step?" resumes from the files already in the extension directory.

The skills read reference files on demand, so a request loads only the part it needs.

## Notes

- Resource folders are generated from an internal source and synced here. Do not edit them in this repository: changes are overwritten by the next sync.
- Each generated skill folder holds a `.generated-from` file with the source commit and a content hash.
- Review the output of every step before you deploy an extension to an environment.

## Contributing

Open an issue to suggest a change to a skill.

## License

Apache License 2.0. See [LICENSE](LICENSE).
