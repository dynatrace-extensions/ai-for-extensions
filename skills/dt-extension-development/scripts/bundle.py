#!/usr/bin/env python3
"""Hand-off between the build phase and the verify phase. Standard library only.

    bundle.py stage PROJECT [STAGE_DIR]
        Copy the project to STAGE_DIR (default: a new directory in the system temp folder) for building. The built extension name starts with `custom:`: when the
        project's name does not, the staged descriptor gets the prefix. The project itself is never edited.
        Prints JSON: stage_dir, project_name, built_name, version, renamed.

    bundle.py report PROJECT BUNDLE --project-name NAME --tool TOOL [--platform P ...] [--key-path PATH]
        [--remove-stage STAGE_DIR]
        Move the signed BUNDLE into PROJECT/dist (older bundles and reports are removed) and write
        PROJECT/dist/build-report.json. Name and version come from the descriptor packaged in the bundle.
        The report holds the key's path only, never its contents. --remove-stage deletes the stage directory
        afterwards; it refuses any directory outside the system temp folder.

    bundle.py check PROJECT
        Verify the preconditions for uploading: report and bundle exist, the bundle's name and version match
        the report and the project's descriptor, every `pipelinePath` / `sourcePath` registered in the descriptor is in
        the bundle, every packaged `openpipeline/*.pipeline.json|*.source.json` is registered, and no project file is
        newer than the bundle.
        Exit 1 and one line per failed precondition otherwise.
"""
import argparse
import io
import json
import posixpath
import re
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

PREFIX = "custom:"
DESCRIPTOR = Path("extension") / "extension.yaml"
REPORT_NAME = "build-report.json"
IGNORED_DIRS = {"dist", ".git", ".venv", "venv", "__pycache__", "build", ".idea", ".vscode", ".history", ".ruff_cache", "secrets"}
IGNORED_SUFFIXES = (".pyc", ".egg-info", ".pem", ".key")


def fail(message: str):
    sys.exit(f"bundle.py: {message}")


def read_field(descriptor_text: str, field: str) -> str:
    """Top-level scalar from the descriptor text (`name`, `version`), without a YAML parser."""
    match = re.search(rf"^{field}:\s*[\"']?([^\"'#\r\n]+?)[\"']?\s*(?:#.*)?$", descriptor_text, re.M)
    if not match:
        fail(f"descriptor has no top-level `{field}:`")
    return match.group(1).strip()


def built_name_for(project_name: str) -> str:
    return project_name if project_name.startswith(PREFIX) else PREFIX + project_name


def is_activation_file(relative: Path) -> bool:
    """A monitoring configuration kept at the project root (`activation.json`, `activation-prod.json`): it is
    applied to a tenant, never packaged, so editing it does not make the bundle stale."""
    return len(relative.parts) == 1 and relative.name.startswith("activation") and relative.suffix == ".json"


def is_ignored(relative: Path) -> bool:
    return any(part in IGNORED_DIRS or part.endswith(IGNORED_SUFFIXES) for part in relative.parts) or \
        relative.suffix == ".pyc" or is_activation_file(relative)


def project_files(project: Path):
    for path in project.rglob("*"):
        if path.is_file() and not is_ignored(path.relative_to(project)):
            yield path


def read_packaged_descriptor(bundle: Path) -> str:
    """The descriptor inside a signed bundle: the outer zip holds `extension.zip` and its signature."""
    with zipfile.ZipFile(bundle) as outer:
        names = outer.namelist()
        if "extension.zip" in names:
            with zipfile.ZipFile(io.BytesIO(outer.read("extension.zip"))) as inner:
                if "extension.yaml" in inner.namelist():
                    return inner.read("extension.yaml").decode("utf-8")
        elif "extension.yaml" in names:
            return outer.read("extension.yaml").decode("utf-8")
    fail(f"{bundle.name} has no extension.yaml; is it an extension bundle?")


def read_packaged_names(bundle: Path) -> set:
    """File names inside the signed bundle's `extension.zip`."""
    with zipfile.ZipFile(bundle) as outer:
        if "extension.zip" in outer.namelist():
            with zipfile.ZipFile(io.BytesIO(outer.read("extension.zip"))) as inner:
                return set(inner.namelist())
        return set(outer.namelist())


def stage(project: Path, stage_dir: Path = None) -> dict:
    if stage_dir is None:  # ephemeral by default: a fresh directory in the system temp folder
        stage_dir = Path(tempfile.mkdtemp(prefix="dt-ext-stage-"))
    descriptor_path = project / DESCRIPTOR
    if not descriptor_path.is_file():
        fail(f"{DESCRIPTOR.as_posix()} not found in {project}")
    if stage_dir.exists() and any(stage_dir.iterdir()):
        fail(f"{stage_dir} is not empty")
    text = descriptor_path.read_text(encoding="utf-8")
    project_name = read_field(text, "name")
    built_name = built_name_for(project_name)
    for path in project_files(project):
        target = stage_dir / path.relative_to(project)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    if built_name != project_name:
        staged = stage_dir / DESCRIPTOR
        staged.write_text(re.sub(r"^name:.*$", f"name: {built_name}", text, count=1, flags=re.M), encoding="utf-8")
    return {"stage_dir": str(stage_dir), "project_name": project_name, "built_name": built_name,
            "version": read_field(text, "version"), "renamed": built_name != project_name}


def check_stage_removable(stage_dir: Path) -> Path:
    """Return the resolved stage directory when it lives in the system temp folder; fail otherwise."""
    temp_root = Path(tempfile.gettempdir()).resolve()
    resolved = stage_dir.resolve()
    if resolved == temp_root or temp_root not in resolved.parents:
        fail(f"refusing to remove {stage_dir}: not inside {temp_root}")
    return resolved


