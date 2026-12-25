#!/usr/bin/env python3
"""Generate and verify package launchers and pins from a plain text package file.

    python3 -B launch_kit.py <package.txt>
    python3 -B launch_kit.py --check <package.txt>
    python3 -B launch_kit.py --compare <old commit>:<package.txt> <new commit>:<package.txt>

--compare writes the list for a rerun on the short path. It reads every file of both jobs from git, at the full commit
given for each, never from the working folder: an edit made since the old job always shows. Exit 0 if the short path is
allowed, 1 if it is not, 2 if the list could not be made.
"""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
TEMPLATE_PATH = KIT_DIR / "launcher.template"
BEGIN_SUMS = 'cat > "$T/bound.sha256" <<\'SUMS\'\n'
END_SUMS = "SUMS\n"

BOUND_KINDS = ("computes", "deletes", "closed-data", "settings", "other")
SCALAR_KEYS = (
    "title",
    "launcher",
    "login",
    "fetch",
    "host",
    "remote_user",
    "output_folder",
    "snap_folder",
    "remote_base",
    "deploy_folder",
    "stage_folder",
    "work_folder",
    "queue",
    "nodes",
    "rows_per_node",
    "memory",
    "slurm_time_limit",
)
LIST_KEYS = ("bound", "fetch_allow", "row", "mode")
FOLDER_KEYS = ("output_folder", "snap_folder", "remote_base", "deploy_folder", "stage_folder", "work_folder")
#: what may differ on the short path, besides job names, a mode's time limits and a row's measured memory and time
#: (remote_base is a folder too, but a new one can mean another file system with other rules: never on the short path)
PERMITTED = ("rows_per_node", "memory", "slurm_time_limit", "queue") + tuple(k for k in FOLDER_KEYS if k != "remote_base")
#: settings of the job itself: if one changes, a script or settings file must set it by its name, or the job wouldn't notice
JOB_SETTINGS = ("rows_per_node", "memory", "slurm_time_limit", "queue", "deploy_folder", "stage_folder", "work_folder")
#: a whole line that only sets NAME to a plain value: NAME=value or NAME: value
SETTING_LINE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(=|:[ ]+)([A-Za-z0-9_./:-]+)")

RE_TITLE = re.compile(r"^[A-Za-z0-9 _.,:/+-]{1,120}$")
RE_REL_FILE = re.compile(r"^[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*$")
RE_ABS_PATH = re.compile(r"^/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*$")
RE_FOLDER_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
RE_HOST = re.compile(r"^[A-Za-z0-9.-]+$")
RE_IDENT = re.compile(r"^[A-Za-z0-9_-]+$")
RE_MODE_NAME = re.compile(r"^[a-z][a-z0-9_-]*$")
RE_FAMILY = re.compile(r"^ACK-COV2D-[A-Z0-9]+-$")
RE_JOB = re.compile(r"^(?:-|[a-z0-9_]+)$")
RE_MEM = re.compile(r"^[1-9][0-9]*[KMGT]B?$")
RE_ROW_TIME = re.compile(r"^(?:[1-9][0-9]*s|[0-9]{2}:[0-9]{2}:[0-9]{2})$")
RE_SLURM_TIME = re.compile(r"^[0-9]{2}:[0-9]{2}:[0-9]{2}$")
RE_WHERE = re.compile(r"^[A-Za-z0-9_.:/-]+$")
RE_FETCH_ALLOW = re.compile(r"^[A-Za-z0-9_.*{}/-]+$")
RE_SHA_HEX = re.compile(r"\b[0-9a-fA-F]{64}\b")


@dataclasses.dataclass(frozen=True)
class BoundFile:
    path: str
    kind: str


@dataclasses.dataclass(frozen=True)
class RowSpec:
    kind: str
    measured: bool
    mem: str = ""
    time: str = ""
    where: str = ""

    def summary(self) -> str:
        if not self.measured:
            return "measure=this-job"
        return f"mem={self.mem} time={self.time} where={self.where}"


@dataclasses.dataclass(frozen=True)
class ModeSpec:
    name: str
    family: str
    arg: str
    script: str
    job: str
    remote: int
    local: int


@dataclasses.dataclass(frozen=True)
class PackageSpec:
    path: Path
    repo_root: Path
    scalars: dict[str, str]
    bound: tuple[BoundFile, ...]
    fetch_allow: tuple[str, ...]
    rows: tuple[RowSpec, ...]
    modes: tuple[ModeSpec, ...]


class PackageError(ValueError):
    """Raised when a package text file fails validation."""


