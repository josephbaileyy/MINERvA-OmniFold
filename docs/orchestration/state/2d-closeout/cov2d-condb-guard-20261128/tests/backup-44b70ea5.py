"""Capture local interaction records and verify independent remote copies."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from archive import (
    DEFAULT_MIN_FREE_BYTES,
    EXIT_LOW_DISK,
    LOW_DISK_ERRNOS,
    TEMP_PREFIX,
    InsufficientSpace,
    archive_lock,
    capture,
    install_signal_exit,
    require_free,
    sha256,
    staging,
    sweep_orphans,
    utc_now,
    write_json,
)

# cov2d's NERSC window protocol (agreed with cov2d and the director, 2026-12-02).
# cov2d owns WINDOW_LOCK; this tool only reads it. This tool owns BUSY_MARKER.
WINDOW_LOCK = Path.home() / ".cov2d" / "window.lock"
BUSY_MARKER = Path.home() / ".cov2d" / "backup-nersc.busy"
STALE_LOCK_SECONDS = 2 * 3600
EXIT_NERSC_DEFERRED = 76
EXIT_ALREADY_RUNNING = 77
# Name suffix for a replacement GitHub asset while it is being verified.
STAGED_SUFFIX = ".staged"

# Hosts that may connect WITHOUT the cov2d gate, spelled as the config names them.
# Everything else is gated (fail closed), and any host whose `ssh -G` hostname is
# under nersc.gov is gated whatever this list says.
UNGATED_HOSTS = frozenset({"delta"})
# Options for every gated connection: no multiplexing, so nothing outlives the
# leg (the user's ssh config gives NERSC hosts ControlMaster auto, ControlPersist
# 12h), and dead connections are noticed within about 30 s.
GATED_SSH_OPTIONS = (
    "-o",
    "BatchMode=yes",
    "-o",
    "ConnectTimeout=15",
    "-o",
    "ControlMaster=no",
    "-o",
    "ControlPath=none",
    "-o",
    "ServerAliveInterval=10",
    "-o",
    "ServerAliveCountMax=3",
)
UNGATED_SSH_OPTIONS = ("-o", "BatchMode=yes", "-o", "ConnectTimeout=15")


def _resolved_hostname(host: str) -> str | None:
    """Return the hostname ssh would connect to for ``host`` (no connection)."""
    try:
        output = subprocess.run(
            ["ssh", "-G", host],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for line in output.splitlines():
        key, _, value = line.partition(" ")
        if key == "hostname" and value.strip():
            return value.strip().lower()
    return None


def requires_gate(host: str) -> bool:
    """Return whether connections to ``host`` must pass the cov2d gate.

    Fail closed: gated unless the host is on UNGATED_HOSTS and ssh resolves it
    to a hostname outside nersc.gov.
    """
    if host.split("@")[-1] not in UNGATED_HOSTS:
        return True
    resolved = _resolved_hostname(host)
    if resolved is None:
        return True
    return resolved == "nersc.gov" or resolved.endswith(".nersc.gov")


def _ssh_options(gated: bool) -> tuple[str, ...]:
    return GATED_SSH_OPTIONS if gated else UNGATED_SSH_OPTIONS


def _record_child_group() -> None:
    """In a gated child after setsid, before exec: add child_pgid to the marker."""
    partial = BUSY_MARKER.with_name(BUSY_MARKER.name + f".{os.getpid()}.tmp")
    partial.write_text(
        f"pid={os.getppid()}\nstart_utc={GATE.started}\nchild_pgid={os.getpgrp()}\n"
    )
    os.replace(partial, BUSY_MARKER)


def _run_remote(command: list[str], *, timeout: int, capture: bool = False) -> str:
    """Run a remote command in its own process group; kill the group on any unwind.

    rsync and scp start ssh as a child. Killing only the parent on a timeout or
    signal would leave that ssh connected.
    """
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE if capture else None,
        text=True,
        start_new_session=True,
        # While this run holds the busy marker, the child names its own process
        # group in it before exec, so no live NERSC child is ever unrecorded.
        preexec_fn=_record_child_group if GATE.held else None,
    )
    try:
        output, _ = process.communicate(timeout=timeout)
    except BaseException:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        raise
    if process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, command)
    return output or ""


class NerscGate:
    """Back off from NERSC while cov2d holds a connection window.

    Before each NERSC leg this writes its own busy marker FIRST and only then
    reads cov2d's lock. Once a lock is seen, this and every remaining NERSC
    leg of the run is skipped. The marker is removed after each leg and on
    every exit. The lock is never written, removed or expired here: a lock
    older than STALE_LOCK_SECONDS still blocks and is logged as STALE-LOCK.
    """

    def __init__(self) -> None:
        self.deferred: str | None = None
        self.events: list[dict[str, Any]] = []
        self.held = False
        self.started = ""

    def _write_marker(self) -> None:
        BUSY_MARKER.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.started = utc_now()
        partial = BUSY_MARKER.with_name(BUSY_MARKER.name + f".{os.getpid()}.tmp")
        partial.write_text(f"pid={os.getpid()}\nstart_utc={self.started}\n")
        os.replace(partial, BUSY_MARKER)

    def _read_lock(self) -> dict[str, str] | None:
        """Return the lock's fields, or None only when nothing is at its path.

        Any entry at the path blocks, including a dangling symlink, an
        unreadable file and bytes that are not UTF-8 (fail closed).
        """
        try:
            status = os.lstat(WINDOW_LOCK)
        except FileNotFoundError:
            return None
        except OSError as error:
            return {"token": f"unreadable ({error})", "age_seconds": "unknown"}
        try:
            text = WINDOW_LOCK.read_bytes().decode("utf-8", errors="replace")
        except OSError as error:
            text = f"token=unreadable ({error})"
        fields = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
        fields["age_seconds"] = _lock_age(fields.get("issued_utc"), status.st_mtime)
        return fields

    def release(self) -> None:
        """Remove this process's busy marker if it is still ours."""
        self.held = False
        try:
            if f"pid={os.getpid()}\n" in BUSY_MARKER.read_text():
                BUSY_MARKER.unlink()
        except FileNotFoundError:
            pass

    def enter(self, leg: str) -> bool:
        """Claim the next NERSC leg; False means skip it (and all later ones)."""
        if self.deferred is not None:
            self.events.append(
                {"leg": leg, "result": "SKIPPED", "reason": self.deferred}
            )
            return False
        self._write_marker()
        lock = self._read_lock()
        if lock is None:
            self.held = True
            return True
        self.release()
        self.deferred = f"cov2d window lock token={lock.get('token', '?')}"
        event: dict[str, Any] = {
            "leg": leg,
            "result": "SKIPPED",
            "reason": self.deferred,
            "lock": lock,
        }
        age = lock["age_seconds"]
        if age.isdigit() and int(age) > STALE_LOCK_SECONDS:
            event["stale"] = True
            print(
                f"STALE-LOCK: {WINDOW_LOCK} is {lock['age_seconds']} s old "
                f"(token={lock.get('token', '?')}, lane={lock.get('lane', '?')}); "
                "NERSC legs stay skipped until cov2d or the director clears it",
                file=sys.stderr,
            )
        print(f"NERSC-DEFERRED: {leg}: {self.deferred}", file=sys.stderr)
        self.events.append(event)
        return False


