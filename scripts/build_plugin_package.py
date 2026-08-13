#!/usr/bin/env python3
"""Build and validate a deterministic installable Codex plugin artifact."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import uuid
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME = "read-between"
ARCHIVE_NAME = f"{SKILL_NAME}.zip"
FIXED_MTIME = 946684800  # 2000-01-01T00:00:00Z
FIXED_ZIP_TIME = (2000, 1, 1, 0, 0, 0)
SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)(?:\."
    r"(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)
HEX_COLOR_RE = re.compile(r"^#[0-9A-F]{6}$", re.IGNORECASE)
TODO_MARKER = "[TODO:"

ROOT_FILES = {
    "SKILL.md",
    "README.md",
    "README.en.md",
    "ARCHITECTURE.md",
    "CHANGELOG-v1.md",
    "CHANGELOG-v2.md",
    "LICENSE",
}
SKILL_PREFIXES = ("agents/", "assets/", "references/", "examples/")
COMMUNITY_FILES = {
    ".github/CODE_OF_CONDUCT.md",
    ".github/CONTRIBUTING.md",
    ".github/SECURITY.md",
    ".github/SUPPORT.md",
}
PLUGIN_ASSETS = {
    "assets/icon-small.png",
    "assets/icon-large.png",
    "assets/social-preview.png",
}
PLUGIN_KEYS = {
    "id",
    "name",
    "version",
    "description",
    "skills",
    "apps",
    "mcpServers",
    "interface",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
}
INTERFACE_KEYS = {
    "displayName",
    "shortDescription",
    "longDescription",
    "developerName",
    "category",
    "capabilities",
    "websiteURL",
    "privacyPolicyURL",
    "termsOfServiceURL",
    "brandColor",
    "composerIcon",
    "logo",
    "logoDark",
    "screenshots",
    "defaultPrompt",
    "default_prompt",
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="New plugin directory named read-between; content comes from the Git index",
    )
    parser.add_argument(
        "--zip-output",
        type=Path,
        help="New archive named read-between.zip (default: beside --output)",
    )
    parser.add_argument(
        "--codex-home",
        type=Path,
        help="Optional Codex home whose official skill and plugin validators must pass",
    )
    return parser.parse_args(argv)


def git_index() -> dict[str, str]:
    result = subprocess.run(
        ["git", "ls-files", "--stage", "-z"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    entries: dict[str, str] = {}
    for record in result.stdout.split(b"\0"):
        if not record:
            continue
        metadata, raw_path = record.split(b"\t", 1)
        mode, _object_id, stage = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if stage != "0":
            raise ValueError(f"unmerged Git index entry cannot be packaged: {path}")
        if mode == "120000":
            raise ValueError(f"symbolic links are not allowed in the plugin package: {path}")
        if mode not in {"100644", "100755"}:
            raise ValueError(f"unsupported Git mode {mode} for package file: {path}")
        entries[path] = mode
    return entries


def staged_bytes(path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f":{path}"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    ).stdout


def is_runtime_script(path: str) -> bool:
    pure = PurePosixPath(path)
    return (
        pure.parent == PurePosixPath("scripts")
        and pure.suffix in {".py", ".ps1"}
        and pure.name != "build_plugin_package.py"
    )


def skill_paths(entries: dict[str, str]) -> list[str]:
    selected = []
    for path in entries:
        if path in ROOT_FILES or path in COMMUNITY_FILES:
            selected.append(path)
        elif path.startswith(SKILL_PREFIXES):
            selected.append(path)
        elif is_runtime_script(path):
            selected.append(path)
    return sorted(selected)


def path_is_within(candidate: Path, parent: Path) -> bool:
    try:
        candidate.relative_to(parent)
        return True
    except ValueError:
        return False


def ensure_safe_outputs(output: Path, zip_output: Path | None) -> tuple[Path, Path]:
    output = output.expanduser().resolve()
    if output.name != SKILL_NAME:
        raise ValueError(f"output basename must be exactly '{SKILL_NAME}'")
    archive = (
        zip_output.expanduser().resolve()
        if zip_output is not None
        else output.with_suffix(".zip")
    )
    if archive.name != ARCHIVE_NAME:
        raise ValueError(f"zip output basename must be exactly '{ARCHIVE_NAME}'")
    for label, path in (("output", output), ("zip output", archive)):
        if path == ROOT or path_is_within(path, ROOT):
            raise ValueError(
                f"{label} must be outside the source root to prevent recursive packaging"
            )
        if path.exists():
            kind = "directory" if label == "output" else "file"
            raise ValueError(f"{label} must be a new {kind}: {path}")
    if path_is_within(archive, output):
        raise ValueError("zip output cannot be inside the plugin output directory")
    return output, archive


def write_index_file(
    destination: Path,
    source_path: str,
    git_mode: str,
    file_modes: dict[str, int],
    staging: Path,
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(staged_bytes(source_path))
    mode = 0o755 if git_mode == "100755" else 0o644
    destination.chmod(mode)
    file_modes[destination.relative_to(staging).as_posix()] = mode


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def non_empty_string(payload: dict, key: str, errors: list[str], prefix: str = ""):
    value = payload.get(key)
    label = f"{prefix}.{key}" if prefix else key
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label} must be a non-empty string")
        return None
    return value


def reject_todo(value, errors: list[str], location: str = "$") -> None:
    if isinstance(value, str) and TODO_MARKER in value:
        errors.append(f"{location} contains an unfinished marker")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            reject_todo(item, errors, f"{location}[{index}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            reject_todo(item, errors, f"{location}.{key}")


def validate_https(value, label: str, errors: list[str]) -> None:
    if value is None:
        return
    parsed = urlparse(value) if isinstance(value, str) else None
    if parsed is None or parsed.scheme != "https" or not parsed.netloc:
        errors.append(f"{label} must be an absolute https URL")


def validate_asset(plugin_root: Path, raw_path, label: str, errors: list[str]) -> None:
    if not isinstance(raw_path, str) or not raw_path.strip() or "\\" in raw_path:
        errors.append(f"{label} must be a non-empty POSIX relative path")
        return
    pure = PurePosixPath(raw_path)
    if pure.is_absolute() or any(part == ".." for part in pure.parts):
        errors.append(f"{label} must stay inside the plugin archive")
        return
    resolved = (plugin_root / Path(*pure.parts)).resolve()
    if not path_is_within(resolved, plugin_root.resolve()):
        errors.append(f"{label} must stay inside the plugin archive")
    elif not resolved.is_file():
        errors.append(f"{label} points to a missing file")


def normalize_contract_path(raw_path) -> str | None:
    if not isinstance(raw_path, str) or not raw_path.strip() or "\\" in raw_path:
        return None
    pure = PurePosixPath(raw_path)
    if pure.is_absolute() or any(part == ".." for part in pure.parts):
        return None
    normalized = pure.as_posix().rstrip("/")
    return normalized or None


def validate_builtin_plugin(plugin_root: Path) -> None:
    """Enforce the release's plugin contract without external dependencies."""
    errors: list[str] = []
    manifest_path = plugin_root / ".codex-plugin" / "plugin.json"
    try:
        manifest = json.loads(
            manifest_path.read_text(encoding="utf-8"),
            object_pairs_hook=unique_json_object,
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise ValueError(f"plugin manifest is not valid strict JSON: {error}") from error
    if not isinstance(manifest, dict):
        raise ValueError("plugin manifest must contain a JSON object")

    reject_todo(manifest, errors)
    unknown = sorted(set(manifest) - PLUGIN_KEYS)
    if unknown:
        errors.append("unsupported top-level fields: " + ", ".join(unknown))
    name = non_empty_string(manifest, "name", errors)
    if name is not None and name != SKILL_NAME:
        errors.append(f"name must be '{SKILL_NAME}'")
    version = non_empty_string(manifest, "version", errors)
    if version is not None and SEMVER_RE.fullmatch(version) is None:
        errors.append("version must be strict semver")
    non_empty_string(manifest, "description", errors)
    if "id" in manifest and (
        not isinstance(manifest["id"], str) or not manifest["id"].strip()
    ):
        errors.append("id must be a non-empty string when present")

    skills = manifest.get("skills")
    if normalize_contract_path(skills) != "skills":
        errors.append("skills must resolve to './skills/'")
    if "apps" in manifest or "mcpServers" in manifest:
        errors.append("apps and mcpServers are unsupported by this skills-only release")

    author = manifest.get("author")
    if not isinstance(author, dict):
        errors.append("author must be an object")
    else:
        author_unknown = sorted(set(author) - {"name", "email", "url"})
        if author_unknown:
            errors.append("unsupported author fields: " + ", ".join(author_unknown))
        non_empty_string(author, "name", errors, "author")
        validate_https(author.get("url"), "author.url", errors)
        if "email" in author and (
            not isinstance(author["email"], str) or not author["email"].strip()
        ):
            errors.append("author.email must be a non-empty string when present")
    for field in ("homepage", "repository"):
        validate_https(manifest.get(field), field, errors)
    for field in ("license",):
        non_empty_string(manifest, field, errors)
    keywords = manifest.get("keywords")
    if not isinstance(keywords, list) or not keywords or not all(
        isinstance(item, str) and item.strip() for item in keywords
    ):
        errors.append("keywords must be a non-empty array of strings")

    interface = manifest.get("interface")
    if not isinstance(interface, dict):
        errors.append("interface must be an object")
    else:
        interface_unknown = sorted(set(interface) - INTERFACE_KEYS)
        if interface_unknown:
            errors.append(
                "unsupported interface fields: " + ", ".join(interface_unknown)
            )
        for field in (
            "displayName",
            "shortDescription",
            "longDescription",
            "developerName",
            "category",
        ):
            non_empty_string(interface, field, errors, "interface")
        capabilities = interface.get("capabilities")
        if not isinstance(capabilities, list) or not capabilities or not all(
            isinstance(item, str) and item.strip() for item in capabilities
        ):
            errors.append("interface.capabilities must be a non-empty array of strings")
        prompt_keys = [
            key for key in ("defaultPrompt", "default_prompt") if key in interface
        ]
        if len(prompt_keys) != 1:
            errors.append("interface must define exactly one default prompt field")
        else:
            prompts = interface[prompt_keys[0]]
            if isinstance(prompts, str):
                prompts = [prompts]
            if not isinstance(prompts, list) or not 1 <= len(prompts) <= 3 or not all(
                isinstance(item, str) and item.strip() and len(item) <= 128
                for item in prompts
            ):
                errors.append("default prompts must be 1-3 non-empty strings of at most 128 characters")
            elif not any(f"${SKILL_NAME}" in item for item in prompts):
                errors.append(f"a default prompt must explicitly invoke ${SKILL_NAME}")
        for field in ("websiteURL", "privacyPolicyURL", "termsOfServiceURL"):
            validate_https(interface.get(field), f"interface.{field}", errors)
        color = interface.get("brandColor")
        if color is not None and (
            not isinstance(color, str) or HEX_COLOR_RE.fullmatch(color) is None
        ):
            errors.append("interface.brandColor must use #RRGGBB")
        for field in ("composerIcon", "logo", "logoDark"):
            if field in interface:
                validate_asset(
                    plugin_root, interface[field], f"interface.{field}", errors
                )
        screenshots = interface.get("screenshots", [])
        if not isinstance(screenshots, list):
            errors.append("interface.screenshots must be an array")
        else:
            for index, raw_path in enumerate(screenshots):
                validate_asset(
                    plugin_root,
                    raw_path,
                    f"interface.screenshots[{index}]",
                    errors,
                )

    skill_root = plugin_root / "skills" / SKILL_NAME
    skill_md = skill_root / "SKILL.md"
    if not skill_md.is_file():
        errors.append(f"skills/{SKILL_NAME}/SKILL.md is required")
    else:
        content = skill_md.read_text(encoding="utf-8")
        frontmatter = re.match(r"^---\n(.*?)\n---(?:\n|$)", content, re.DOTALL)
        if frontmatter is None:
            errors.append("packaged SKILL.md must have closed YAML frontmatter")
        else:
            header = frontmatter.group(1)
            if re.search(r"(?m)^name:\s*read-between\s*$", header) is None:
                errors.append("packaged SKILL.md name must be read-between")
            if re.search(r"(?m)^description:\s*[>|]?\s*\S", header) is None:
                errors.append("packaged SKILL.md needs a non-empty description")

    if errors:
        raise ValueError("plugin manifest/package contract failed: " + "; ".join(errors))


def run_checked(command: list[str], cwd: Path, label: str) -> None:
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["PYTHONUTF8"] = "1"
    result = subprocess.run(
        command,
        cwd=cwd,
        env=environment,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=180,
        check=False,
    )
    if result.returncode != 0:
        raise ValueError(
            f"{label} failed ({result.returncode}):\n{result.stdout}{result.stderr}"
        )


def validate_staging(plugin_root: Path, codex_home: Path | None) -> list[str]:
    validate_builtin_plugin(plugin_root)
    skill_root = plugin_root / "skills" / SKILL_NAME
    validator = skill_root / "scripts" / "validate_skill.py"
    powershell_validator = skill_root / "scripts" / "validate_powershell_compat.py"
    for path in (validator, powershell_validator):
        if not path.is_file():
            raise ValueError(f"staged release validator is missing: {path.name}")

    run_checked(
        [sys.executable, "-B", str(validator), "--skill-root", str(skill_root)],
        skill_root,
        "packaged full validation",
    )
    run_checked(
        [
            sys.executable,
            "-B",
            str(validator),
            "--skill-root",
            str(skill_root),
            "--runtime",
        ],
        skill_root,
        "packaged runtime validation",
    )
    run_checked(
        [
            sys.executable,
            "-B",
            str(powershell_validator),
            "--skill-root",
            str(skill_root),
        ],
        skill_root,
        "packaged PowerShell contract/parse/smoke validation",
    )
    completed = ["built-in plugin schema", "full", "runtime", "PowerShell"]

    if codex_home is not None:
        codex_home = codex_home.expanduser().resolve()
        official = (
            (
                codex_home
                / "skills"
                / ".system"
                / "skill-creator"
                / "scripts"
                / "quick_validate.py",
                skill_root,
                "official skill validation",
            ),
            (
                codex_home
                / "skills"
                / ".system"
                / "plugin-creator"
                / "scripts"
                / "validate_plugin.py",
                plugin_root,
                "official plugin validation",
            ),
        )
        for script, target, label in official:
            if not script.is_file():
                raise ValueError(f"{label} requested but validator is missing: {script}")
            run_checked([sys.executable, "-B", str(script), str(target)], plugin_root, label)
        completed.append("official skill/plugin")
    return completed


def normalize_tree(staging: Path, file_modes: dict[str, int]) -> None:
    files = sorted(path for path in staging.rglob("*") if path.is_file())
    for path in files:
        relative = path.relative_to(staging).as_posix()
        mode = file_modes.get(relative)
        if mode not in {0o644, 0o755}:
            raise ValueError(f"missing normalized mode for staged file: {relative}")
        path.chmod(mode)
        # Git-index symlinks are rejected before extraction, so following a link
        # is impossible here. Omitting follow_symlinks keeps Windows compatible.
        os.utime(path, (FIXED_MTIME, FIXED_MTIME))
    directories = sorted(
        (path for path in staging.rglob("*") if path.is_dir()),
        key=lambda path: len(path.parts),
        reverse=True,
    )
    for path in [*directories, staging]:
        path.chmod(0o755)
        os.utime(path, (FIXED_MTIME, FIXED_MTIME))


def build_deterministic_zip(
    staging: Path, archive_path: Path, file_modes: dict[str, int]
) -> None:
    with zipfile.ZipFile(
        archive_path,
        mode="x",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as archive:
        for path in sorted(item for item in staging.rglob("*") if item.is_file()):
            relative = path.relative_to(staging).as_posix()
            mode = file_modes[relative]
            info = zipfile.ZipInfo(f"{SKILL_NAME}/{relative}", FIXED_ZIP_TIME)
            info.create_system = 3
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(
                info,
                path.read_bytes(),
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=9,
            )


def build_plugin(
    output: Path,
    zip_output: Path | None = None,
    codex_home: Path | None = None,
) -> tuple[Path, Path, list[str]]:
    output, archive = ensure_safe_outputs(output, zip_output)
    entries = git_index()
    required = {".codex-plugin/plugin.json", "SKILL.md", *PLUGIN_ASSETS}
    missing = sorted(required - entries.keys())
    if missing:
        raise ValueError(
            "required package files are not staged in the Git index: " + ", ".join(missing)
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    archive.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.parent / f".{output.name}.tmp-{uuid.uuid4().hex}"
    temporary_archive = archive.parent / f".{archive.name}.tmp-{uuid.uuid4().hex}"
    file_modes: dict[str, int] = {}
    published_tree = False
    published_archive = False
    try:
        write_index_file(
            temporary / ".codex-plugin" / "plugin.json",
            ".codex-plugin/plugin.json",
            entries[".codex-plugin/plugin.json"],
            file_modes,
            temporary,
        )
        for path in sorted(PLUGIN_ASSETS):
            write_index_file(
                temporary / Path(PurePosixPath(path)),
                path,
                entries[path],
                file_modes,
                temporary,
            )

        packaged_skill = temporary / "skills" / SKILL_NAME
        for path in skill_paths(entries):
            write_index_file(
                packaged_skill / Path(PurePosixPath(path)),
                path,
                entries[path],
                file_modes,
                temporary,
            )

        if (packaged_skill / "SKILL.md").read_bytes() != staged_bytes("SKILL.md"):
            raise ValueError("packaged SKILL.md does not match the canonical Git index entry")
        validations = validate_staging(temporary, codex_home)
        normalize_tree(temporary, file_modes)
        build_deterministic_zip(temporary, temporary_archive, file_modes)

        temporary.replace(output)
        published_tree = True
        temporary_archive.replace(archive)
        published_archive = True
    except BaseException:
        if published_archive:
            archive.unlink(missing_ok=True)
        if published_tree:
            shutil.rmtree(output, ignore_errors=True)
        shutil.rmtree(temporary, ignore_errors=True)
        temporary_archive.unlink(missing_ok=True)
        raise

    return output, archive, validations


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        plugin_root, archive, validations = build_plugin(
            args.output, args.zip_output, args.codex_home
        )
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Staging validation passed: " + ", ".join(validations))
    print(f"Plugin tree built from Git index: {plugin_root}")
    print(f"Deterministic plugin archive built: {archive}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
