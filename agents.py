#!/usr/bin/env python3
"""Settings tool for this repo's OpenCode agents.

Standard library only, Python 3.8+. Every path is relative to the repo root
(the directory of this script), never to the current working directory.
"""

import argparse
import io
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
TOP_MODE_RE = re.compile(r"^mode[ \t]*:[ \t]*(.*)$")
TOP_MODEL_RE = re.compile(r"^model[ \t]*:[ \t]*(.*)$")
NEEDS_IMAGE_RE = re.compile(r"#\s*needs:\s*image\b")
NEEDS_COMMENT_RE = re.compile(r"[ \t]*#[ \t]*needs:[^\r\n]*")
YAML_COMMENT_RE = re.compile(r"(?:^|[ \t]+)#.*$")
COMMAND_AGENT_RE = re.compile(r"^[ \t]*agent[ \t]*:[ \t]*(.+?)[ \t]*$")
MANIFEST_NAME = ".opencode-agents.manifest"
MANIFEST_PATH_RE = re.compile(r"^(agents|commands)/[^/\\]+\.md$")

VALID_MODES = ("primary", "subagent", "all")
PRIMARY_WARNING = (
    "Warning: {} is main-agent only: other agents can no longer spawn it."
)
MIND_SUBAGENT_WARNING = (
    "Warning: mind is subagent only. /start and /update switch the session to "
    "mind; check that this still works in your opencode."
)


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
    model_shape: str = "none"
    needs_image: bool = False
    mode: Optional[str] = None
    model_value: Optional[str] = None


@dataclass
class Command:
    name: str
    agent: Optional[str]


@dataclass
class Config:
    assignments: Dict[str, str] = field(default_factory=dict)
    modes: Dict[str, str] = field(default_factory=dict)
    use_selected_model: Dict[str, str] = field(default_factory=dict)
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


def _frontmatter_close(lines: List[str]) -> Optional[int]:
    """Index of the closing fence, or None when the frontmatter is unreadable."""
    if not lines or lines[0].strip() != "---":
        return None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return index
    return None


def _frontmatter_lines(text: str) -> List[str]:
    """Return the lines strictly between the frontmatter fences."""
    lines = text.splitlines()
    close = _frontmatter_close(lines)
    if close is None:
        return []
    return lines[1:close]


def _parse_frontmatter_scalar(raw: str) -> str:
    """Read a YAML scalar's text: drop a trailing comment and outer quotes."""
    value = raw.strip()
    if value[:1] in ("'", '"'):
        quote = value[0]
        end = value.find(quote, 1)
        if end != -1:
            return value[1:end]
    return YAML_COMMENT_RE.sub("", value).strip().strip("'\"")