REAPABLE_COMMANDS = frozenset({"ssh", "scp", "rsync"})


def reap_stale_marker() -> dict[str, Any] | None:
    """Clear a busy marker left by a killed run. Call only under the instance flock.

    Holding the flock proves no other backup.py is live, so any marker is a
    leftover. If it names a child process group that still has members, and
    every member is ssh, scp or rsync, the group is killed first. A group with
    any other member is not touched and the marker stays, so cov2d keeps
    waiting rather than this run killing an unrelated process.
    """
    for partial in BUSY_MARKER.parent.glob(BUSY_MARKER.name + ".*.tmp"):
        partial.unlink(missing_ok=True)
    try:
        text = BUSY_MARKER.read_bytes().decode("utf-8", errors="replace")
    except FileNotFoundError:
        return None
    fields = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    event: dict[str, Any] = {"leg": "startup", "marker": fields}
    group = fields.get("child_pgid", "")
    members = _group_members(int(group)) if group.isdigit() else {}
    if group and not group.isdigit():
        event.update(result="KEPT", reason="malformed child_pgid")
    elif members and not set(members.values()) <= REAPABLE_COMMANDS:
        event.update(result="KEPT", reason=f"unrelated group members {members}")
    else:
        if members:
            with suppress(ProcessLookupError):
                os.killpg(int(group), signal.SIGKILL)
            deadline = time.time() + 10
            while _group_members(int(group)) and time.time() < deadline:
                time.sleep(0.1)
        if group.isdigit() and _group_members(int(group)):
            event.update(result="KEPT", reason="child group survived SIGKILL")
        else:
            BUSY_MARKER.unlink(missing_ok=True)
            event.update(result="REAPED", killed_child_group=bool(members))
    print(f"STALE-MARKER: {event}", file=sys.stderr)
    GATE.events.append(event)
    return event