def remove_stage(stage_dir: Path) -> None:
    """Delete a stage directory, only when it lives in the system temp folder. A failed removal is an error."""
    resolved = check_stage_removable(stage_dir)
    try:
        shutil.rmtree(resolved)
    except OSError as error:
        fail(f"could not remove {stage_dir}: {error}")


def report(project: Path, bundle: Path, project_name: str, tool: str, platforms, key_path) -> dict:
    packaged = read_packaged_descriptor(bundle)
    built_name, version = read_field(packaged, "name"), read_field(packaged, "version")
    if not built_name.startswith(PREFIX):
        fail(f"bundle name {built_name} does not start with {PREFIX}")
    if built_name_for(project_name) != built_name:
        fail(f"bundle name {built_name} does not match project name {project_name}")
    dist = project / "dist"
    dist.mkdir(exist_ok=True)
    final = dist / bundle.name
    shutil.move(str(bundle), final)  # move first: a failed move keeps the previous bundle
    for old in list(dist.glob("*.zip")) + [dist / REPORT_NAME]:
        if old != final:
            old.unlink(missing_ok=True)
    data = {
        "bundle": final.relative_to(project).as_posix(),
        "project_name": project_name,
        "built_name": built_name,
        "version": version,
        "tool": tool,
        "platforms": platforms or [],
        "key_path": key_path or "",
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (dist / REPORT_NAME).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


def check(project: Path) -> list:
    """Return one message per failed precondition."""
    report_path = project / "dist" / REPORT_NAME
    if not report_path.is_file():
        return [f"no build report at dist/{REPORT_NAME}: run the build phase"]
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
        missing = [key for key in ("bundle", "built_name", "version") if key not in data]
    except (ValueError, TypeError):
        return [f"dist/{REPORT_NAME} is not valid JSON: run the build phase"]
    if missing:
        return [f"dist/{REPORT_NAME} lacks {', '.join(missing)}: run the build phase"]
    bundle = project / data["bundle"]
    if not bundle.is_file():
        return [f"bundle {data['bundle']} is missing: run the build phase"]
    problems = []
    packaged = read_packaged_descriptor(bundle)
    if (read_field(packaged, "name"), read_field(packaged, "version")) != (data["built_name"], data["version"]):
        problems.append("the bundle's name or version differs from the build report")
    packaged_names = read_packaged_names(bundle)
    registered_paths = {posixpath.normpath(path) for path in
                        re.findall(r"^[\s-]*(?:pipelinePath|sourcePath):\s*['\"]?([^\s'\"]+)", packaged, flags=re.M)}
    for registered in sorted(registered_paths - packaged_names):  # e.g. openpipeline/ at the project root instead of extension/
        problems.append(f"{registered} is registered in extension.yaml but not in the bundle: keep it under extension/")
    for name in sorted(packaged_names):  # a packaged but unregistered file is silently unused (e.g. a source that routes nothing)
        if name.startswith("openpipeline/") and name.endswith((".pipeline.json", ".source.json")) and name not in registered_paths:
            problems.append(f"{name} is in the bundle but not registered under openpipeline: in extension.yaml")
    descriptor_path = project / DESCRIPTOR
    if descriptor_path.is_file():
        text = descriptor_path.read_text(encoding="utf-8")
        if built_name_for(read_field(text, "name")) != data["built_name"]:
            problems.append(f"project name {read_field(text, 'name')} no longer matches the bundle ({data['built_name']})")
        if read_field(text, "version") != data["version"]:
            problems.append(f"project version {read_field(text, 'version')} differs from the bundle ({data['version']})")
    built_at = bundle.stat().st_mtime
    newer = sorted(p.relative_to(project).as_posix() for p in project_files(project) if p.stat().st_mtime > built_at)
    if newer:
        shown = ", ".join(newer[:5]) + (f" and {len(newer) - 5} more" if len(newer) > 5 else "")
        problems.append(f"changed after the build: {shown}")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    stage_cmd = commands.add_parser("stage")
    stage_cmd.add_argument("project", type=Path)
    stage_cmd.add_argument("stage_dir", type=Path, nargs="?", default=None)
    report_cmd = commands.add_parser("report")
    report_cmd.add_argument("project", type=Path)
    report_cmd.add_argument("bundle", type=Path)
    report_cmd.add_argument("--project-name", required=True)
    report_cmd.add_argument("--tool", required=True)
    report_cmd.add_argument("--platform", action="append", default=[])
    report_cmd.add_argument("--key-path", default="")
    report_cmd.add_argument("--remove-stage", type=Path, default=None,
                            help="stage directory to delete after the report (must be in the system temp folder)")
    check_cmd = commands.add_parser("check")
    check_cmd.add_argument("project", type=Path)
    args = parser.parse_args(argv)

    project = args.project.resolve()
    if args.command == "stage":
        print(json.dumps(stage(project, args.stage_dir.resolve() if args.stage_dir else None), indent=2))
    elif args.command == "report":
        # Validate the stage path before any side effect, so a refused path leaves the bundle and report untouched.
        if args.remove_stage:
            check_stage_removable(args.remove_stage)
        print(json.dumps(report(project, args.bundle.resolve(), args.project_name, args.tool,
                                args.platform, args.key_path), indent=2))
        if args.remove_stage:
            remove_stage(args.remove_stage)
    else:
        problems = check(project)
        for problem in problems:
            print(problem)
        if problems:
            sys.exit(1)
        print("ok")


if __name__ == "__main__":
    main()