def _load_render_power():
    rp_path = Path(__file__).resolve().parents[1] / "fleet-power/render_power.py"
    spec = importlib.util.spec_from_file_location("render_power", rp_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    if cur.is_file():
        cur = cur.parent
    for parent in (cur, *cur.parents):
        if (parent / ".git").exists():
            return parent
    raise PackageError(f"cannot find git repository root above {start}")


def _check_safe_rel(val: str, label: str) -> None:
    if not RE_REL_FILE.fullmatch(val) or ".." in val.split("/") or "." in val.split("/"):
        raise PackageError(f"invalid {label}: {val!r}")


def _check_safe_abs(val: str, label: str) -> None:
    if not RE_ABS_PATH.fullmatch(val) or ".." in val.split("/") or "." in val.split("/"):
        raise PackageError(f"invalid {label}: {val!r}")


def _parse_int(val: str, label: str, lo: int = 1, hi: int = 86400) -> int:
    if not re.fullmatch(r"[0-9]+", val):
        raise PackageError(f"invalid {label}: {val!r}")
    n = int(val)
    if n < lo or n > hi:
        raise PackageError(f"{label} out of range [{lo}, {hi}]: {n}")
    return n


def _parse_kv_tokens(tokens: list[str], label: str) -> dict[str, str]:
    kv: dict[str, str] = {}
    for tok in tokens:
        if "=" not in tok:
            raise PackageError(f"{label}: expected key=value, got {tok!r}")
        k, v = tok.split("=", 1)
        if not k or not v:
            raise PackageError(f"{label}: empty key or value in {tok!r}")
        if k in kv:
            raise PackageError(f"{label}: repeated field {k!r}")
        kv[k] = v
    return kv


def _parse_bound(val: str, seen: set[str]) -> BoundFile:
    parts = val.split()
    if len(parts) == 1:
        kind, rel = "closed-data", parts[0]
    elif len(parts) == 2:
        kind, rel = parts
        if kind not in BOUND_KINDS:
            raise PackageError(f"unknown bound kind {kind!r}")
    else:
        raise PackageError(f"invalid bound line: {val!r}")
    _check_safe_rel(rel, "bound path")
    if rel in seen:
        raise PackageError(f"repeated bound file {rel!r}")
    seen.add(rel)
    return BoundFile(path=rel, kind=kind)


def _parse_fetch_allow(val: str, seen: set[str]) -> str:
    if not RE_FETCH_ALLOW.fullmatch(val) or ".." in val.split("/") or val.startswith("/"):
        raise PackageError(f"invalid fetch_allow pattern: {val!r}")
    cleaned = val.replace("{work}", "w").replace("{stage}", "s").replace("{job}", "1")
    if "{" in cleaned or "}" in cleaned:
        raise PackageError(f"unknown placeholder in fetch_allow: {val!r}")
    if val in seen:
        raise PackageError(f"repeated fetch_allow pattern: {val!r}")
    seen.add(val)
    return val


def _parse_row(val: str, seen: set[str]) -> RowSpec:
    parts = val.split()
    if len(parts) < 2:
        raise PackageError(f"invalid row line: {val!r}")
    kind = parts[0]
    if not RE_IDENT.fullmatch(kind):
        raise PackageError(f"invalid row kind: {kind!r}")
    if kind in seen:
        raise PackageError(f"repeated row kind: {kind!r}")
    seen.add(kind)
    kv = _parse_kv_tokens(parts[1:], f"row {kind}")
    if "measure" in kv:
        if set(kv) != {"measure"} or kv["measure"] != "this-job":
            raise PackageError(f"row {kind}: measure=this-job cannot be combined with other fields")
        return RowSpec(kind=kind, measured=False)
    required = {"mem", "time", "where"}
    if set(kv) != required:
        raise PackageError(f"row {kind}: expected fields {sorted(required)}, got {sorted(kv)}")
    if not RE_MEM.fullmatch(kv["mem"]):
        raise PackageError(f"row {kind}: invalid mem {kv['mem']!r}")
    if not RE_ROW_TIME.fullmatch(kv["time"]):
        raise PackageError(f"row {kind}: invalid time {kv['time']!r}")
    if not RE_WHERE.fullmatch(kv["where"]):
        raise PackageError(f"row {kind}: invalid where {kv['where']!r}")
    return RowSpec(kind=kind, measured=True, mem=kv["mem"], time=kv["time"], where=kv["where"])


def _parse_mode(val: str, seen: set[str]) -> ModeSpec:
    parts = val.split()
    if len(parts) != 7:
        raise PackageError(f"invalid mode line: {val!r}")
    name = parts[0]
    if not RE_MODE_NAME.fullmatch(name):
        raise PackageError(f"invalid mode name: {name!r}")
    if name in seen:
        raise PackageError(f"repeated mode name: {name!r}")
    seen.add(name)
    kv = _parse_kv_tokens(parts[1:], f"mode {name}")
    required = {"family", "arg", "script", "job", "remote", "local"}
    if set(kv) != required:
        raise PackageError(f"mode {name}: expected fields {sorted(required)}, got {sorted(kv)}")
    if not RE_FAMILY.fullmatch(kv["family"]):
        raise PackageError(f"mode {name}: invalid token family {kv['family']!r}")
    if kv["arg"] not in ("commit", "job_id"):
        raise PackageError(f"mode {name}: invalid arg {kv['arg']!r}")
    if kv["script"] not in ("login", "fetch"):
        raise PackageError(f"mode {name}: invalid script {kv['script']!r}")
    if not RE_JOB.fullmatch(kv["job"]):
        raise PackageError(f"mode {name}: invalid job {kv['job']!r}")
    if name == "esac":
        raise PackageError("a mode cannot be named esac")
    if kv["job"] != "-" and kv["arg"] != "commit":
        raise PackageError(f"mode {name}: a mode that submits a job takes arg=commit (the bound files are checked at M)")
    if kv["script"] == "fetch" and (kv["arg"] != "job_id" or kv["job"] != "-"):
        raise PackageError(f"mode {name}: fetch script requires arg=job_id and job=-")
    remote = _parse_int(kv["remote"], f"mode {name} remote")
    local = _parse_int(kv["local"], f"mode {name} local")
    if remote >= local:
        raise PackageError(f"mode {name}: remote time limit ({remote}) must be shorter than local ({local})")
    return ModeSpec(
        name=name, family=kv["family"], arg=kv["arg"], script=kv["script"],
        job=kv["job"], remote=remote, local=local,
    )


def _validate_scalars(scalars: dict[str, str]) -> None:
    missing = [k for k in SCALAR_KEYS if k not in scalars]
    if missing:
        raise PackageError(f"missing required fields: {', '.join(missing)}")
    if not RE_TITLE.fullmatch(scalars["title"]):
        raise PackageError(f"invalid title: {scalars['title']!r}")
    names = [scalars[k] for k in ("launcher", "login", "fetch")]
    for k, v in zip(("launcher", "login", "fetch"), names):
        if not RE_FOLDER_NAME.fullmatch(v) or v in (".", ".."):   # check_login_pins.py reads SL=$HERE/<name>, no folder
            raise PackageError(f"{k} must be a plain file name beside the text file: {v!r}")
    if len(set(names)) != 3:
        raise PackageError("launcher, login and fetch must be three different files")
    if not scalars["launcher"].endswith(".sh"):
        raise PackageError(f"launcher must end in .sh: {scalars['launcher']!r}")
    if not RE_HOST.fullmatch(scalars["host"]):
        raise PackageError(f"invalid host: {scalars['host']!r}")
    if not RE_IDENT.fullmatch(scalars["remote_user"]):
        raise PackageError(f"invalid remote_user: {scalars['remote_user']!r}")
    for k in ("output_folder", "snap_folder", "remote_base"):
        _check_safe_abs(scalars[k], k)
    for k in ("deploy_folder", "stage_folder", "work_folder"):
        if not RE_FOLDER_NAME.fullmatch(scalars[k]) or scalars[k] in (".", ".."):
            raise PackageError(f"invalid {k}: {scalars[k]!r}")
    if not RE_IDENT.fullmatch(scalars["queue"]):
        raise PackageError(f"invalid queue: {scalars['queue']!r}")
    _parse_int(scalars["nodes"], "nodes", lo=1, hi=10000)
    _parse_int(scalars["rows_per_node"], "rows_per_node", lo=1, hi=100000)
    if not RE_MEM.fullmatch(scalars["memory"]):
        raise PackageError(f"invalid memory: {scalars['memory']!r}")
    if not RE_SLURM_TIME.fullmatch(scalars["slurm_time_limit"]):
        raise PackageError(f"invalid slurm_time_limit: {scalars['slurm_time_limit']!r}")


def parse_package(pkg_path: Path, repo_root: Path | None = None, raw: bytes | None = None) -> PackageSpec:
    """The text file's content, checked. `raw` is its content at a commit; without it the file itself is read."""
    if raw is None:
        raw = pkg_path.read_bytes()
    if b"\r" in raw:
        raise PackageError(f"carriage return in {pkg_path}")
    text = raw.decode("utf-8")
    scalars: dict[str, str] = {}
    bound: list[BoundFile] = []
    fetch_allow: list[str] = []
    rows: list[RowSpec] = []
    modes: list[ModeSpec] = []
    seen_bound: set[str] = set()
    seen_fetch: set[str] = set()
    seen_rows: set[str] = set()
    seen_modes: set[str] = set()

    for lineno, line in enumerate(text.splitlines(), 1):
        if RE_SHA_HEX.search(line):
            raise PackageError(f"line {lineno}: sha256 hashes must not appear in package.txt")
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            raise PackageError(f"line {lineno}: expected 'key: value'")
        key, val = stripped.split(":", 1)
        key, val = key.strip(), val.strip()
        if not val:
            raise PackageError(f"line {lineno}: empty value for {key!r}")
        if key in SCALAR_KEYS:
            if key in scalars:
                raise PackageError(f"line {lineno}: repeated field {key!r}")
            scalars[key] = val
        elif key == "bound":
            bound.append(_parse_bound(val, seen_bound))
        elif key == "fetch_allow":
            fetch_allow.append(_parse_fetch_allow(val, seen_fetch))
        elif key == "row":
            rows.append(_parse_row(val, seen_rows))
        elif key == "mode":
            modes.append(_parse_mode(val, seen_modes))
        else:
            raise PackageError(f"line {lineno}: unknown field {key!r}")

    _validate_scalars(scalars)
    if not bound:
        raise PackageError("at least one bound file is required")
    if not fetch_allow:
        raise PackageError("at least one fetch_allow entry is required")
    if not rows:
        raise PackageError("at least one row kind is required")
    if not modes:
        raise PackageError("at least one mode is required")
    families = [m.family for m in modes]
    if len(set(families)) != len(families):
        raise PackageError("two modes share a token family")
    if any(not r.measured for r in rows):
        if int(scalars["rows_per_node"]) != 1 or int(scalars["nodes"]) != 1:
            raise PackageError("an unmeasured row kind requires rows_per_node: 1 and nodes: 1 (fills no node)")

    root = (repo_root if repo_root is not None else find_repo_root(pkg_path)).resolve()
    path = pkg_path.resolve()
    if not RE_FOLDER_NAME.fullmatch(path.name):
        raise PackageError(f"invalid text file name: {path.name!r}")
    if not path.is_relative_to(root):
        raise PackageError(f"{path} is not inside {root}")
    here = path.parent.relative_to(root)
    own = {(here / n).as_posix() for n in (path.name, *(scalars[k] for k in ("launcher", "login", "fetch")))}
    clash = own & (seen_bound - {(here / path.name).as_posix()})
    if clash:
        raise PackageError(f"also a launcher, login or fetch script, so it cannot be bound: {', '.join(sorted(clash))}")
    return PackageSpec(
        path=path,
        repo_root=root,
        scalars=scalars,
        bound=tuple(bound),
        fetch_allow=tuple(fetch_allow),
        rows=tuple(rows),
        modes=tuple(modes),
    )


def _bound_bytes(spec: PackageSpec) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for bf in spec.bound:
        p = spec.repo_root / bf.path
        if not p.is_file():
            raise PackageError(f"bound file missing: {bf.path}")
        b = p.read_bytes()
        if b"\r" in b:
            raise PackageError(f"carriage return in bound file {bf.path}")
        out[bf.path] = b
    return out


def _setting_values(spec: PackageSpec) -> dict[str, tuple[str, ...]]:
    """The names a script or settings file may set, each with the values the text file gives it."""
    s = spec.scalars
    out = {k: (s[k],) for k in PERMITTED + ("nodes", "remote_base")}
    for k in ("deploy_folder", "stage_folder", "work_folder"):
        out[k] = (s[k], f"{s['remote_base']}/{s[k]}")
    jobs = tuple(dict.fromkeys(m.job for m in spec.modes if m.job != "-"))
    if jobs:
        out["job_name"] = jobs
    for m in spec.modes:
        if m.job != "-":
            out[m.name.replace("-", "_") + "_job_name"] = (m.job,)
    return out


def _setting_line(line: str) -> tuple[str, str, str, str] | None:
    """(setting, name as written, separator, value) of a line that only sets a name to a plain value, else None"""
    m = SETTING_LINE.fullmatch(line)
    if not m or m[1] not in (m[1].lower(), m[1].upper()):
        return None
    return m[1].lower(), m[1], m[2], m[3]


def _other_assignment(names: str, is_script: bool) -> re.Pattern:
    """An assignment to one of the names in any other form than the plain line: with export, quotes, spaces before it, a
    comment or a second command after it, in mixed case, ${NAME:=x}, ((NAME++)), or by a command such as read. It errs on
    the safe side: `echo "memory=$M"` counts too. In a script `NAME:` is no assignment (${NAME:-x}); in a settings file it is."""
    sign = r"\s*:?(?:[-+*/%&|^]|<<|>>)?=(?!=)" if is_script else r"[\"']?\s*(?::|=)"
    setter = r"(?:read|mapfile|readarray|unset|local|declare|typeset|let|for|select|getopts|printf\s+-v|wait\s+-p)\b"
    before = r"""(?:command|builtin|time|coproc)(?:\s+-p)?|[A-Za-z_]\w*=(?:"[^"]*"|'[^']*'|\\.|[^\s"'\\;|&])*"""
    start = rf"(?:^|[;|&(){{]|\b(?:do|then|else|elif|while|until|if)\b|!)\s*(?:(?:{before})\s+)*\\?"
    count = r"\(\((?:[^)]*[^A-Za-z0-9_$)])?"   # ((NAME++)) and ((--NAME)); outside (( )) a -- belongs to an option
    return re.compile(rf"(?<![A-Za-z0-9_$-])(?:{names})(?:\[[^]]*\])?{sign}"
                      + (rf"|{start}{setter}[^;|&]*?(?<![A-Za-z0-9_${{-])(?:{names})\b"
                         rf"|{count}(?:{names})(?:\[[^]]*\])?\s*(?:\+\+|--)|{count}(?:\+\+|--)\s*(?:{names})\b" if is_script else ""), re.I)


def check_settings_agree(spec: PackageSpec, files: dict[str, str]) -> None:
    """A line that sets one of the text file's settings by its name must be the plain line, with the text file's value.
    What this can't see: a value set under another name, through eval, or by another program. Nor is the list of forms
    complete: bash has rarer ones, such as `exec {NODES}>f`, `$[NODES++]` or `(( (1) + NODES++ ))`."""
    known = _setting_values(spec)
    names = "|".join(sorted(known, key=len, reverse=True))
    scripts = (spec.scalars["login"], spec.scalars["fetch"])
    for name, text in files.items():
        other = _other_assignment(names, name in scripts)
        for n, line in enumerate(text.splitlines(), 1):
            got = _setting_line(line)
            if got and got[0] in known:
                if got[3] not in known[got[0]]:
                    raise PackageError(f"{name} line {n}: {line!r}, but the text file gives {known[got[0]][-1]!r}")
            elif not line.lstrip().startswith("#") and other.search(line):
                raise PackageError(f"{name} line {n}: {line.strip()[:120]!r} may set a setting of the text file; write it "
                                   "as a line of its own, NAME=value, or use another name")


def _names_set(files: dict[str, str]) -> set[str]:
    return {got[0] for text in files.values() for got in map(_setting_line, text.splitlines()) if got}


def _files_with_settings(spec: PackageSpec, login: str, fetch: str, bound: dict[str, bytes]) -> dict[str, str]:
    out = {spec.scalars["login"]: login, spec.scalars["fetch"]: fetch}
    out.update({b.path: bound[b.path].decode("utf-8", "replace") for b in spec.bound if b.kind == "settings"})
    return out


def filled_login(text: str, bound: dict[str, bytes]) -> str:
    if text.count(BEGIN_SUMS) != 1 or text.count(END_SUMS) != 1 or text.index(BEGIN_SUMS) > text.index(END_SUMS):
        raise PackageError("login script must contain exactly one SUMS heredoc")
    i = text.index(BEGIN_SUMS) + len(BEGIN_SUMS)
    j = text.index(END_SUMS)
    rows = "".join(f"{hashlib.sha256(b).hexdigest()}  {rel}\n" for rel, b in bound.items())
    return text[:i] + rows + text[j:]


def _compile_mre(spec: PackageSpec) -> str:
    alts: list[str] = []
    for pat in spec.fetch_allow:
        expanded = pat.replace("{work}", spec.scalars["work_folder"]).replace("{stage}", spec.scalars["stage_folder"])
        parts = expanded.split("{job}")
        compiled_parts = []
        for part in parts:
            star_parts = part.split("*")
            escaped = "[A-Za-z0-9_.-]+".join(sp.replace(".", "[.]") for sp in star_parts)
            compiled_parts.append(escaped)
        alts.append("$JOB".join(compiled_parts))
    return "^(" + "|".join(alts) + ")$"


def _render_modes_case(spec: PackageSpec) -> str:
    lines: list[str] = []
    for m in spec.modes:
        if m.script == "login":
            script_ref, pin_ref, x_name, is_fetch = "$SL", "$SL_SHA", "s", "0"
            rcmd = f'exec timeout -k 10 {m.remote} nice -n 19 bash -s {m.name} $ARG'
        else:
            script_ref, pin_ref, x_name, is_fetch = "$SF", "$SF_SHA", "fetch", "1"
            rcmd = f'exec timeout -k 10 {m.remote} nice -n 19 bash -s $ARG'
        lines.extend([
            f"  {m.name})",
            '    [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> <mode> <arg> [--check-only]"; exit 2; }',
            f'    ARG=$4; FLAG=${{5:-}}; ARGKIND={m.arg}; FAM={m.family}; JOBN={m.job}; WALL={m.local}; X={x_name}; IS_FETCH={is_fetch}',
            f'    SCRIPT={script_ref}; PIN={pin_ref}; RCMD="{rcmd}" ;;',
        ])
    return "\n".join(lines) + "\n"


def render_launcher(spec: PackageSpec, login_sha: str, fetch_sha: str, template_text: str | None = None) -> str:
    tpl = TEMPLATE_PATH.read_text(encoding="utf-8") if template_text is None else template_text
    if "\r" in tpl:
        raise PackageError("carriage return in launcher.template")
    pkg_dir = spec.path.parent
    rel_repo = os.path.relpath(spec.repo_root, pkg_dir).replace(os.sep, "/")
    replacements = {
        "__TITLE__": spec.scalars["title"],
        "__PKG_NAME__": spec.path.name,
        "__NUSER__": spec.scalars["remote_user"],
        "__OUTROOT__": spec.scalars["output_folder"],
        "__SNAPROOT__": spec.scalars["snap_folder"],
        "__HOST_L__": spec.scalars["host"],
        "__REPOROOT__": rel_repo,
        "__SL_NAME__": spec.scalars["login"],
        "__SF_NAME__": spec.scalars["fetch"],
        "__SL_SHA__": login_sha,
        "__SF_SHA__": fetch_sha,
        "__MODES_CASE__": _render_modes_case(spec),
        "__MRE_PATTERN__": _compile_mre(spec),
    }
    # one pass, so a value that looks like a placeholder (a title __MODES_CASE__) stays text
    text = re.sub(r"__[A-Z]+(?:_[A-Z]+)*__", lambda m: replacements[m[0]], tpl)
    return _load_render_power().apply(text)


def generate_or_check(pkg_path: Path, check: bool = False, template_text: str | None = None) -> tuple[bool, str]:
    spec = parse_package(pkg_path)
    pkg_dir = spec.path.parent
    login_path = pkg_dir / spec.scalars["login"]
    fetch_path = pkg_dir / spec.scalars["fetch"]
    launcher_path = pkg_dir / spec.scalars["launcher"]
    for p in (login_path, fetch_path):
        if not p.is_file():
            raise PackageError(f"missing script: {p}")
        if b"\r" in p.read_bytes():
            raise PackageError(f"carriage return in {p}")

    bound = _bound_bytes(spec)
    login_old = login_path.read_text(encoding="utf-8")
    login_new = filled_login(login_old, bound)
    check_settings_agree(spec, _files_with_settings(spec, login_new, fetch_path.read_text(encoding="utf-8"), bound))
    login_sha = hashlib.sha256(login_new.encode("utf-8")).hexdigest()
    fetch_sha = hashlib.sha256(fetch_path.read_bytes()).hexdigest()
    launcher_new = render_launcher(spec, login_sha, fetch_sha, template_text=template_text)
    launcher_old = launcher_path.read_text(encoding="utf-8") if launcher_path.is_file() else None

    drift: list[str] = []
    if login_old != login_new:
        drift.append(spec.scalars["login"])
    if launcher_old != launcher_new:
        drift.append(spec.scalars["launcher"])

    if check:
        if drift:
            return False, f"DRIFT {' '.join(drift)} ({len(bound)} bound files)"
        return True, f"OK ({len(bound)} bound files)"

    if login_old != login_new:
        login_path.write_bytes(login_new.encode("utf-8"))
    if launcher_old != launcher_new:
        launcher_path.write_bytes(launcher_new.encode("utf-8"))
        os.chmod(launcher_path, 0o755)
    l_sha = hashlib.sha256(launcher_new.encode("utf-8")).hexdigest()
    return True, f"wrote {' '.join(drift) or 'nothing'}; login {login_sha[:12]} fetch {fetch_sha[:12]} launcher {l_sha[:12]}"


def _settings_map(spec: PackageSpec) -> dict[str, str]:
    s = dict(spec.scalars)
    s["fetch_allow"] = ", ".join(spec.fetch_allow)
    for r in spec.rows:
        s[f"row.{r.kind}"] = r.summary()
    for m in spec.modes:
        s[f"mode.{m.name}.family"] = m.family
        s[f"mode.{m.name}.arg"] = m.arg
        s[f"mode.{m.name}.script"] = m.script
        s[f"mode.{m.name}.slurm_job_name"] = m.job
        s[f"mode.{m.name}.remote_time_limit"] = str(m.remote)
        s[f"mode.{m.name}.local_time_limit"] = str(m.local)
    return s


def _permitted_setting(key: str, old: str, new: str) -> bool:
    if key in PERMITTED:
        return True
    if key.startswith("mode."):   # a job may be renamed; a mode that submits none may not start to, nor the reverse
        last = key.rsplit(".", 1)[-1]
        return last in ("remote_time_limit", "local_time_limit") or (last == "slurm_job_name" and "-" not in (old, new))
    if key.startswith("row."):    # a new measurement of the same kind of row; never from measured to unmeasured
        return new.startswith("mem=") and old != "<absent>"
    return False


def _git(repo: Path, *args: str) -> bytes:
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1"}
    r = subprocess.run(["/usr/bin/git", "--no-replace-objects", "-C", str(repo), *args], capture_output=True, env=env)
    if r.returncode:
        raise PackageError(f"git {' '.join(args)}: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout


@dataclasses.dataclass(frozen=True)
class JobAtCommit:
    """One job's files as they are at its commit."""
    spec: PackageSpec
    files: dict[str, tuple[str, bytes]]   # repo path -> (kind, content)
    login: str
    fetch: str
    launcher: str
    stale: tuple[str, ...]                # written files that are not what this kit writes from the text file
    names_set: frozenset[str]             # settings that the login, fetch or a settings file sets by name


def read_job(ref: str, repo: Path) -> JobAtCommit:
    commit, _, rel = ref.partition(":")
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or not rel:
        raise PackageError(f"expected <40-hex commit>:<text file>, got {ref!r}")
    _check_safe_rel(rel, "text file path")
    if _git(repo, "cat-file", "-t", commit).strip() != b"commit":
        raise PackageError(f"{commit} is not a commit")

    def blob(path: str) -> bytes:
        entry = _git(repo, "ls-tree", "--full-tree", commit, "--", path).split()
        if len(entry) != 4 or entry[0] not in (b"100644", b"100755"):   # a link's content is only its target's name
            raise PackageError(f"{path} is not a regular file at {commit}")
        return _git(repo, "cat-file", "blob", entry[2].decode())

    raw = blob(rel)
    spec = parse_package(repo / rel, repo_root=repo, raw=raw)
    here = Path(rel).parent
    login, fetch, launcher = ((here / spec.scalars[k]).as_posix() for k in ("login", "fetch", "launcher"))
    bound = {b.path: blob(b.path) for b in spec.bound}
    files = {b.path: (b.kind, bound[b.path]) for b in spec.bound}
    files.update({login: ("login script", blob(login)), fetch: ("fetch script", blob(fetch)),
                  launcher: ("written launcher", blob(launcher))})
    files.setdefault(rel, ("text file", raw))
    login_text, fetch_text = files[login][1].decode("utf-8"), files[fetch][1].decode("utf-8")
    with_settings = _files_with_settings(spec, login_text, fetch_text, bound)
    check_settings_agree(spec, with_settings)
    login_want = filled_login(login_text, bound)
    launcher_want = render_launcher(spec, hashlib.sha256(files[login][1]).hexdigest(),
                                    hashlib.sha256(files[fetch][1]).hexdigest())
    stale = [p for p, want in ((login, login_want), (launcher, launcher_want)) if files[p][1] != want.encode("utf-8")]
    return JobAtCommit(spec, files, login, fetch, launcher, tuple(stale), frozenset(_names_set(with_settings)))


def _without_sums(text: str) -> str:
    i = text.index(BEGIN_SUMS) + len(BEGIN_SUMS)
    return text[:i] + text[text.index(END_SUMS):]


def other_change(old: str, new: str, old_spec: PackageSpec, new_spec: PackageSpec) -> str | None:
    """None if old and new differ only in lines that set a permitted setting to each job's own value; else the reason."""
    a, b = old.split("\n"), new.split("\n")
    if len(a) != len(b):
        return "lines added or removed"
    old_values, new_values = _setting_values(old_spec), _setting_values(new_spec)
    for n, (x, y) in enumerate(zip(a, b), 1):
        if x == y:
            continue
        ox, ny = _setting_line(x), _setting_line(y)
        if ox is None or ny is None or ox[:3] != ny[:3] or ox[0] in ("nodes", "remote_base") \
                or ox[0] not in old_values or ox[0] not in new_values:
            return f"line {n} is not a permitted setting"
        # a folder is written as its name or as its full path: the same way in both jobs
        if not any(ox[3] == v and ny[3] == w for v, w in zip(old_values[ox[0]], new_values[ox[0]])):
            return f"line {n} does not have the text file's value"
    return None


def unbound_changes(old_ref: str, new_ref: str, repo: Path, known: set[str], folders: set[str]) -> list[str]:
    """Warnings about files that changed between the two commits and are in no list: a forgotten import would hide there.
    Files directly in one of the folders are named; those further below are counted, since a package's folder also
    collects the records of its runs."""
    commits = [r.partition(":")[0] for r in (old_ref, new_ref)]
    changed = _git(repo, "diff-tree", "-r", "-z", "--name-only", "--no-renames", *commits).decode("utf-8", "replace")
    near, below = [], 0
    for path in changed.split("\0"):
        if not path or path in known:
            continue
        folder = path.rpartition("/")[0]
        if folder in folders:
            near.append(f"WARNING changed but not bound: {path!r}")
        elif any(f and path.startswith(f + "/") for f in folders):
            below += 1
    if below:
        near.append(f"WARNING {below} more changed files in folders below these, not named here")
    return near


def compare_packages(old_ref: str, new_ref: str, repo: Path) -> tuple[bool, str]:
    """(short path allowed, the list) for two jobs, each <commit>:<text file> in `repo`"""
    old, new = read_job(old_ref, repo), read_job(new_ref, repo)
    lines = [f"old job: {old_ref}", f"new job: {new_ref}"]
    reasons = [f"{p} in the {w} job is not what this kit writes" for w, j in (("old", old), ("new", new)) for p in j.stale]
    for rel in sorted(set(old.files) | set(new.files)):
        (ok, ob), (nk, nb) = old.files.get(rel, (None, None)), new.files.get(rel, (None, None))
        o_sha, n_sha = (hashlib.sha256(b).hexdigest() if b is not None else "-" for b in (ob, nb))
        same = ob == nb
        kind = ok or nk
        if ok is None or nk is None:
            reasons.append(f"only the {'new' if ok is None else 'old'} job has {rel}")
        elif ok != nk:
            kind = f"{ok} -> {nk}"
            reasons.append(f"{rel} changed its kind ({kind})")
        elif not same and ok in ("settings", "login script", "fetch script"):
            try:
                a, b = ob.decode("utf-8"), nb.decode("utf-8")
            except UnicodeDecodeError:
                why = "not plain text"
            else:
                if ok == "login script":   # its SUMS rows follow from the bound files, which have their own lines here
                    a, b = _without_sums(a), _without_sums(b)
                why = other_change(a, b, old.spec, new.spec)
            if why:
                reasons.append(f"{ok}{' file' if ok == 'settings' else ''} {rel}: {why}")
        elif not same and ok in BOUND_KINDS:
            reasons.append(f"{ok} file {rel} changed")
        # the written launcher follows from the text file (`stale` above); the text file is judged setting by setting
        lines.append(f"file {rel}: kind={kind} old={o_sha} new={n_sha} {'same' if same else 'changed'}")

    old_s, new_s = _settings_map(old.spec), _settings_map(new.spec)
    deletes = [r for j in (old, new) for r, (kind, _) in j.files.items() if kind == "deletes"]
    for k in sorted(set(old_s) | set(new_s)):
        ov, nv = old_s.get(k, "<absent>"), new_s.get(k, "<absent>")
        if ov != nv:
            lines.append(f"setting {k}: {ov} -> {nv}")
            if not _permitted_setting(k, ov, nv):
                reasons.append(f"setting {k} changed")
            elif k in FOLDER_KEYS and deletes:   # the same script would now delete somewhere else
                reasons.append(f"{k} changed, and {deletes[0]} deletes")
            elif k in JOB_SETTINGS and k not in new.names_set:
                reasons.append(f"setting {k} changed, but no script or settings file sets it by its name")
            elif k.endswith(".slurm_job_name") and not {"job_name", k.split(".")[1].replace("-", "_") + "_job_name"} & new.names_set:
                reasons.append(f"setting {k} changed, but no script or settings file sets it by its name")
    known = set(old.files) | set(new.files) | {r.partition(":")[2] for r in (old_ref, new_ref)}
    warnings = unbound_changes(old_ref, new_ref, repo, known, {p.rpartition("/")[0] for p in known})
    lines += warnings
    if reasons:
        lines.append("NOT ALLOWED: " + "; ".join(reasons))
    else:
        lines.append("SHORT PATH ALLOWED" + (", but read the warnings above: files changed that are not bound" if warnings else ""))
    return not reasons, "\n".join(lines)


def main(argv: list[str], repo: Path | None = None) -> int:
    try:
        if len(argv) == 1 and not argv[0].startswith("-"):
            _, msg = generate_or_check(Path(argv[0]), check=False)
            print(f"launch_kit: {msg}")
            return 0
        if len(argv) == 2 and argv[0] == "--check":
            ok, msg = generate_or_check(Path(argv[1]), check=True)
            print(f"launch_kit --check: {msg}")
            return 0 if ok else 1
        if len(argv) == 3 and argv[0] == "--compare":
            allowed, text = compare_packages(argv[1], argv[2], repo or find_repo_root(KIT_DIR))
            print(text)
            return 0 if allowed else 1
    except (PackageError, UnicodeDecodeError) as exc:
        print(f"launch_kit: ERROR: {exc}", file=sys.stderr)
        return 2
    print("usage: launch_kit.py [--check] <package.txt> | --compare <old commit>:<package.txt> <new commit>:<package.txt>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