def _group_members(pgid: int) -> dict[int, str]:
    """Return {pid: command name} for live members of a process group."""
    if pgid <= 1 or pgid == os.getpgrp():
        return {0: "refused"}
    result = subprocess.run(
        ["pgrep", "-l", "-g", str(pgid)], capture_output=True, text=True
    )
    members = {}
    for line in result.stdout.splitlines():
        pid, _, name = line.strip().partition(" ")
        if pid.isdigit():
            members[int(pid)] = Path(name.strip()).name
    return members


def _lock_age(issued: str | None, mtime: float) -> str:
    """Seconds since the lock was issued (from issued_utc, else mtime)."""
    started = None
    if issued:
        with suppress(ValueError):
            started = datetime.fromisoformat(issued.replace("Z", "+00:00"))
    seconds = time.time() - (started.timestamp() if started else mtime)
    return str(int(seconds)) if seconds >= 0 else "unknown"


class NerscDeferred(OSError):
    """A NERSC leg was skipped because cov2d holds a connection window."""


GATE = NerscGate()


def _ssh(config: dict[str, Any], command: str) -> str:
    """Run one command on the NERSC archive host (always a gated leg)."""
    return _run_remote(
        ["ssh", *GATED_SSH_OPTIONS, config["remote_host"], command],
        timeout=120,
        capture=True,
    ).strip()


def _refresh_mirror(config: dict[str, Any]) -> dict[str, Any]:
    try:
        primary = _refresh_one_mirror(config)
        primary["result"] = "COMPLETE"
    except NerscDeferred as error:
        primary = {"result": "DEFERRED", "reason": str(error), "checked_at": utc_now()}
    primary["additional_mirrors"] = []
    for extra in config.get("additional_mirrors", []):
        try:
            result = _refresh_one_mirror(extra)
            result["result"] = "COMPLETE"
        except NerscDeferred as error:
            result = {"result": "DEFERRED", "reason": str(error)}
        except (OSError, subprocess.SubprocessError) as error:
            result = {"result": "UNAVAILABLE", "error": str(error)}
        result["label"] = extra["label"]
        primary["additional_mirrors"].append(result)
    return primary


def _refresh_one_mirror(config: dict[str, Any]) -> dict[str, Any]:
    mirror = Path(config["remote_mirror"])
    mirror.mkdir(parents=True, exist_ok=True, mode=0o700)
    started = utc_now()
    copied = []
    sources = [(relative, True) for relative in config["remote_sources"]]
    sources += [(relative, False) for relative in config.get("remote_files", [])]
    nersc = requires_gate(config["remote_host"])
    remote_shell = shlex.join(["ssh", *_ssh_options(nersc)])
    for relative, is_directory in sources:
        suffix = "/" if is_directory else ""
        source = config["remote_home"] + "/" + relative + suffix
        destination = mirror / relative
        directory = destination if is_directory else destination.parent
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        leg = "mirror " + config["remote_host"] + " " + relative
        if nersc and not GATE.enter(leg):
            raise NerscDeferred(GATE.deferred)
        try:
            _run_remote(
                [
                    "rsync",
                    "-a",
                    "--no-links",
                    "--chmod=Du=rwx,Dgo=,Fu=rw,Fgo=",
                    "-e",
                    remote_shell,
                    config["remote_host"] + ":" + source,
                    str(destination) + suffix,
                ],
                timeout=300,
            )
        finally:
            if nersc:
                GATE.release()
        copied.append(relative)
    return {"started_at": started, "finished_at": utc_now(), "sources": copied}


