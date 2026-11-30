"""aside_p0_deploy.sh: it renames P0 CHECK2's deploy inside B, or refuses and moves nothing."""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "aside_p0_deploy.sh"
FENCE_REL = "docs/orchestration/state/2d-closeout/cov2d-fence-20261122/cov2d_fence.sh"
ACK = "cov2d-ACK-test-aside-p0-deploy-2026-11-28"
P0M_REAL = "4e9708a820acfc151cbc4695244d9aa1de6fa8ad"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


class WS:
    def __init__(self, tmp, fence_rc=0):
        self.tmp = tmp
        self.repo = tmp / "repo"
        f = self.repo / FENCE_REL
        f.parent.mkdir(parents=True)
        self.marker = tmp / "fence-ran"
        f.write_text(f"touch {self.marker}\nexit {fence_rc}\n")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "fence")
        self.M = git(self.repo, "rev-parse", "HEAD")
        self.B = tmp / "B"
        self.deploy = self.B / "deploy"
        self.deploy.mkdir(parents=True)
        (self.deploy / "remote.sh").write_text("P0's deploy\n")
        git(self.deploy, "init", "-q")
        git(self.deploy, "add", "-A")
        git(self.deploy, "commit", "-q", "-m", "P0 CHECK2's M")
        self.P0M = git(self.deploy, "rev-parse", "HEAD")
        self.dst = self.B / f"deploy-{self.P0M[:8]}"
        (self.B / "deploy-4fe6add5").mkdir()   # the first check's deploy, aside since CHECK2
        for p in ("run/p0/p0_check.json", "run/gates/ll5d_atime_post.txt", "prefix-pat/bin/runEventLoopOmniFold"):
            (self.B / p).parent.mkdir(parents=True, exist_ok=True)
            (self.B / p).write_text(p)

    def run(self, M=None, ack=ACK, test_door=True, ssh="env", p0m=None, stubs=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GEANTTW_")}
        if stubs:   # stand-ins on PATH, e.g. {"mv": "exit 1"}
            d = self.tmp / "stubs"
            d.mkdir(exist_ok=True)
            for name, body in stubs.items():
                (d / name).write_text(f"#!/bin/bash\n{body}\n")
                (d / name).chmod(0o755)
            env["PATH"] = f"{d}:{env['PATH']}"
        if test_door:
            env.update(GEANTTW_TEST_B=str(self.B), GEANTTW_SSH=ssh, GEANTTW_LOCAL_REPO=str(self.repo),
                       GEANTTW_TEST_P0M=p0m or self.P0M)
        elif ssh:
            env["GEANTTW_SSH"] = ssh
        return subprocess.run(["bash", str(SCRIPT), M or self.M, ack], capture_output=True, text=True, env=env)

    def untouched(self):
        return ((self.deploy / "remote.sh").read_text() == "P0's deploy\n" and not self.dst.exists()
                and all((self.B / p).read_text() == p for p in ("run/p0/p0_check.json", "run/gates/ll5d_atime_post.txt",
                                                                 "prefix-pat/bin/runEventLoopOmniFold")))


@pytest.fixture
def ws(tmp_path):
    return WS(tmp_path)


def test_renames_the_deploy_and_leaves_p0s_state(ws):
    p = ws.run()
    assert p.returncode == 0, p.stdout + p.stderr
    assert ws.marker.exists() and "fence: clear" in p.stdout and "== geanttw aside-p0-deploy rc=0" in p.stdout
    assert not ws.deploy.exists() and (ws.dst / "remote.sh").read_text() == "P0's deploy\n"
    assert git(ws.dst, "rev-parse", "HEAD") == ws.P0M
    assert f"moved {ws.deploy} -> {ws.dst} (HEAD {ws.P0M})" in p.stdout
    for q in ("run/p0/p0_check.json", "run/gates/ll5d_atime_post.txt", "prefix-pat/bin/runEventLoopOmniFold"):
        assert (ws.B / q).read_text() == q
    assert (ws.B / "deploy-4fe6add5").is_dir()


def test_fence_failure_stops_before_the_rename(tmp_path):
    w = WS(tmp_path, fence_rc=3)
    p = w.run()
    assert p.returncode == 8 and "STOP: cov2d_fence.sh exited 3" in p.stdout and w.untouched()


def test_a_deploy_at_another_commit_refuses(ws):
    git(ws.deploy, "commit", "-q", "--allow-empty", "-m", "moved on")
    p = ws.run()
    assert p.returncode == 8 and f"is at '{git(ws.deploy, 'rev-parse', 'HEAD')}', not P0 CHECK2's {ws.P0M}" in p.stdout
    assert ws.deploy.exists() and not ws.dst.exists()


@pytest.mark.parametrize("case", ["missing", "not_git"])
def test_a_deploy_that_is_not_p0s_checkout_refuses(ws, case):
    subprocess.run(["rm", "-rf", str(ws.deploy / ".git") if case == "not_git" else str(ws.deploy)], check=True)
    p = ws.run()
    assert p.returncode == 8 and f"REFUSED: {ws.deploy} is not a git checkout" in p.stdout and not ws.dst.exists()
    assert p.stdout.count("REFUSED") == 1   # it stops there, not at the HEAD check after it


def test_an_existing_target_refuses(ws):
    ws.dst.mkdir()
    p = ws.run()
    assert p.returncode == 8 and f"REFUSED: {ws.dst} exists" in p.stdout
    assert (ws.deploy / "remote.sh").read_text() == "P0's deploy\n" and not any(ws.dst.iterdir())


@pytest.mark.parametrize("plant", ["run/p2p3", "run/p2", "run/p3", "p3"])
def test_any_p2p3_output_refuses(ws, plant):
    (ws.B / plant).mkdir(parents=True)
    p = ws.run()
    assert p.returncode == 8 and f"REFUSED: {ws.B / plant} exists, before any P2–P3 step has run" in p.stdout
    assert ws.untouched()


@pytest.mark.parametrize("M,ack,msg", [("abc", ACK, "is not a 40-hex commit"),
                                       (None, "short", "a fresh cov2d ack (a token) is required"),
                                       ("0" * 40, ACK, "is not a commit of")])
def test_bad_arguments_refuse_before_any_ssh(ws, M, ack, msg):
    p = ws.run(M=M, ack=ack)
    assert p.returncode == 9 and msg in p.stdout and not ws.marker.exists() and ws.untouched()


def test_a_failing_mktemp_stops_before_any_ssh(ws):
    p = ws.run(stubs={"mktemp": "exit 1"})
    assert p.returncode == 8 and "STOP: mktemp" in p.stdout and not ws.marker.exists() and ws.untouched()


def test_an_m_without_the_fence_stops_before_any_ssh(ws):
    (ws.repo / FENCE_REL).unlink()
    git(ws.repo, "commit", "-q", "-am", "no fence")
    p = ws.run(M=git(ws.repo, "rev-parse", "HEAD"))
    assert p.returncode == 8 and f"STOP: no {FENCE_REL} at" in p.stdout and not ws.marker.exists() and ws.untouched()


def test_a_failing_mv_stops(ws):
    p = ws.run(stubs={"mv": "exit 1"})
    assert p.returncode == 8 and f"STOP: mv {ws.deploy} failed" in p.stdout and "did not take" not in p.stdout
    assert ws.untouched()


def test_an_mv_that_does_not_move_stops(ws):
    p = ws.run(stubs={"mv": "exit 0"})
    assert p.returncode == 8 and f"STOP: {ws.deploy} -> {ws.dst} did not take" in p.stdout and "moved " not in p.stdout
    assert ws.untouched()


def test_ssh_override_outside_the_tests_refuses(ws):
    p = ws.run(test_door=False, ssh="env")
    assert p.returncode == 9 and "GEANTTW_SSH is honoured only by the tests" in p.stdout
    assert not ws.marker.exists() and ws.untouched()


def test_the_real_connection_root_and_p0_commit_are_fixed():
    text = SCRIPT.read_text()
    assert ('SSH="ssh -o ControlMaster=no -o ControlPath=none -o BatchMode=yes -o ProxyJump=none '
            '-o ProxyCommand=none perlmutter.nersc.gov"') in text
    assert "B=/pscratch/sd/j/josephrb/geanttw-20261124\n" in text
    assert f"P0M={P0M_REAL}\n" in text
    remote = text.split("<<'EOF'", 1)[1].split("\nEOF\n", 1)[0]   # what runs on the login node
    assert "mv -n " in remote
    plain = remote.replace("->", "")   # the messages' arrows are not redirections
    assert all(w not in plain for w in ("rm ", "rmdir", "unlink", ">"))   # it deletes and writes nothing