def discover_agents(agents_dir: str) -> List[Agent]:
    """Discover every agents/*.md, named by its file stem.

    Only the frontmatter is read: the model line shape (placeholder, none or
    fixed), the `# needs: image` marker, the file's mode and a fixed model id.
    """
    found = []
    if not os.path.isdir(agents_dir):
        return found
    for entry in sorted(os.listdir(agents_dir)):
        if not entry.endswith(".md"):
            continue
        path = os.path.join(agents_dir, entry)
        if not os.path.isfile(path):
            continue
        with open(path, "r", encoding="utf-8-sig") as handle:
            text = handle.read()
        model_shape = "none"
        model_value = None
        needs_image = False
        mode = None
        for line in _frontmatter_lines(text):
            match = TOP_MODEL_RE.match(line)
            if match:
                rest = match.group(1)
                if NEEDS_IMAGE_RE.search(rest):
                    needs_image = True
                value = _parse_frontmatter_scalar(
                    NEEDS_COMMENT_RE.sub("", rest)
                )
                if "{{MODEL}}" in value:
                    model_shape = "placeholder"
                    model_value = None
                elif value:
                    model_shape = "fixed"
                    model_value = value
                else:
                    model_shape = "none"
                    model_value = None
                continue
            match = TOP_MODE_RE.match(line)
            if match:
                value = _parse_frontmatter_scalar(match.group(1))
                mode = value or None
        found.append(
            Agent(
                name=entry[:-3],
                model_shape=model_shape,
                needs_image=needs_image,
                mode=mode,
                model_value=model_value,
            )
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

    config = Config(
        assignments={name: "" for name in agent_names},
        modes={name: "" for name in agent_names},
        use_selected_model={name: "" for name in agent_names},
        lines=lines,
    )
    mode_keys = {name + ".mode": name for name in agent_names}
    switch_keys = {name + ".use_selected_model": name for name in agent_names}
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
        elif key in mode_keys:
            config.modes[mode_keys[key]] = value
        elif key in switch_keys:
            config.use_selected_model[switch_keys[key]] = value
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
    owned = {}
    for name in names:
        owned[name] = config.assignments.get(name, "")
        owned[name + ".mode"] = config.modes.get(name, "")
        owned[name + ".use_selected_model"] = config.use_selected_model.get(name, "")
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
        mode_key = name + ".mode"
        if mode_key not in emitted and owned[mode_key] != "":
            to_append.append(mode_key + "=" + owned[mode_key])
        switch_key = name + ".use_selected_model"
        if switch_key not in emitted and owned[switch_key] != "":
            to_append.append(switch_key + "=" + owned[switch_key])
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


def effective_mode(agent: Agent, config: Config) -> Optional[str]:
    """The valid <agent>.mode setting, else the file's mode (which may be None)."""
    raw = (config.modes.get(agent.name, "") or "").strip()
    if raw in VALID_MODES:
        return raw
    return agent.mode


def uses_selected_model(agent: Agent, config: Config) -> bool:
    """Whether the agent uses the model picked in opencode.

    A valid true/false setting wins; otherwise on for an agent without a
    model line, off for the others. A fixed-model agent never does.
    """
    if agent.model_shape == "fixed":
        return False
    raw = (config.use_selected_model.get(agent.name, "") or "").strip()
    if raw == "true":
        return True
    if raw == "false":
        return False
    return agent.model_shape == "none"


def warn_invalid_settings(
    agents_list: List[Agent], config: Config, err
) -> List[str]:
    """Print one warning per invalid mode or switch setting; return them."""
    warnings = []
    for agent in agents_list:
        raw_mode = (config.modes.get(agent.name, "") or "").strip()
        if raw_mode and raw_mode not in VALID_MODES:
            warnings.append(
                "Warning: {}.mode: '{}' is not a mode (primary, subagent, all); using the mode in agents/{}.md.".format(
                    agent.name, raw_mode, agent.name
                )
            )
        raw_switch = (config.use_selected_model.get(agent.name, "") or "").strip()
        if raw_switch and raw_switch not in ("true", "false"):
            warnings.append(
                "Warning: {}.use_selected_model: '{}' is not true or false; using the default.".format(
                    agent.name, raw_switch
                )
            )
    for warning in warnings:
        print(warning, file=err)
    return warnings


def warn_mode_setting(agent: Agent, mode: str, err) -> List[str]:
    """Print the warning for choosing a primary agent or mind as subagent."""
    warnings = []
    if mode == "primary":
        warnings.append(PRIMARY_WARNING.format(agent.name))
    if agent.name == "mind" and mode == "subagent":
        warnings.append(MIND_SUBAGENT_WARNING)
    for warning in warnings:
        print(warning, file=err)
    return warnings


def warn_switch_setting(agent: Agent, enabled: bool, err) -> List[str]:
    """Print the warning for turning the switch on for a needs-image agent."""
    warnings = []
    if enabled and agent.needs_image:
        warnings.append(
            "Warning: {} needs image input; the model picked in opencode is not checked.".format(
                agent.name
            )
        )
    for warning in warnings:
        print(warning, file=err)
    return warnings


def warn_invalid_assignments(
    agents_list: List[Agent],
    config: Config,
    err,
    catalog: Optional[Catalog] = None,
    from_cache: bool = False,
) -> List[str]:
    """Print one warning per assignment that does not hold up; return them.

    Syntax is checked always. A catalog in hand also checks the model and
    variant; `from_cache` names the cache in the message when that is the source.
    An assignment not in use (switch on, or a fixed-model agent) is not checked.
    """
    warnings = []
    where = "the cached catalog" if from_cache else "the catalog"
    for agent in agents_list:
        if agent.model_shape == "fixed":
            continue
        if uses_selected_model(agent, config):
            continue
        value = config.assignments.get(agent.name, "").strip()
        if not value:
            continue
        parsed = parse_model_spec(value)
        if parsed is None:
            warnings.append(
                "Warning: {}: '{}' is not a valid model assignment.".format(
                    agent.name, value
                )
            )
            continue
        if catalog is None:
            continue
        provider, model_id, variant = parsed
        full = "{}/{}".format(provider, model_id)
        model = find_model(catalog, provider, model_id)
        if model is None:
            warnings.append(
                "Warning: {}: '{}' is not a valid model assignment: model '{}' is not in {}.".format(
                    agent.name, value, full, where
                )
            )
        elif variant and variant not in model.variants:
            warnings.append(
                "Warning: {}: '{}' is not a valid model assignment: model '{}' has no variant '{}' in {}.".format(
                    agent.name, value, full, variant, where
                )
            )
    for warning in warnings:
        print(warning, file=err)
    return warnings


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
    mode = effective_mode(agent, config) or "-"
    if agent.model_shape == "fixed":
        model_part, variant = split_model_spec(agent.model_value or "")
        if not model_part:
            model = "(no model)"
            effort = "-"
        else:
            model = model_part
            effort = variant or "default"
    elif uses_selected_model(agent, config):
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
    return agent.name, state, mode, model, effort


def render_agent_rows(agents: List[Agent], config: Config) -> List[str]:
    rows = [format_agent_row(agent, config) for agent in agents]
    name_width = max([len(row[0]) for row in rows] + [4])
    mode_width = max([len(row[2]) for row in rows] + [4])
    lines = []
    for agent, (name, state, mode, model, effort) in zip(agents, rows):
        line = "{}  {}  {}  {}  effort: {}".format(
            name.ljust(name_width),
            state.ljust(3),
            mode.ljust(mode_width),
            model,
            effort,
        )
        if agent.needs_image and not uses_selected_model(agent, config):
            line += "  needs image"
        lines.append(line)
    return lines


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


def _split_ending(line: str):
    raw = line.rstrip("\r\n")
    return raw, line[len(raw):]


def render_agent_text(
    text: str,
    model_spec: Optional[str] = None,
    mode: Optional[str] = None,
    model_action: Optional[str] = None,
) -> str:
    """Render the frontmatter for deploy; everything after it is untouched.

    `mode` sets an existing top-level mode line or inserts one directly after
    the opening fence. `model_action` is `set` (replace the top-level model
    line with model_spec, or insert one after the opening fence and any inserted
    mode line), `remove` (drop the model line), or `keep` (leave it exactly as
    written). It defaults to `set` when model_spec is given, else `keep`.
    Substitution of `{{MODEL}}` and dropping `# needs:` happen only when the
    model line is written.
    """
    if model_action is None:
        model_action = "set" if model_spec is not None else "keep"
    if model_action == "set" and model_spec is None:
        model_action = "keep"
    lines = text.splitlines(keepends=True)
    close = _frontmatter_close(lines)
    if close is None:
        return text

    frontmatter = lines[1:close]
    newline = _default_newline(lines[: close + 1])
    out = []
    model_found = False
    mode_found = False
    for line in frontmatter:
        raw, ending = _split_ending(line)
        if TOP_MODEL_RE.match(raw):
            model_found = True
            if model_action == "remove":
                continue
            if model_action == "set":
                raw = "model: " + model_spec
            out.append(raw + ending)
            continue
        if TOP_MODE_RE.match(raw):
            mode_found = True
            if mode is not None and raw != "mode: " + mode:
                raw = "mode: " + mode
            out.append(raw + ending)
            continue
        if model_action == "set":
            raw = raw.replace("{{MODEL}}", model_spec)
        out.append(raw + ending)

    if mode is not None and not mode_found:
        out.insert(0, "mode: " + mode + newline)
    if model_action == "set" and not model_found:
        insert_at = 1 if (mode is not None and not mode_found) else 0
        out.insert(insert_at, "model: " + model_spec + newline)
    return "".join(lines[:1] + out + lines[close:])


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


def _plan_deploy(
    settings: Settings, agents_list: List[Agent], config: Config, err=None
):
    """Return (writes, rows): files to write and the summary lines.

    Warns on err (stderr by default) when a deployed agent file has no readable
    frontmatter and its rendered text still holds {{MODEL}}.
    """
    if err is None:
        err = sys.stderr
    writes = []
    rows = []
    deployed_agents = {}
    for agent in agents_list:
        disabled = agent.name in config.disabled
        assignment = config.assignments.get(agent.name, "").strip()
        switch_on = uses_selected_model(agent, config)
        if agent.model_shape == "fixed":
            written_if_enabled = True
        else:
            written_if_enabled = switch_on or assignment != ""
        deployed = not disabled and written_if_enabled
        deployed_agents[agent.name] = deployed
        if deployed:
            mode = effective_mode(agent, config)
            source = os.path.join(settings.root, "agents", agent.name + ".md")
            with open(source, "r", encoding="utf-8-sig", newline="") as handle:
                text = handle.read()
            if agent.model_shape == "fixed":
                rendered = render_agent_text(
                    text, mode=mode, model_action="keep"
                )
                right = agent.model_value or "(no model)"
            elif switch_on:
                rendered = render_agent_text(
                    text, mode=mode, model_action="remove"
                )
                right = "default"
            else:
                rendered = render_agent_text(
                    text, assignment, mode=mode, model_action="set"
                )
                right = assignment
            if (
                _frontmatter_close(text.splitlines()) is None
                and "{{MODEL}}" in rendered
            ):
                print(
                    "Warning: {}: agents/{}.md has no frontmatter the tool can "
                    "read; deployed as written, ".format(agent.name, agent.name)
                    + "{{MODEL}} not replaced.",
                    file=err,
                )
            writes.append(("agents/" + agent.name + ".md", rendered))
        elif disabled:
            right = "off"
        else:
            right = "(no model)"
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
    warn_invalid_settings(agents_list, config, err)
    warn_invalid_assignments(
        agents_list, config, err, load_cache(settings.root), from_cache=True
    )
    config_dir = os.path.expanduser(settings.config_dir)

    try:
        old_manifest = load_manifest(config_dir)
    except ToolError as exc:
        print("Error: {}".format(exc), file=err)
        return 1

    writes, rows = _plan_deploy(settings, agents_list, config, err)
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
    warn_invalid_settings(agents_list, config, err)
    warn_invalid_assignments(
        agents_list, config, err, load_cache(settings.root), from_cache=True
    )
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
    if agent.model_shape == "fixed":
        print(
            "Error: agent '{}' has a fixed model; it is not assignable.".format(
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
    if uses_selected_model(agent, config):
        config.use_selected_model[agent.name] = "false"
    save_config(conf_path, config, names)
    warn_invalid_settings(agents_list, config, err)
    warn_invalid_assignments(
        agents_list, config, err, catalog, from_cache=catalog.stale
    )
    index = next(i for i, a in enumerate(agents_list) if a.name == agent_name)
    print(render_agent_rows(agents_list, config)[index], file=out)
    return 0


def cmd_mode(
    settings: Settings,
    agent_name: str,
    mode_value: str,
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
    if mode_value not in VALID_MODES:
        print(
            "Error: '{}' is not a mode; use primary, subagent or all.".format(
                mode_value
            ),
            file=err,
        )
        return 1

    config.modes[agent.name] = mode_value
    save_config(conf_path, config, names)
    warn_invalid_settings(agents_list, config, err)
    warn_invalid_assignments(
        agents_list, config, err, load_cache(settings.root), from_cache=True
    )
    warn_mode_setting(agent, mode_value, err)
    index = next(i for i, a in enumerate(agents_list) if a.name == agent_name)
    print(render_agent_rows(agents_list, config)[index], file=out)
    return 0


def cmd_use_selected(
    settings: Settings,
    agent_name: str,
    value: str,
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
    if agent.model_shape == "fixed":
        print(
            "Error: agent '{}' has a fixed model; the switch does not apply.".format(
                agent_name
            ),
            file=err,
        )
        return 1
    normalized = (value or "").strip().lower()
    if normalized in ("on", "true"):
        new_value = "true"
    elif normalized in ("off", "false"):
        new_value = "false"
    else:
        print(
            "Error: '{}' is not on, off, true or false.".format(value),
            file=err,
        )
        return 1

    config.use_selected_model[agent.name] = new_value
    save_config(conf_path, config, names)
    warn_invalid_settings(agents_list, config, err)
    warn_invalid_assignments(
        agents_list, config, err, load_cache(settings.root), from_cache=True
    )
    warn_switch_setting(agent, new_value == "true", err)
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
    warn_invalid_settings(agents_list, config, err)
    warn_invalid_assignments(
        agents_list, config, err, load_cache(settings.root), from_cache=True
    )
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


# --- Interactive UI --------------------------------------------------------

MAX_MODEL_CHOICES = 30
SUBAGENTS_HEADING_RE = re.compile(r"^#\s+Subagents\s*$")
DISABLED_LINE_RE = re.compile(r"^([ \t]*Disabled[ \t]*:[ \t]*)(.*)$")


def format_age(fetched_at: Optional[float], now: Optional[float] = None) -> str:
    if not fetched_at:
        return "never"
    current = time.time() if now is None else now
    seconds = max(0, int(current - fetched_at))
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return "{} min ago".format(minutes)
    hours = minutes // 60
    if hours < 24:
        return "{} h ago".format(hours)
    return "{} d ago".format(hours // 24)


def format_catalog_summary(
    catalog: Optional[Catalog], now: Optional[float] = None
) -> str:
    if catalog is None:
        return "models unavailable"
    model_count = sum(len(models) for models in catalog.providers.values())
    provider_count = sum(1 for models in catalog.providers.values() if models)
    summary = "{} models · {} providers · fetched {}".format(
        model_count, provider_count, format_age(catalog.fetched_at, now)
    )
    if catalog.stale:
        summary += " (stale)"
    return summary


def render_main_screen(
    agents_list: List[Agent],
    config: Config,
    catalog: Optional[Catalog],
    now: Optional[float] = None,
) -> List[str]:
    rows = render_agent_rows(agents_list, config)
    lines = ["OpenCode agents — agent settings", ""]
    for index, row in enumerate(rows, 1):
        lines.append("  {}) {}".format(index, row))
    lines.append("")
    lines.append(
        "  r) refresh models   {}".format(format_catalog_summary(catalog, now))
    )
    lines.append("  q) quit")
    return lines


def render_agent_screen(agent: Agent, config: Config) -> List[str]:
    name, state, mode, model, effort = format_agent_row(agent, config)
    lines = [
        "{} — {}".format(name, state),
        "  mode     {}".format(mode),
        "  model    {}".format(model),
        "  effort   {}".format(effort),
        "",
        "  1) change mode",
    ]
    if agent.model_shape != "fixed":
        lines.append("  2) change model")
        lines.append("  3) change effort")
        lines.append(
            "  4) use the model picked in opencode: {}".format(
                "on" if uses_selected_model(agent, config) else "off"
            )
        )
    lines.append(
        "  5) {}".format(
            "turn on everywhere" if state == "off" else "turn off everywhere"
        )
    )
    lines.append("  6) disable in one repo")
    lines.append("  0) back")
    return lines


MODE_LABELS = (
    ("primary", "main agent only"),
    ("subagent", "subagent only"),
    ("all", "both"),
)


def render_mode_picker(agent: Agent, config: Config) -> List[str]:
    current = effective_mode(agent, config)
    lines = []
    for index, (value, label) in enumerate(MODE_LABELS, 1):
        line = "  {}) {}  {}".format(index, label.ljust(17), value)
        if value == current:
            line += "   [current]"
        lines.append(line)
    lines.append("  0) back")
    return lines


def filter_models(catalog: Catalog, query: Optional[str]) -> List[Model]:
    filtered = filter_catalog(catalog, query)
    return [
        model
        for provider in sorted(filtered.providers)
        for model in filtered.providers[provider]
    ]


def too_many_models(models: List[Model]) -> bool:
    return len(models) > MAX_MODEL_CHOICES


def order_model_choices(models: List[Model], needs_image: bool) -> List[Model]:
    """For a needs-image agent: image-capable, then unknown, then the rest."""
    if not needs_image:
        return list(models)
    rank = {True: 0, None: 1, False: 2}
    return sorted(models, key=lambda model: rank[model.image])


def build_model_choices(models: List[Model], current_spec: str = "") -> List[str]:
    """Render already-ordered models, grouped by provider, numbered from 1."""
    parsed = parse_model_spec(current_spec)
    current = "{}/{}".format(parsed[0], parsed[1]) if parsed else ""
    lines = []
    last_provider = None
    for index, model in enumerate(models, 1):
        if model.provider != last_provider:
            lines.append(model.provider)
            last_provider = model.provider
        tags = []
        if model.image is True:
            tags.append("[image]")
        elif model.image is None:
            tags.append("[image?]")
        if current and current == "{}/{}".format(model.provider, model.id):
            tags.append("[current]")
        suffix = "  " + "  ".join(tags) if tags else ""
        lines.append("  {}) {}{}".format(index, model.id, suffix))
    return lines


def effort_options(model: Optional[Model]) -> List[str]:
    """Provider default ("") first, then the model's variants in catalog order."""
    options = [""]
    if model is not None:
        options.extend(model.variants)
    return options


def effort_option_lines(options: List[str], current: str = "") -> List[str]:
    lines = []
    for index, value in enumerate(options, 1):
        label = "provider default" if value == "" else value
        if value == current:
            label += "  [current]"
        lines.append("  {}) {}".format(index, label))
    return lines


def soft_snippet(name: str) -> str:
    return "# Subagents\n\nDisabled: {}".format(name)


def hard_snippet(name: str) -> str:
    return '{ "agents": { ' + json.dumps(name) + ': { "disabled": true } } }'


def add_disabled_to_agents_md(text: Optional[str], name: str) -> str:
    """Add name to the Disabled: line of the # Subagents section of AGENTS.md."""
    text = text or ""
    if not text.strip():
        return "# Subagents\n\nDisabled: {}\n".format(name)

    lines = text.splitlines(keepends=True)
    newline = _default_newline(lines)

    heading = None
    for index, line in enumerate(lines):
        if SUBAGENTS_HEADING_RE.match(line.rstrip("\r\n")):
            heading = index
            break

    if heading is None:
        out = list(lines)
        if out and not out[-1].endswith(("\n", "\r")):
            out[-1] += newline
        if out and out[-1].strip() != "":
            out.append(newline)
        out.append("# Subagents" + newline)
        out.append(newline)
        out.append("Disabled: " + name + newline)
        return "".join(out)

    end = len(lines)
    for index in range(heading + 1, len(lines)):
        if re.match(r"^#\s", lines[index]):
            end = index
            break

    for index in range(heading + 1, end):
        raw = lines[index].rstrip("\r\n")
        match = DISABLED_LINE_RE.match(raw)
        if not match:
            continue
        existing = [part.strip() for part in match.group(2).split(",") if part.strip()]
        if name in existing:
            return text
        ending = lines[index][len(raw):]
        lines[index] = match.group(1) + ", ".join(existing + [name]) + ending
        return "".join(lines)

    insert_at = heading + 1
    prefix = lines[:insert_at]
    rest = lines[insert_at:]
    if rest and rest[0].strip() == "":
        prefix.append(rest.pop(0))
    else:
        if not lines[insert_at - 1].endswith(("\n", "\r")):
            prefix.append(newline)
        prefix.append(newline)
    entry = ["Disabled: " + name + newline]
    if rest and rest[0].strip() != "":
        entry.append(newline)
    return "".join(prefix + entry + rest)


def _load_catalog(fetcher, root: str, err):
    try:
        catalog = fetcher(root=root)
    except ToolError as exc:
        print("Error: {}".format(exc), file=err)
        return None
    if catalog.stale:
        print(stale_notice(catalog), file=err)
    return catalog


def _apply_deploy(settings, out, err):
    summary = io.StringIO()
    rc = cmd_deploy(settings, out=summary, err=err)
    if rc != 0:
        print("Saved, but not deployed.", file=out)
        return
    print("Applied.", file=out)
    text = summary.getvalue()
    if text:
        print(text, end="", file=out)


def _apply_set(settings, agent_name, spec, catalog, out, err):
    # The picker already reported a stale catalog; avoid a second notice.
    current = Catalog(
        providers=catalog.providers,
        fetched_at=catalog.fetched_at,
        stale=False,
        error=None,
    )
    rc = cmd_set(
        settings,
        agent_name,
        spec,
        fetch=lambda root: current,
        out=io.StringIO(),
        err=err,
    )
    if rc != 0:
        return catalog
    _apply_deploy(settings, out, err)
    return catalog


def _ui_change_model(settings, agent, config, catalog, fetcher, read, out, err):
    fresh = _load_catalog(fetcher, settings.root, err)
    if fresh is None:
        return catalog
    catalog = fresh
    current = config.assignments.get(agent.name, "")
    warn_invalid_settings([agent], config, err)
    warn_invalid_assignments(
        [agent], config, err, catalog, from_cache=bool(catalog and catalog.stale)
    )
    while True:
        query = read("Filter (Enter lists all): ").strip()
        matches = filter_models(catalog, query)
        if not matches:
            print("No models match.", file=out)
            return catalog
        if too_many_models(matches):
            print(
                "{} models match; enter a narrower filter.".format(len(matches)),
                file=out,
            )
            continue
        ordered = order_model_choices(matches, agent.needs_image)
        print("", file=out)
        for line in build_model_choices(ordered, current):
            print(line, file=out)
        print("  0) back", file=out)
        print("", file=out)
        selection = read("Model number (Enter cancels): ").strip()
        if selection in ("", "0"):
            return catalog
        if not selection.isdigit() or not (1 <= int(selection) <= len(ordered)):
            print("Unknown choice.", file=out)
            continue
        chosen = ordered[int(selection) - 1]
        _, current_variant = split_model_spec(current)
        variant = current_variant if current_variant in chosen.variants else ""
        spec = "{}/{}".format(chosen.provider, chosen.id)
        if variant:
            spec += "#" + variant
        return _apply_set(settings, agent.name, spec, catalog, out, err)


def _ui_change_effort(settings, agent, config, catalog, fetcher, read, out, err):
    assignment = config.assignments.get(agent.name, "").strip()
    parsed = parse_model_spec(assignment)
    if uses_selected_model(agent, config):
        print(
            'Turn off "use the model picked in opencode" and assign a model first.',
            file=out,
        )
        return catalog
    if parsed is None:
        print(
            "Assign a model first.",
            file=out,
        )
        return catalog
    fresh = _load_catalog(fetcher, settings.root, err)
    if fresh is not None:
        catalog = fresh
    if catalog is None:
        return catalog
    warn_invalid_settings([agent], config, err)
    warn_invalid_assignments(
        [agent], config, err, catalog, from_cache=bool(catalog and catalog.stale)
    )
    provider, model_id, current_variant = parsed
    model_part = "{}/{}".format(provider, model_id)
    model = find_model(catalog, provider, model_id)
    if model is None:
        print(
            "Error: model '{}' is not in the catalog.".format(model_part),
            file=err,
        )
        return catalog
    options = effort_options(model)
    print("", file=out)
    for line in effort_option_lines(options, current_variant):
        print(line, file=out)
    print("  0) back", file=out)
    print("", file=out)
    selection = read("Effort number (Enter cancels): ").strip()
    if selection in ("", "0"):
        return catalog
    if not selection.isdigit() or not (1 <= int(selection) <= len(options)):
        print("Unknown choice.", file=out)
        return catalog
    value = options[int(selection) - 1]
    spec = model_part + ("#" + value if value else "")
    return _apply_set(settings, agent.name, spec, catalog, out, err)


def _ui_toggle_everywhere(settings, agent, config, out, err):
    command = cmd_enable if agent.name in config.disabled else cmd_disable
    rc = command(settings, agent.name, out=io.StringIO(), err=err)
    if rc != 0:
        return
    _apply_deploy(settings, out, err)


def _confirm(read, prompt: str) -> bool:
    return read(prompt).strip().lower() in ("y", "yes")


def _ui_disable_in_repo(agent, read, out, err):
    path = read("Repository path: ").strip()
    if not path:
        return
    repo = os.path.abspath(os.path.expanduser(path))
    if not os.path.isdir(repo):
        print("Error: '{}' is not a directory.".format(repo), file=err)
        return
    agents_md = os.path.join(repo, "AGENTS.md")
    print("", file=out)
    print(soft_snippet(agent.name), file=out)
    print("", file=out)
    if not _confirm(read, "Add '{}' to {}? [y/N] ".format(agent.name, agents_md)):
        return
    if not os.path.isfile(agents_md):
        if not _confirm(read, "{} does not exist. Create it? [y/N] ".format(agents_md)):
            return
        text = ""
    else:
        try:
            with open(agents_md, "r", encoding="utf-8", newline="") as handle:
                text = handle.read()
        except OSError as exc:
            print("Error: {}".format(exc), file=err)
            return
    updated = add_disabled_to_agents_md(text, agent.name)
    if os.path.isfile(agents_md) and updated == text:
        print("'{}' is already disabled in {}.".format(agent.name, agents_md), file=out)
    else:
        try:
            with open(agents_md, "w", encoding="utf-8", newline="") as handle:
                handle.write(updated)
        except OSError as exc:
            print("Error: {}".format(exc), file=err)
            return
        print("Updated {}.".format(agents_md), file=out)
    print("", file=out)
    print(
        "Hard switch for this repo, merge into {}/.opencode/opencode.jsonc:".format(
            repo
        ),
        file=out,
    )
    print(hard_snippet(agent.name), file=out)


def _ui_change_mode(settings, agent, config, read, out, err):
    while True:
        print("", file=out)
        for line in render_mode_picker(agent, config):
            print(line, file=out)
        print("", file=out)
        choice = read("Mode number (Enter cancels): ").strip()
        if choice in ("", "0"):
            return
        if choice not in ("1", "2", "3"):
            print("Unknown choice.", file=out)
            continue
        value = MODE_LABELS[int(choice) - 1][0]
        rc = cmd_mode(settings, agent.name, value, out=io.StringIO(), err=err)
        if rc != 0:
            return
        _apply_deploy(settings, out, err)
        return


def _ui_toggle_switch(settings, agent, config, out, err):
    value = "false" if uses_selected_model(agent, config) else "true"
    rc = cmd_use_selected(
        settings, agent.name, value, out=io.StringIO(), err=err
    )
    if rc != 0:
        return
    _apply_deploy(settings, out, err)


def _agent_menu(settings, agent_name, catalog, fetcher, read, out, err):
    while True:
        agents_list, _, config, _ = _load_state(settings)
        agent = next((a for a in agents_list if a.name == agent_name), None)
        if agent is None:
            return catalog
        warn_invalid_settings([agent], config, err)
        warn_invalid_assignments(
            [agent],
            config,
            err,
            catalog,
            from_cache=bool(catalog and catalog.stale),
        )
        print("", file=out)
        for line in render_agent_screen(agent, config):
            print(line, file=out)
        print("", file=out)
        choice = read("> ").strip()
        if choice in ("", "0"):
            return catalog
        if choice == "1":
            _ui_change_mode(settings, agent, config, read, out, err)
        elif choice == "2" and agent.model_shape != "fixed":
            catalog = _ui_change_model(
                settings, agent, config, catalog, fetcher, read, out, err
            )
        elif choice == "3" and agent.model_shape != "fixed":
            catalog = _ui_change_effort(
                settings, agent, config, catalog, fetcher, read, out, err
            )
        elif choice == "4" and agent.model_shape != "fixed":
            _ui_toggle_switch(settings, agent, config, out, err)
        elif choice == "5":
            _ui_toggle_everywhere(settings, agent, config, out, err)
        elif choice == "6":
            _ui_disable_in_repo(agent, read, out, err)
        else:
            print("Unknown choice.", file=out)


def cmd_ui(settings: Settings, fetch=None, out=None, err=None, input_fn=None) -> int:
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    read = input if input_fn is None else input_fn
    fetcher = fetch_catalog if fetch is None else fetch

    try:
        _, _, config, _ = _load_state(settings)
        _notify_unknown_keys(config, err)
        catalog = _load_catalog(fetcher, settings.root, err)
        while True:
            agents_list, _, config, _ = _load_state(settings)
            warn_invalid_settings(agents_list, config, err)
            warn_invalid_assignments(
                agents_list,
                config,
                err,
                catalog,
                from_cache=bool(catalog and catalog.stale),
            )
            for line in render_main_screen(agents_list, config, catalog):
                print(line, file=out)
            print("", file=out)
            choice = read("> ").strip().lower()
            if choice == "q":
                return 0
            if choice == "r":
                fresh = _load_catalog(fetcher, settings.root, err)
                if fresh is not None:
                    catalog = fresh
                continue
            if choice.isdigit():
                index = int(choice)
                if 1 <= index <= len(agents_list):
                    catalog = _agent_menu(
                        settings,
                        agents_list[index - 1].name,
                        catalog,
                        fetcher,
                        read,
                        out,
                        err,
                    )
                    continue
            print("Unknown choice.", file=out)
    except (KeyboardInterrupt, EOFError):
        print("", file=out)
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
        description="Configure mode, model and effort for this repo's OpenCode agents.",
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
    sub.add_parser(
        "list",
        parents=[common],
        help="show agents with state, mode, model and effort",
    )

    p_set = sub.add_parser(
        "set", parents=[common], help="assign a model and effort to an agent"
    )
    p_set.add_argument("agent", help="agent name")
    p_set.add_argument("model", help="provider/model[#variant]")
    p_mode = sub.add_parser(
        "mode", parents=[common], help="set an agent's mode"
    )
    p_mode.add_argument("agent", help="agent name")
    p_mode.add_argument("mode", help="primary, subagent or all")
    p_use = sub.add_parser(
        "use-selected",
        parents=[common],
        help="use the model picked in opencode (on|off|true|false)",
    )
    p_use.add_argument("agent", help="agent name")
    p_use.add_argument("value", help="on, off, true or false")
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
    if args.command == "mode":
        return cmd_mode(settings, args.agent, args.mode)
    if args.command == "use-selected":
        return cmd_use_selected(settings, args.agent, args.value)
    if args.command == "enable":
        return cmd_enable(settings, args.agent)
    if args.command == "disable":
        return cmd_disable(settings, args.agent)
    if args.command == "deploy":
        return cmd_deploy(settings)
    return cmd_ui(settings)


if __name__ == "__main__":
    sys.exit(main())