def _verify_github_package(config: dict[str, Any], summary: dict[str, Any]) -> None:
    root = Path(config["archive_root"])
    identifier = summary["snapshot_id"]
    package = root / "packages" / (identifier + ".tar.gz.age")
    receipt = root / "receipts" / (identifier + ".json")
    if package.stat().st_size >= 2 * 1024**3:
        raise ValueError("Package exceeds the release-asset size limit")
    repository = config["github_repository"]
    private = subprocess.check_output(
        ["gh", "api", "repos/" + repository, "--jq", ".private"], text=True
    ).strip()
    if private != "true":
        raise ValueError("Refusing archive transfer to a non-private repository")
    view = subprocess.run(
        [
            "gh",
            "release",
            "view",
            identifier,
            "--repo",
            repository,
            "--json",
            "assets,isDraft",
        ],
        capture_output=True,
        text=True,
    )
    if view.returncode:
        with tempfile.NamedTemporaryFile(
            mode="w", dir=staging(root), prefix=TEMP_PREFIX
        ) as notes:
            notes.write(
                "Private encrypted preservation package. This is not a scientific "
                "release or publication.\n\n"
                "Retain all packages named in the receipt's required_packages list. "
                "The recovery identity is held separately.\n"
            )
            notes.flush()
            subprocess.run(
                [
                    "gh",
                    "release",
                    "create",
                    identifier,
                    str(package),
                    str(receipt),
                    "--repo",
                    repository,
                    "--target",
                    "main",
                    "--prerelease",
                    "--title",
                    "Private preservation " + identifier,
                    "--notes-file",
                    notes.name,
                ],
                check=True,
                timeout=900,
            )
        names = {package.name, receipt.name}
        draft = False
    else:
        existing = json.loads(view.stdout)
        names = {asset["name"] for asset in existing["assets"]}
        draft = bool(existing["isDraft"])
    with tempfile.TemporaryDirectory(
        dir=staging(root), prefix=TEMP_PREFIX
    ) as temporary:
        scratch = Path(temporary)
        for asset, expected in [
            (package, summary["encrypted_sha256"]),
            (receipt, sha256(receipt)),
        ]:
            _ensure_github_asset(
                repository, identifier, asset, expected, names, scratch
            )
    if draft:
        subprocess.run(
            [
                "gh",
                "release",
                "edit",
                identifier,
                "--repo",
                repository,
                "--draft=false",
            ],
            check=True,
        )


def _github_asset_sha256(repository: str, tag: str, name: str, scratch: Path) -> str:
    """Download one release asset into scratch, hash it and remove it."""
    target = scratch / name
    target.unlink(missing_ok=True)
    subprocess.run(
        [
            "gh",
            "release",
            "download",
            tag,
            "--repo",
            repository,
            "--pattern",
            name,
            "--dir",
            str(scratch),
        ],
        check=True,
        timeout=900,
    )
    try:
        return sha256(target)
    finally:
        target.unlink(missing_ok=True)


