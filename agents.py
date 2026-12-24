#!/usr/bin/env python3
"""Settings tool for this repo's OpenCode agents.

Standard library only, Python 3.8+. Every path is relative to the repo root
(the directory of this script), never to the current working directory.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_DIR = "~/.config/opencode"

KEY_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)[ \t]*=[ \t]*(.*)$")
NEEDS_IMAGE_RE = re.compile(r"#\s*needs:\s*image\b")
NEEDS_COMMENT_RE = re.compile(r"[ \t]*#[ \t]*needs:[^\r\n]*")
COMMAND_AGENT_RE = re.compile(r"^[ \t]*agent[ \t]*:[ \t]*(.+?)[ \t]*$")
MANIFEST_NAME = ".opencode-agents.manifest"
MANIFEST_PATH_RE = re.compile(r"^(agents|commands)/[^/\\]+\.md$")


class ToolError(Exception):
    """Base class for errors reported to the user."""


class OpencodeNotFound(ToolError):
    """Neither PATH nor ~/.opencode/bin/opencode has the opencode binary."""


class CatalogUnavailable(ToolError):
    """The catalog could not be fetched and no usable cache exists."""


@dataclass
class Settings:
    root: str = ROOT
    config_dir: str = DEFAULT_CONFIG_DIR
    config_dir_explicit: bool = False


@dataclass
class Agent:
    name: str
    assignable: bool
    needs_image: bool


@dataclass
class Command:
    name: str
    agent: Optional[str]


@dataclass
class Config:
    assignments: Dict[str, str] = field(default_factory=dict)
    disabled: List[str] = field(default_factory=list)
    unknown_keys: List[str] = field(default_factory=list)
    lines: List[str] = field(default_factory=list)


@dataclass
class Model:
    provider: str
    id: str
    variants: List[str]
    image: Optional[bool]


@dataclass
class Catalog:
    providers: Dict[str, List[Model]]
    fetched_at: Optional[float] = None
    stale: bool = False
    error: Optional[str] = None


# --- Agents and config -----------------------------------------------------


def discover_agents(agents_dir: str) -> List[Agent]:
    """Discover every agents/*.md, named by its file stem."""
    found = []
    if not os.path.isdir(agents_dir):
        return found
    for entry in sorted(os.listdir(agents_dir)):
        if not entry.endswith(".md"):
            continue
        path = os.path.join(agents_dir, entry)
        if not os.path.isfile(path):
            continue
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        assignable = False
        needs_image = False
        for line in text.splitlines():
            if not line.lstrip().startswith("model:"):
                continue
            if "{{MODEL}}" in line:
                assignable = True
            if NEEDS_IMAGE_RE.search(line):
                needs_image = True
        found.append(
            Agent(name=entry[:-3], assignable=assignable, needs_image=needs_image)
        )
    return found


def parse_command_agent(text: str) -> Optional[str]:
    """Read the `agent:` value from a command's YAML frontmatter."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        match = COMMAND_AGENT_RE.match(line)
        if match:
            value = match.group(1).strip().strip("'\"")
            return value or None
    return None


def discover_commands(commands_dir: str) -> List[Command]:
    """Discover every commands/*.md, named by its file stem."""
    found = []
    if not os.path.isdir(commands_dir):
        return found
    for entry in sorted(os.listdir(commands_dir)):
        if not entry.endswith(".md"):
            continue
        path = os.path.join(commands_dir, entry)
        if not os.path.isfile(path):
            continue
        with open(path, "r", encoding="utf-8", newline="") as handle:
            text = handle.read()
        found.append(
            Command(name=entry[:-3], agent=parse_command_agent(text))
        )
    return found


def load_config(
    path: str,
    agent_names: List[str],
    template_path: Optional[str] = None,
) -> Config:
    """Read agents.conf, or agents.example when the file is missing.

    Read-only: it never creates the file. Unknown keys stay in the raw lines
    for save_config and are recorded in unknown_keys for a notice.
    """
    source = path if os.path.exists(path) else template_path
    lines = []
    if source and os.path.exists(source):
        with open(source, "r", encoding="utf-8", newline="") as handle:
            lines = handle.read().splitlines(keepends=True)

    config = Config(assignments={name: "" for name in agent_names}, lines=lines)
    seen_unknown = set()
    disabled = []
    for line in lines:
        raw = line.rstrip("\r\n")
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = KEY_RE.match(raw)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if key == "disabled":
            disabled = list(
                dict.fromkeys(part.strip() for part in value.split(",") if part.strip())
            )
        elif key in config.assignments:
            config.assignments[key] = value
        elif key not in seen_unknown:
            seen_unknown.add(key)
            config.unknown_keys.append(key)
    config.disabled = disabled
    return config


def _default_newline(lines: List[str]) -> str:
    for line in lines:
        if line.endswith("\r\n"):
            return "\r\n"
        if line.endswith("\n"):
            return "\n"
    return "\n"


def save_config(path: str, config: Config, agent_names: List[str]) -> None:
    """Write agents.conf, rewriting only the lines of owned keys.

    Owned keys are the discovered agents plus `disabled`. Every other byte,
    including comments, unknown keys and user lines, is preserved.
    """
    names = list(agent_names)
    owned = {name: config.assignments.get(name, "") for name in names}
    owned["disabled"] = ",".join(config.disabled)

    emitted = set()
    out = []
    for line in config.lines:
        raw = line.rstrip("\r\n")
        ending = line[len(raw):]
        match = None
        if raw.strip() and not raw.lstrip().startswith("#"):
            match = KEY_RE.match(raw)
        if match and match.group(1) in owned:
            key = match.group(1)
            if key in emitted:
                continue
            emitted.add(key)
            out.append(key + "=" + owned[key] + ending)
        else:
            out.append(line)

    newline = _default_newline(config.lines)
    to_append = []
    for name in names:
        if name not in emitted and owned[name] != "":
            to_append.append(name + "=" + owned[name])
    if "disabled" not in emitted and owned["disabled"] != "":
        to_append.append("disabled=" + owned["disabled"])
    if to_append:
        if out and not out[-1].endswith(("\n", "\r")):
            out[-1] = out[-1] + newline
        for line in to_append:
            out.append(line + newline)

    config.lines = out
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write("".join(out))


def split_model_spec(value: str):
    """Split `provider/model#variant` into (provider/model, variant)."""
    value = (value or "").strip()
    if not value:
        return "", ""
    if "#" in value:
        model, variant = value.split("#", 1)
        return model.strip(), variant.strip()
    return value, ""


def parse_model_spec(value: str):
    """Split `provider/model[#variant]` into (provider, model, variant).

    The provider ends at the first `/`; the model id may contain more `/`
    characters. The variant follows the first `#`; an absent variant is the
    provider default (""). Returns None when there is no provider/model pair.
    """
    value = (value or "").strip()
    if "#" in value:
        value, variant = value.split("#", 1)
        variant = variant.strip()
    else:
        variant = ""
    if "/" not in value:
        return None
    provider, model_id = value.split("/", 1)
    provider = provider.strip()
    model_id = model_id.strip()
    if not provider or not model_id:
        return None
    return provider, model_id, variant


def find_model(catalog: Catalog, provider: str, model_id: str) -> Optional[Model]:
    for model in catalog.providers.get(provider, []):
        if model.id == model_id:
            return model
    return None


# --- Catalog ---------------------------------------------------------------


def find_opencode(path: Optional[str] = None, home: Optional[str] = None) -> Optional[str]:
    """Find opencode on PATH, falling back to ~/.opencode/bin/opencode."""
    if path is None:
        path = os.environ.get("PATH", "")
    if home is None:
        home = os.path.expanduser("~")

    found = shutil.which("opencode", path=path)
    if found:
        return found
    fallback = os.path.join(home, ".opencode", "bin", "opencode")
    if os.path.isfile(fallback) and os.access(fallback, os.X_OK):
        return fallback
    return None


def parse_catalog(payload) -> Catalog:
    """Turn the /api/model answer into providers -> models."""
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("catalog payload has no data array")

    providers: Dict[str, List[Model]] = {}
    for item in payload["data"]:
        if not isinstance(item, dict):
            continue
        provider = item.get("providerID")
        model_id = item.get("id")
        if not provider or not model_id:
            continue
        variants = []
        for variant in item.get("variants") or []:
            if isinstance(variant, dict) and variant.get("id"):
                variants.append(variant["id"])
        capabilities = item.get("capabilities")
        image = None
        if isinstance(capabilities, dict) and isinstance(capabilities.get("input"), list):
            image = "image" in capabilities["input"]
        providers.setdefault(provider, []).append(
            Model(provider=provider, id=model_id, variants=variants, image=image)
        )

    ordered = {}
    for provider in sorted(providers):
        ordered[provider] = sorted(providers[provider], key=lambda model: model.id)
    return Catalog(providers=ordered)


def cache_path(root: str) -> str:
    return os.path.join(root, ".tmp", "catalog.json")


def save_cache(root: str, payload, fetched_at: float) -> None:
    path = cache_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"fetched_at": fetched_at, "result": payload}, handle)
        handle.write("\n")


def load_cache(root: str) -> Optional[Catalog]:
    path = cache_path(root)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            stored = json.load(handle)
        if not isinstance(stored, dict) or "result" not in stored:
            return None
        catalog = parse_catalog(stored["result"])
        fetched_at = stored.get("fetched_at")
        catalog.fetched_at = float(fetched_at) if fetched_at is not None else None
        return catalog
    except Exception:
        return None


def _default_runner(cmd: List[str]):
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def fetch_catalog(
    root: str = ROOT,
    opencode: Optional[str] = None,
    runner=None,
    now: Optional[float] = None,
) -> Catalog:
    """Fetch the live catalog, cache it, or fall back to the stale cache."""
    if opencode is None:
        opencode = find_opencode()
    if opencode is None:
        raise OpencodeNotFound(
            "opencode not found on PATH or at ~/.opencode/bin/opencode"
        )

    run = _default_runner if runner is None else runner
    try:
        proc = run([opencode, "api", "GET", "/api/model"])
        if getattr(proc, "returncode", 1) != 0:
            detail = (getattr(proc, "stderr", "") or "").strip()
            message = "opencode api exited with {}{}".format(
                proc.returncode, ": " + detail if detail else ""
            )
            raise RuntimeError(message)
        payload = json.loads(proc.stdout)
        catalog = parse_catalog(payload)
    except Exception as exc:
        cached = load_cache(root)
        if cached is None:
            raise CatalogUnavailable(
                "could not fetch the model catalog ({}) and no cached catalog exists".format(
                    exc
                )
            ) from exc
        cached.stale = True
        cached.error = str(exc)
        return cached

    fetched_at = time.time() if now is None else now
    catalog.fetched_at = fetched_at
    try:
        save_cache(root, payload, fetched_at)
    except OSError:
        pass
    return catalog


def format_timestamp(timestamp: Optional[float]) -> str:
    if not timestamp:
        return "unknown time"
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def stale_notice(catalog: Catalog) -> str:
    reason = " ({})".format(catalog.error) if catalog.error else ""
    return "Warning: using stale catalog cached at {}{}.".format(
        format_timestamp(catalog.fetched_at), reason
    )


def filter_catalog(catalog: Catalog, query: Optional[str]) -> Catalog:
    if not query:
        return catalog
    needle = query.lower()
    providers = {}
    for provider, models in catalog.providers.items():
        matched = [
            model
            for model in models
            if needle in "{}/{}".format(provider, model.id).lower()
        ]
        if matched:
            providers[provider] = matched
    return Catalog(
        providers=providers,
        fetched_at=catalog.fetched_at,
        stale=catalog.stale,
        error=catalog.error,
    )


def format_catalog(catalog: Catalog, query: Optional[str] = None) -> List[str]:
    filtered = filter_catalog(catalog, query)
    lines = []
    total = 0
    provider_count = 0
    for provider in sorted(filtered.providers):
        models = filtered.providers[provider]
        if not models:
            continue
        provider_count += 1
        lines.append("{} ({} models)".format(provider, len(models)))
        for model in models:
            variants = ", ".join(model.variants) if model.variants else "-"
            tag = ""
            if model.image is True:
                tag = "  [image]"
            elif model.image is None:
                tag = "  [image?]"
            lines.append(
                "  {}  variants: {}{}".format(model.id, variants, tag)
            )
            total += 1
    lines.append("Total: {} models · {} providers".format(total, provider_count))
    return lines


def format_agent_row(agent: Agent, config: Config):
    state = "off" if agent.name in config.disabled else "on"
    if not agent.assignable:
        model = "uses the model picked in opencode"
        effort = "-"
    else:
        model_part, variant = split_model_spec(config.assignments.get(agent.name, ""))
        if not model_part:
            model = "(no model)"
            effort = "-"
        else:
            model = model_part
            effort = variant or "default"
    return agent.name, state, model, effort


def render_agent_rows(agents: List[Agent], config: Config) -> List[str]:
    rows = [format_agent_row(agent, config) for agent in agents]
    name_width = max([len(row[0]) for row in rows] + [4])
    return [
        "{}  {}  {}  effort: {}".format(
            name.ljust(name_width), state.ljust(3), model, effort
        )
        for name, state, model, effort in rows
    ]


def _load_state(settings: Settings):
    agents_list = discover_agents(os.path.join(settings.root, "agents"))
    names = [agent.name for agent in agents_list]
    conf_path = os.path.join(settings.root, "agents.conf")
    template_path = os.path.join(settings.root, "agents.example")
    config = load_config(conf_path, names, template_path)
    return agents_list, names, config, conf_path


def _notify_unknown_keys(config: Config, err) -> None:
    for key in config.unknown_keys:
        print("Notice: ignoring unknown agent key '{}'".format(key), file=err)


# --- Deploy ----------------------------------------------------------------


def render_agent_text(text: str, model_spec: Optional[str]) -> str:
    """Substitute {{MODEL}} literally and drop the `# needs:` marker."""
    if model_spec:
        text = text.replace("{{MODEL}}", model_spec)
    out = []
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("model:"):
            line = NEEDS_COMMENT_RE.sub("", line)
        out.append(line)
    return "".join(out)


def manifest_path(config_dir: str) -> str:
    return os.path.join(os.path.expanduser(config_dir), MANIFEST_NAME)


def load_manifest(config_dir: str) -> Optional[List[str]]:
    """Return the manifest paths, or None when there is no manifest yet."""
    path = manifest_path(config_dir)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise ToolError("cannot read manifest {}: {}".format(path, exc)) from exc
    if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
        raise ToolError("manifest {} is not a JSON list of paths".format(path))
    return data


def save_manifest(config_dir: str, paths: List[str]) -> None:
    path = manifest_path(config_dir)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(paths, handle)
        handle.write("\n")


def _target_path(config_dir: str, relative: str) -> Optional[str]:
    """Resolve a manifest relative path under config_dir, rejecting anything else."""
    if not MANIFEST_PATH_RE.match(relative):
        return None
    base = os.path.abspath(os.path.expanduser(config_dir))
    full = os.path.abspath(os.path.join(base, relative))
    if os.path.commonpath([base, full]) != base:
        return None
    return full


def _plan_deploy(settings: Settings, agents_list: List[Agent], config: Config):
    """Return (writes, rows): files to write and the summary lines."""
    writes = []
    rows = []
    deployed_agents = {}
    for agent in agents_list:
        disabled = agent.name in config.disabled
        assignment = config.assignments.get(agent.name, "").strip()
        deployed = not disabled and (not agent.assignable or assignment != "")
        deployed_agents[agent.name] = deployed
        if deployed:
            if agent.assignable:
                model_spec = assignment
                right = assignment
            else:
                model_spec = None
                right = "default"
            source = os.path.join(settings.root, "agents", agent.name + ".md")
            with open(source, "r", encoding="utf-8", newline="") as handle:
                text = handle.read()
            writes.append(
                ("agents/" + agent.name + ".md", render_agent_text(text, model_spec))
            )
        else:
            right = "off"
        rows.append((agent.name, right))

    commands_dir = os.path.join(settings.root, "commands")
    for command in discover_commands(commands_dir):
        deployed = command.agent is not None and deployed_agents.get(command.agent, False)
        if deployed:
            source = os.path.join(commands_dir, command.name + ".md")
            with open(source, "r", encoding="utf-8", newline="") as handle:
                text = handle.read()
            writes.append(("commands/" + command.name + ".md", text))
            rows.append((command.name, command.agent))
        else:
            rows.append((command.name, "off"))
    return writes, rows


def backup_targets(
    root: str,
    config_dir: str,
    relatives: List[str],
    timestamp: Optional[str] = None,
) -> Optional[str]:
    """Copy existing same-named targets into .tmp/deploy-backup-<timestamp>/."""
    existing = []
    for rel in relatives:
        full = _target_path(config_dir, rel)
        if full and os.path.isfile(full):
            existing.append((rel, full))
    if not existing:
        return None
    stamp = timestamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = os.path.join(root, ".tmp", "deploy-backup-" + stamp)
    for rel, full in existing:
        dest = os.path.join(backup_dir, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(full, dest)
    return backup_dir


def _is_default_config_dir(settings: Settings) -> bool:
    if settings.config_dir_explicit:
        return False
    configured = os.path.normpath(os.path.abspath(os.path.expanduser(settings.config_dir)))
    default = os.path.normpath(os.path.abspath(os.path.expanduser(DEFAULT_CONFIG_DIR)))
    return configured == default


def _apply_reload(opencode: Optional[str], runner, out) -> None:
    binary = opencode if opencode is not None else find_opencode()
    if not binary:
        print("Run: opencode reload", file=out)
        return
    run = _default_runner if runner is None else runner
    try:
        proc = run([binary, "reload"])
    except Exception:
        print("Run: opencode reload", file=out)
        return
    if getattr(proc, "returncode", 1) == 0:
        print("Reloaded opencode configuration.", file=out)
    else:
        print("Run: opencode reload", file=out)


def cmd_deploy(
    settings: Settings,
    opencode: Optional[str] = None,
    runner=None,
    out=None,
    err=None,
    timestamp: Optional[str] = None,
) -> int:
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    agents_list, _, config, _ = _load_state(settings)
    _notify_unknown_keys(config, err)
    config_dir = os.path.expanduser(settings.config_dir)

    try:
        old_manifest = load_manifest(config_dir)
    except ToolError as exc:
        print("Error: {}".format(exc), file=err)
        return 1

    writes, rows = _plan_deploy(settings, agents_list, config)
    deployed = set(rel for rel, _ in writes)

    if old_manifest is None:
        backup_dir = backup_targets(
            settings.root, config_dir, [rel for rel, _ in writes], timestamp
        )
        if backup_dir:
            print(
                "Backup saved to {}.".format(
                    os.path.relpath(backup_dir, settings.root)
                ),
                file=err,
            )

    for rel, content in writes:
        path = _target_path(config_dir, rel)
        if path is None:
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)

    for rel in old_manifest or []:
        if rel in deployed:
            continue
        path = _target_path(config_dir, rel)
        if path and os.path.isfile(path):
            os.remove(path)

    save_manifest(config_dir, [rel for rel, _ in writes])

    for name, right in rows:
        print("{} -> {}".format(name, right), file=out)

    if _is_default_config_dir(settings):
        _apply_reload(opencode, runner, out)
    return 0


# --- CLI -------------------------------------------------------------------


def cmd_list(settings: Settings, out=None, err=None) -> int:
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    agents_list, _, config, _ = _load_state(settings)
    _notify_unknown_keys(config, err)
    for line in render_agent_rows(agents_list, config):
        print(line, file=out)
    return 0


def cmd_set(
    settings: Settings,
    agent_name: str,
    model_spec: str,
    fetch=None,
    out=None,
    err=None,
) -> int:
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    agents_list, names, config, conf_path = _load_state(settings)
    _notify_unknown_keys(config, err)

    agent = next((a for a in agents_list if a.name == agent_name), None)
    if agent is None:
        print("Error: unknown agent '{}'.".format(agent_name), file=err)
        return 1
    if not agent.assignable:
        print(
            "Error: agent '{}' is not assignable (its model line has no {{{{MODEL}}}}).".format(
                agent_name
            ),
            file=err,
        )
        return 1

    parsed = parse_model_spec(model_spec)
    if parsed is None:
        print(
            "Error: invalid model '{}'; use provider/model[#variant].".format(
                model_spec
            ),
            file=err,
        )
        return 1

    fetcher = fetch_catalog if fetch is None else fetch
    try:
        catalog = fetcher(root=settings.root)
    except (OpencodeNotFound, CatalogUnavailable) as exc:
        print("Error: {}".format(exc), file=err)
        return 1
    if catalog.stale:
        print(stale_notice(catalog), file=err)

    provider, model_id, variant = parsed
    full = "{}/{}".format(provider, model_id)
    model = find_model(catalog, provider, model_id)
    if model is None:
        print("Error: model '{}' is not in the catalog.".format(full), file=err)
        return 1
    if variant and variant not in model.variants:
        if model.variants:
            print(
                "Error: model '{}' has no variant '{}'; available variants: {}.".format(
                    full, variant, ", ".join(model.variants)
                ),
                file=err,
            )
        else:
            print(
                "Error: model '{}' has no variants; omit it for the provider default.".format(
                    full
                ),
                file=err,
            )
        return 1
    if agent.needs_image:
        if model.image is False:
            print(
                "Error: agent '{}' needs image input and model '{}' does not accept images.".format(
                    agent_name, full
                ),
                file=err,
            )
            return 1
        if model.image is None:
            print(
                "Warning: the catalog does not say whether '{}' accepts image input; accepted for agent '{}'.".format(
                    full, agent_name
                ),
                file=err,
            )

    config.assignments[agent.name] = full + ("#" + variant if variant else "")
    save_config(conf_path, config, names)
    index = next(i for i, a in enumerate(agents_list) if a.name == agent_name)
    print(render_agent_rows(agents_list, config)[index], file=out)
    return 0


def _toggle_disabled(settings, agent_name, disabled, out, err) -> int:
    agents_list, names, config, conf_path = _load_state(settings)
    _notify_unknown_keys(config, err)

    agent = next((a for a in agents_list if a.name == agent_name), None)
    if agent is None:
        print("Error: unknown agent '{}'.".format(agent_name), file=err)
        return 1
    if disabled:
        if agent_name not in config.disabled:
            config.disabled.append(agent_name)
    else:
        config.disabled = [name for name in config.disabled if name != agent_name]
    save_config(conf_path, config, names)
    index = next(i for i, a in enumerate(agents_list) if a.name == agent_name)
    print(render_agent_rows(agents_list, config)[index], file=out)
    return 0


def cmd_enable(settings: Settings, agent_name: str, out=None, err=None) -> int:
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    return _toggle_disabled(settings, agent_name, False, out, err)


def cmd_disable(settings: Settings, agent_name: str, out=None, err=None) -> int:
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    return _toggle_disabled(settings, agent_name, True, out, err)


def cmd_models(
    settings: Optional[Settings] = None,
    query: Optional[str] = None,
    fetch=None,
    out=None,
    err=None,
) -> int:
    settings = settings or Settings()
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    fetcher = fetch_catalog if fetch is None else fetch
    try:
        catalog = fetcher(root=settings.root)
    except (OpencodeNotFound, CatalogUnavailable) as exc:
        print("Error: {}".format(exc), file=err)
        return 1
    if catalog.stale:
        print(stale_notice(catalog), file=err)
    for line in format_catalog(catalog, query):
        print(line, file=out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--config-dir",
        default=argparse.SUPPRESS,
        help="opencode config directory (default: ~/.config/opencode)",
    )
    parser = argparse.ArgumentParser(
        prog="agents.py",
        description="Configure models and effort for this repo's OpenCode agents.",
    )
    parser.add_argument(
        "--config-dir",
        default=None,
        help="opencode config directory (default: ~/.config/opencode)",
    )
    sub = parser.add_subparsers(dest="command")

    p_models = sub.add_parser(
        "models", parents=[common], help="show the live model catalog"
    )
    p_models.add_argument("filter", nargs="?", default=None, help="case-insensitive filter")
    sub.add_parser("list", parents=[common], help="show agents with state, model and effort")

    p_set = sub.add_parser(
        "set", parents=[common], help="assign a model and effort to an agent"
    )
    p_set.add_argument("agent", help="agent name")
    p_set.add_argument("model", help="provider/model[#variant]")
    p_enable = sub.add_parser("enable", parents=[common], help="enable an agent")
    p_enable.add_argument("agent", help="agent name")
    p_disable = sub.add_parser("disable", parents=[common], help="disable an agent")
    p_disable.add_argument("agent", help="agent name")
    sub.add_parser(
        "deploy",
        parents=[common],
        help="write agents and commands to the opencode config dir",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    raw_config_dir = getattr(args, "config_dir", None)
    settings = Settings(
        root=ROOT,
        config_dir=os.path.abspath(
            os.path.expanduser(raw_config_dir or DEFAULT_CONFIG_DIR)
        ),
        config_dir_explicit=raw_config_dir is not None,
    )

    if args.command == "models":
        return cmd_models(settings, args.filter)
    if args.command == "list":
        return cmd_list(settings)
    if args.command == "set":
        return cmd_set(settings, args.agent, args.model)
    if args.command == "enable":
        return cmd_enable(settings, args.agent)
    if args.command == "disable":
        return cmd_disable(settings, args.agent)
    if args.command == "deploy":
        return cmd_deploy(settings)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