def _ensure_github_asset(
    repository: str,
    tag: str,
    asset: Path,
    expected: str,
    names: set[str],
    scratch: Path,
) -> None:
    """Make the release hold ``asset`` with digest ``expected``, never clobbering.

    A present asset is judged by its downloaded digest, not its size. A good
    one is left alone. A bad one is replaced only after a copy uploaded under
    a staging name has downloaded with the right digest; until then the old
    asset stays in place.
    """
    if asset.name not in names:
        _gh_upload(repository, tag, asset)
    elif _github_asset_sha256(repository, tag, asset.name, scratch) == expected:
        return
    else:
        staged = scratch / (asset.name + STAGED_SUFFIX)
        if staged.name in names:
            _gh_delete_asset(repository, tag, staged.name)
        os.link(asset, staged)
        try:
            _gh_upload(repository, tag, staged)
        finally:
            staged.unlink()
        if _github_asset_sha256(repository, tag, staged.name, scratch) != expected:
            raise ValueError(
                f"Staged GitHub copy of {asset.name} has the wrong digest; "
                "the existing asset was left in place"
            )
        _gh_delete_asset(repository, tag, asset.name)
        asset_id = subprocess.check_output(
            [
                "gh",
                "api",
                f"repos/{repository}/releases/tags/{tag}",
                "--jq",
                f'.assets[] | select(.name == "{staged.name}") | .id',
            ],
            text=True,
        ).strip()
        subprocess.run(
            [
                "gh",
                "api",
                "-X",
                "PATCH",
                f"repos/{repository}/releases/assets/{asset_id}",
                "-f",
                "name=" + asset.name,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    if _github_asset_sha256(repository, tag, asset.name, scratch) != expected:
        raise ValueError(f"Downloaded GitHub asset {asset.name} digest mismatch")


def _gh_upload(repository: str, tag: str, path: Path) -> None:
    subprocess.run(
        ["gh", "release", "upload", tag, str(path), "--repo", repository],
        check=True,
        timeout=900,
    )


def _gh_delete_asset(repository: str, tag: str, name: str) -> None:
    subprocess.run(
        ["gh", "release", "delete-asset", tag, name, "--repo", repository, "--yes"],
        check=True,
    )


def _verify_nersc_package(config: dict[str, Any], summary: dict[str, Any]) -> None:
    identifier = summary["snapshot_id"]
    root = Path(config["archive_root"])
    package = root / "packages" / (identifier + ".tar.gz.age")
    remote = config["remote_archive"] + "/packages"
    if not GATE.enter("package " + identifier):
        raise NerscDeferred(GATE.deferred)
    try:
        _upload_nersc_package(config, summary, package, remote)
    finally:
        GATE.release()


def _upload_nersc_package(
    config: dict[str, Any], summary: dict[str, Any], package: Path, remote: str
) -> None:
    """Copy to a staging name, check its digest, and only then rename into place.

    A final copy that already has the right digest is never re-sent. A bad
    staged copy is removed and the existing final copy is left untouched.
    """
    expected = summary["encrypted_sha256"]
    final = remote + "/" + package.name
    staged = final + ".partial." + str(os.getpid())
    quoted = shlex.quote(final)
    existing = _ssh(
        config,
        f"umask 077; mkdir -p {shlex.quote(remote)}"
        f" && rm -f -- {quoted}.partial.*"
        f" && if [ -e {quoted} ]; then sha256sum -- {quoted}; fi",
    )
    if _first_field(existing) == expected:
        return
    _run_remote(
        [
            "scp",
            "-q",
            *GATED_SSH_OPTIONS,
            str(package),
            config["remote_host"] + ":" + staged,
        ],
        timeout=900,
    )
    if _first_field(_ssh(config, "sha256sum -- " + shlex.quote(staged))) != expected:
        _ssh(config, "rm -f -- " + shlex.quote(staged))
        raise ValueError(
            "NERSC staged package digest mismatch; the existing copy was left in place"
        )
    moved = _ssh(
        config,
        f"mv -f -- {shlex.quote(staged)} {shlex.quote(final)}"
        f" && sha256sum -- {shlex.quote(final)}",
    )
    if _first_field(moved) != expected:
        raise ValueError("NERSC package digest mismatch")


def _first_field(output: str) -> str:
    fields = output.split()
    return fields[0] if fields else ""


def replicate(
    config: dict[str, Any],
    summary: dict[str, Any],
    previous: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Upload one package and verify both independent remote copies.

    Parameters
    ----------
    config : dict
        Private machine configuration.
    summary : dict
        Verified local snapshot summary.
    previous : dict, optional
        The package's earlier remote receipt. A provider it marks VERIFIED is
        not contacted again, so a retry for the other provider cannot disturb
        a good copy.

    Returns
    -------
    dict
        Remote-copy status with explicit failure details.
    """
    previous = previous or {}
    receipt: dict[str, Any] = {
        "snapshot_id": summary["snapshot_id"],
        "checked_at": utc_now(),
        "github": "PENDING",
        "nersc": "PENDING",
    }
    pending = []
    for name, verify in [
        ("github", _verify_github_package),
        ("nersc", _verify_nersc_package),
    ]:
        if previous.get(name) == "VERIFIED":
            receipt[name] = "VERIFIED"
            receipt[name + "_verified_at"] = previous.get(
                name + "_verified_at", previous.get("checked_at")
            )
        else:
            pending.append((name, verify))
    root = Path(config["archive_root"])
    package = root / "packages" / (summary["snapshot_id"] + ".tar.gz.age")
    if pending:
        try:
            drifted = sha256(package) != summary["encrypted_sha256"]
            refusal = "Local package no longer matches its receipt; not replicated"
        except OSError as error:
            drifted, refusal = (
                True,
                f"Local package unreadable; not replicated ({error})",
            )
        if drifted:
            for name, _ in pending:
                receipt[name] = "FAILED"
                receipt[name + "_error"] = refusal
            pending = []
    for name, verify in pending:
        try:
            verify(config, summary)
        except NerscDeferred as error:
            receipt[name] = "DEFERRED"
            receipt[name + "_error"] = str(error)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            receipt[name] = "FAILED"
            receipt[name + "_error"] = str(error)
        else:
            receipt[name] = "VERIFIED"
            receipt[name + "_verified_at"] = utc_now()
    receipt["off_machine_verified"] = "VERIFIED" in (
        receipt["github"],
        receipt["nersc"],
    )
    write_json(root / "receipts" / (summary["snapshot_id"] + "-remote.json"), receipt)
    return receipt


def exit_status(
    *,
    required: list[dict[str, Any]],
    mirror: dict[str, Any] | None,
    excused_mirrors: set[str],
    deferred_this_run: bool,
) -> int:
    """Return 0, 76 or 1 for a finished run.

    0: every required package is VERIFIED at both providers and every checked
    mirror is COMPLETE. 76: the only shortfalls are NERSC legs that this run
    deferred to cov2d's window. 1: anything else. ``mirror`` is None when the
    run did not refresh mirrors (replicate-only). An additional mirror whose
    label is in ``excused_mirrors`` (Delta needs Duo) never affects the status.
    """
    shortfalls = []
    for receipt in required:
        if receipt.get("github") != "VERIFIED":
            shortfalls.append("github")
        if receipt.get("nersc") == "DEFERRED":
            shortfalls.append("deferred")
        elif receipt.get("nersc") != "VERIFIED":
            shortfalls.append("nersc")
    if mirror is not None:
        if mirror.get("result") == "DEFERRED":
            shortfalls.append("deferred")
        elif mirror.get("result") != "COMPLETE":
            shortfalls.append("mirror")
        for extra in mirror.get("additional_mirrors", []):
            if extra.get("label") in excused_mirrors:
                continue
            if extra.get("result") == "DEFERRED":
                shortfalls.append("deferred")
            elif extra.get("result") != "COMPLETE":
                shortfalls.append("mirror " + str(extra.get("label")))
    if not shortfalls:
        return 0
    if set(shortfalls) == {"deferred"} and deferred_this_run:
        return EXIT_NERSC_DEFERRED
    return 1


def _refuse_low_disk(latest: Path, error: OSError, swept: list[str]) -> None:
    report = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "completed_at": utc_now(),
        "result": "REFUSED_LOW_DISK",
        "error": str(error),
        "swept_staging": swept,
        "nersc_gate": GATE.events,
    }
    # The refusal stands even if the disk is too full to record it.
    with suppress(OSError):
        write_json(latest, report)
    print(json.dumps(report, indent=2))
    raise SystemExit(EXIT_LOW_DISK)


def main() -> None:
    """Run daily capture, retries, and remote verification."""
    install_signal_exit()
    try:
        _main()
    finally:
        GATE.release()


def _main() -> None:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--replicate-only", action="store_true")
    arguments = parser.parse_args()
    config = json.loads(arguments.config.read_text())
    root = Path(config["archive_root"])
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (root / "backup.instance.lock").open("a") as instance:
        try:
            fcntl.flock(instance.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(
                "ALREADY-RUNNING: another backup.py holds the instance lock",
                file=sys.stderr,
            )
            raise SystemExit(EXIT_ALREADY_RUNNING) from None
        reap_stale_marker()
        try:
            _run_locked(arguments, config, root)
        except OSError as error:
            if isinstance(error, InsufficientSpace) or (
                error.errno not in LOW_DISK_ERRNOS
            ):
                raise
            _refuse_low_disk(root / "latest-backup.json", error, [])


def _run_locked(
    arguments: argparse.Namespace, config: dict[str, Any], root: Path
) -> None:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    latest = root / "latest-backup.json"
    # First acts, before any transfer: sweep the tool's own staging leftovers
    # (they may be what filled the disk), then check the floor. The need covers
    # the largest package, which a GitHub check downloads into staging.
    with archive_lock(root):
        swept = sweep_orphans(root)
    floor = int(config.get("min_free_bytes", DEFAULT_MIN_FREE_BYTES))
    largest = max(
        (p.stat().st_size for p in (root / "packages").glob("*.tar.gz.age")),
        default=0,
    )
    try:
        require_free(root, floor, int(largest * 1.2), "backup start")
    except InsufficientSpace as error:
        _refuse_low_disk(latest, error, swept)
    previous = json.loads(latest.read_text()) if latest.exists() else {}
    state_path = root / "state.json"
    current_id = (
        json.loads(state_path.read_text()).get("latest_snapshot")
        if state_path.exists()
        else None
    )
    # One capture per UTC day once a run has fully succeeded; launchd's 6 h
    # interval is otherwise a retry cadence.
    if (
        not arguments.replicate_only
        and previous.get("date") == today
        and (previous.get("snapshot") or {}).get("snapshot_id") == current_id
        and previous.get("exit_status") == 0
    ):
        print(json.dumps({"result": "ALREADY_PROTECTED_TODAY", "date": today}))
        return
    # Retry all older packages so an interrupted transfer cannot break dependencies.
    for receipt_path in sorted((root / "receipts").glob("snapshot-*.json")):
        if receipt_path.name.endswith("-remote.json"):
            continue
        summary = json.loads(receipt_path.read_text())
        remote_path = receipt_path.with_name(receipt_path.stem + "-remote.json")
        remote = json.loads(remote_path.read_text()) if remote_path.exists() else {}
        if remote.get("github") != "VERIFIED" or remote.get("nersc") != "VERIFIED":
            replicate(config, summary, remote)
    mirror: dict[str, Any] | None = None
    if arguments.replicate_only:
        state = json.loads((root / "state.json").read_text())
        identifier = state["latest_snapshot"]
        summary = json.loads((root / "receipts" / (identifier + ".json")).read_text())
    else:
        try:
            mirror = _refresh_mirror(config)
        except (OSError, subprocess.SubprocessError) as error:
            mirror = {"result": "FAILED", "error": str(error), "checked_at": utc_now()}
        write_json(root / "remote-source-transfer.json", mirror)
        try:
            summary = capture(config)
        except InsufficientSpace as error:
            _refuse_low_disk(latest, error, swept)
    current_remote_path = root / "receipts" / (summary["snapshot_id"] + "-remote.json")
    remote = (
        json.loads(current_remote_path.read_text())
        if current_remote_path.exists()
        else {}
    )
    if remote.get("github") != "VERIFIED" or remote.get("nersc") != "VERIFIED":
        remote = replicate(config, summary, remote)
    # A manual capture may have finished while an older upload was in progress.
    for identifier in summary["required_packages"]:
        required_path = root / "receipts" / (identifier + "-remote.json")
        required = (
            json.loads(required_path.read_text()) if required_path.exists() else {}
        )
        if required.get("github") != "VERIFIED" or required.get("nersc") != "VERIFIED":
            acquisition = json.loads(
                (root / "receipts" / (identifier + ".json")).read_text()
            )
            replicate(config, acquisition, required)
    receipts = [
        json.loads((root / "receipts" / (identifier + "-remote.json")).read_text())
        for identifier in summary["required_packages"]
    ]
    dependency_status = {
        provider: all(receipt.get(provider) == "VERIFIED" for receipt in receipts)
        for provider in ["github", "nersc"]
    }
    status = exit_status(
        required=receipts,
        mirror=mirror,
        excused_mirrors={
            extra["label"]
            for extra in config.get("additional_mirrors", [])
            if extra["remote_host"] in UNGATED_HOSTS
        },
        deferred_this_run=GATE.deferred is not None,
    )
    transfer = root / "remote-source-transfer.json"
    report = {
        "date": today,
        "completed_at": utc_now(),
        "snapshot": summary,
        "remote": remote,
        "required_packages_verified": dependency_status,
        "remote_source_transfer": (
            json.loads(transfer.read_text()) if transfer.exists() else None
        ),
        "nersc_gate": GATE.events,
        "exit_status": status,
    }
    write_json(latest, report)
    print(json.dumps(report, indent=2))
    if status:
        raise SystemExit(status)


if __name__ == "__main__":
    main()
