"""Guard the gate freezes: every receipt sha256 must still match the checkout.

Added 2026-07-28 after commit 2732304 silently voided six bindings -- both Gate-4
entry points, the Gate-2 canonical-runtime dataloader, and the Gate-3 launcher
test -- with the whole suite still green. The edits were behaviourally inert on
Perlmutter, so only the hashes changed and nothing caught it.

This test fails on any NEW mismatch. The declared pre-existing drift is allowed by
the verifier's exact, source-qualified KNOWN_PREEXISTING set; --strict fails on it too.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

import pytest

_REPO = os.environ.get("MNV_REPO") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_VERIFIER = os.path.join(_REPO, "docs", "orchestration", "verify_hash_bindings.py")


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_no_new_broken_hash_bindings():
    r = subprocess.run([sys.executable, _VERIFIER, "--root", _REPO],
                       capture_output=True, text=True)
    assert r.returncode == 0, (
        "A receipt sha256 binding no longer matches the file it froze. If the edit "
        "was intended, the owning gate must be deliberately re-run and its receipt "
        "re-issued -- do not just update the hash.\n\n" + r.stdout + r.stderr)


def test_receipt_inventory_fires_when_a_live_binding_disappears():
    """The epoch inventory must detect erosion, not only total collector collapse."""
    receipt = os.path.join(_REPO, "docs", "orchestration", "state",
                           "gate5-cstat-spec-measurements-20260814.json")
    with open(receipt, "rb") as f:
        original = f.read()
    anchor = b'"sha256": "4fed4e2b7cd9444dcdec3a728cfdb9cc9088a10866efc965202592e1c37eaa8d"'
    replacement = anchor.replace(b'"sha256"', b'"sha256_at_issue"')
    assert original.count(anchor) == 1, "unique live-binding mutation anchor moved"
    try:
        with open(receipt, "wb") as f:
            f.write(original.replace(anchor, replacement, 1))
        r = subprocess.run([sys.executable, _VERIFIER, "--root", _REPO],
                           capture_output=True, text=True)
    finally:
        with open(receipt, "wb") as f:
            f.write(original)
        with open(receipt, "rb") as f:
            assert f.read() == original, f"RESTORE FAILED for {receipt}"
    assert r.returncode == 1, (
        "removing one live receipt binding left the verifier green; an exact inventory "
        "must catch gradual erosion, not only collapse.\n" + r.stdout + r.stderr)
    assert "RECEIPT BINDING INVENTORY CHANGED" in r.stdout, (
        "the mutation failed for an unrelated reason, so inventory erosion is still untested.\n"
        + r.stdout + r.stderr)


# Launch-code receipts are DISCOVERED, not named. Two reasons, both learned the hard way:
#
#  1. A hardcoded filename plus `pytest.skip(f"{receipt} absent")` is a vacuous pass waiting to
#     happen -- rename or re-date the receipt and the test goes green while checking nothing. The
#     2026-07-31 Gate-4 re-issue is exactly that rename (…-20260721.json -> …-20260731.json).
#  2. A superseded receipt must NOT be checked. Its hashes record what that gate ran against and are
#     preserved under `files_at_issue`; asserting them against the current tree would demand that a
#     re-issue never change any code, which is the opposite of what a re-issue is for.
#
# The floor is the same device as verify_hash_bindings.SHELL_PIN_FLOOR: a discoverer that silently
# matches nothing is the failure mode this file exists to catch. Raise it when a launch-code gate is
# added; lowering it needs the same justification as deleting a guard, because that is what it does.
#
# WAS `_LAUNCH_CODE_FLOOR = 2`, A SCALAR, REPLACED 2026-08-13 (OI-64(g), lane A, against its own commit).
# Two independent defects, and the second is why this is a semantics fix rather than a floor adjustment:
#
#  1. ZERO MARGIN, on a floor whose failure message could not name the real problem. Retiring
#     `…gate4-…20260812.json` that morning took the live count 3 -> 2, exactly the floor.
#     CORRECTION, and lane A's OI-64(g) overstated this: a re-issue-AND-retire does NOT trip it, because
#     the successor adds one live receipt as the predecessor drops one -- net zero, live stays 2. The real
#     trigger is narrower: a retirement with NO same-commit successor, which is the shape of retiring a
#     finished gate's receipt. At zero margin that trips a scalar floor whose message says "expected at
#     least 2" -- arbitrary, and its cheapest exit is lowering a guard this comment calls equivalent to
#     deleting one. The per-family form fails the same case with the message that is actually true:
#     "gate4's code freeze is checked by NOTHING." Same trigger, legible cause, no floor to lower.
#  2. THE SCALAR WAS STRICTLY WEAKER THAN ITS OWN STATED INTENT. "A discoverer that silently matches
#     nothing" is a per-family property: `>= 2` is satisfied by TWO Gate-4 receipts and ZERO Gate-3 ones,
#     which is exactly the blindness it exists to prevent. The test's own name says
#     `gate3_and_gate4`, and the scalar could not express the `and`.
#
# So families are DISCOVERED from every launch-code receipt on disk (live or superseded) and each one is
# required to have at least one LIVE receipt. That is self-maintaining -- a Gate-5 launch-code gate is
# covered the day its first receipt lands, with no constant to remember to raise -- and immune to the
# margin problem, because retiring a predecessor never takes a family's live count below the one its
# successor holds. `_LAUNCH_CODE_REQUIRED` is the residual floor against the whole directory vanishing or
# the filename grammar drifting, which discovery alone cannot catch.
_LAUNCH_CODE_REQUIRED = ("gate3", "gate4")
_LAUNCH_CODE_FAMILY = re.compile(r"-(gate\d+)-launch-code-gate-")


def _launch_code_receipts(live_only=True):
    """(name, payload) per launch-code-gate receipt in state/. live_only filters the retired ones.

    `live_only=False` is what makes family discovery possible: a family whose every receipt is
    superseded is invisible to the live set, and that is precisely the case the per-family assertion
    has to catch.
    """
    import glob
    import json
    out = []
    for p in sorted(glob.glob(os.path.join(_REPO, "docs", "orchestration", "state",
                                           "*launch-code-gate*.json"))):
        try:
            payload = json.load(open(p))
        except (json.JSONDecodeError, OSError):
            continue
        if live_only and (payload.get("status") == "SUPERSEDED" or "files" not in payload):
            continue
        out.append((os.path.basename(p), payload))
    return out


def _families(names):
    """{family: [name, ...]} off the FILENAME grammar. Unparseable names are returned under None."""
    out = {}
    for n in names:
        m = _LAUNCH_CODE_FAMILY.search(n)
        out.setdefault(m.group(1) if m else None, []).append(n)
    return out


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_gate3_and_gate4_launch_code_freezes_specifically():
    """The launch-code gates are the ones a refactor is most likely to touch."""
    import hashlib
    receipts = _launch_code_receipts()
    all_fams = _families(n for n, _ in _launch_code_receipts(live_only=False))
    live_fams = _families(n for n, _ in receipts)

    # The filename grammar is the discoverer here, so a name it cannot parse is a blind spot rather
    # than a curiosity -- it would drop that family out of BOTH sets and cancel silently.
    assert None not in all_fams, (
        f"launch-code receipt name(s) do not match {_LAUNCH_CODE_FAMILY.pattern!r}, so their family "
        f"cannot be determined and they would be silently uncovered: {all_fams[None]}")

    # Residual floor: discovery alone cannot notice the whole directory vanishing.
    missing_required = [f for f in _LAUNCH_CODE_REQUIRED if f not in all_fams]
    assert not missing_required, (
        f"no launch-code receipt AT ALL for {missing_required} -- expected families "
        f"{list(_LAUNCH_CODE_REQUIRED)}. Either the directory moved or the naming changed; a "
        f"discoverer that matches nothing reports success. Found families: {sorted(all_fams)}")

    # The per-family assertion, which is what the scalar floor could not express.
    dead = {f: v for f, v in all_fams.items() if f not in live_fams}
    assert not dead, (
        f"every launch-code receipt for {sorted(dead)} is superseded or has no `files` block, so that "
        f"gate's code freeze is checked by NOTHING while the suite stays green. A re-issue must land "
        f"its successor in the same commit that retires its predecessor. Retired: "
        f"{ {f: v for f, v in dead.items()} }. Live: { {f: v for f, v in live_fams.items()} }")
    for receipt, payload in receipts:
        for role, info in payload["files"].items():
            if not isinstance(info, dict) or "path" not in info:
                continue
            fp = os.path.join(_REPO, info["path"])
            assert os.path.exists(fp), f"{receipt}:{role} missing {info['path']}"
            got = hashlib.sha256(open(fp, "rb").read()).hexdigest()
            assert got == info["sha256"], (
                f"{receipt}:{role} {info['path']} drifted\n"
                f"  frozen {info['sha256']}\n  now    {got}")


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_superseded_receipts_hold_no_live_bindings():
    """A superseded receipt must not keep a live `files` block.

    If it does, the verifier stays red forever on a receipt that no longer owns those files, and the
    only ways out are hand-editing a hash (forbidden) or deleting the record (worse). The convention
    is to rename the block to `files_at_issue` and the inner key to `sha256_at_issue`, which is also
    what takes it out of verify_hash_bindings.collect(). Pin the convention so a future supersession
    cannot half-apply it."""
    import glob
    import json
    for p in sorted(glob.glob(os.path.join(_REPO, "docs", "orchestration", "state", "*.json"))):
        try:
            payload = json.load(open(p))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(payload, dict) or payload.get("status") != "SUPERSEDED":
            continue
        name = os.path.basename(p)
        assert "files" not in payload, (
            f"{name} is SUPERSEDED but still carries a live `files` block; rename it to "
            "`files_at_issue` (and `sha256` -> `sha256_at_issue`)")
        assert payload.get("superseded_by"), f"{name} is SUPERSEDED with no `superseded_by`"
        successor = os.path.join(_REPO, payload["superseded_by"])
        assert os.path.exists(successor), (
            f"{name} points at a successor that does not exist: {payload['superseded_by']}")
        for role, info in (payload.get("files_at_issue") or {}).items():
            assert "sha256" not in info, (
                f"{name}:{role} kept a live `sha256` key under files_at_issue; the verifier's "
                "collector harvests any dict with path+sha256, so this binding is still live")


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_archived_gate2_receipts_hold_no_live_bindings():
    """The same convention, for ARCHIVED Gate-2 runtime receipts under gate2/final/superseded-*/.

    Learned the hard way on 2026-08-05. Archiving the 2026-07-19 and r1 receipts INTO the repo made
    the verifier red again immediately: it walks every receipt it finds, so an archived one goes on
    pinning the code hashes that were current when it was written. The live pins had just been closed
    by the re-issue, and the archives re-broke them.

    Gate-2 receipts use a `code` block rather than `files`, so the sibling test above does not reach
    them. Retiring it is the same move: `code` -> `code_at_issue`, `sha256` -> `sha256_at_issue`,
    every digest preserved verbatim.
    """
    import glob
    import json
    pattern = os.path.join(_REPO, "nd-unfolding", "g2_fullevent", "gate2", "final",
                           "superseded-*", "*RECEIPT*.json")
    found = sorted(glob.glob(pattern))
    assert found, "no archived Gate-2 receipts found; this test would pass vacuously"
    for p in found:
        name = os.path.relpath(p, _REPO)
        payload = json.load(open(p))
        assert payload.get("status") == "SUPERSEDED", (
            f"{name} sits in a superseded-* directory but its status is "
            f"{payload.get('status')!r}; an archived receipt that still claims PASS will be read as "
            f"a live one")
        assert "code" not in payload, (
            f"{name} still carries a live `code` block; rename it to `code_at_issue` (and each "
            f"inner `sha256` -> `sha256_at_issue`) or the verifier stays red on files this receipt "
            f"no longer owns")
        at_issue = payload.get("code_at_issue")
        assert at_issue, f"{name} has neither `code` nor `code_at_issue`"
        for role, info in at_issue.items():
            assert "sha256" not in info, (
                f"{name}:{role} kept a live `sha256` under code_at_issue; the collector harvests any "
                f"dict carrying path+sha256, so that binding is still live")
            assert info.get("sha256_at_issue"), f"{name}:{role} lost its at-issue digest"
        assert payload.get("superseded_by"), f"{name} is SUPERSEDED with no `superseded_by`"
        successor = os.path.join(_REPO, payload["superseded_by"])
        assert os.path.exists(successor), (
            f"{name} points at a successor that does not exist: {payload['superseded_by']}")


# --------------------------------------------------------------------------------------
# FINDINGS long-form index completeness.
#
# CLAUDE.md: "an unindexed finding is one nobody will read, which is how nine of them sat
# orphaned until 2026-08-06", and FINDINGS.md's own index header says "Every
# `FINDING-*.md` in this directory must appear here." That rule was violated again the
# same day it was written down -- FINDING-20260806-j28-reroll-exact.md was created and
# left out of the index -- so it is now checked rather than remembered.
#
# Lives here, in the collected suite, and NOT in docs/orchestration/test_*.py: per
# FINDING-20260802-orchestration-tests-never-run.md those files are never collected, so a
# guard placed there would itself be the antipattern it is meant to prevent.
_ORCH = os.path.join(_REPO, "docs", "orchestration")
_FINDINGS = os.path.join(_ORCH, "FINDINGS.md")


def _indexed_finding_files():
    """Backticked FINDING-*.md names from TABLE ROWS only.

    Prose in the header legitimately mentions the literal patterns `FINDING-*.md` and
    `FINDING-<YYYYMMDD>-<slug>.md`; scanning the whole file would read those as index
    entries pointing at nonexistent files.
    """
    import re
    out = set()
    for line in open(_FINDINGS, encoding="utf-8"):
        if not line.lstrip().startswith("|"):
            continue
        for name in re.findall(r"`(FINDING-\d{8}-[^`]+\.md)`", line):
            out.add(name)
    return out


def test_every_longform_finding_is_indexed():
    on_disk = {f for f in os.listdir(_ORCH)
               if f.startswith("FINDING-") and f.endswith(".md")}
    assert on_disk, "no FINDING-*.md files found -- wrong directory?"
    missing = sorted(on_disk - _indexed_finding_files())
    assert not missing, (
        "these long-form findings are not in the FINDINGS.md index and so are invisible "
        "to a new session: " + ", ".join(missing))


def test_the_index_has_no_dangling_rows():
    dangling = sorted(n for n in _indexed_finding_files()
                      if not os.path.isfile(os.path.join(_ORCH, n)))
    assert not dangling, (
        "the FINDINGS.md index points at files that do not exist (renamed or deleted "
        "without updating the index): " + ", ".join(dangling))


# ---------------------------------------------------------------------------------------
# OI-96: the canonical-namespace FIELD pins.
#
# POWER-TESTED IN BOTH DIRECTIONS, because a guard that only demonstrates it accepts is not
# demonstrated (BEN-344), and because the instrument these pins REPLACE is wrong in both
# directions at once -- silent on an in-directory repoint, red on a prose deletion. A
# replacement that is only shown to pass would be indistinguishable from the thing it fixes.
#
# The mutations are applied IN PLACE and restored byte-exactly in a `finally`, then the
# restoration is ASSERTED. A test that leaves a mutated receipt behind would hand the next
# lane a red gate with no cause.

_PIN_RECEIPT = os.path.join(
    _REPO, "docs", "orchestration", "state", "annealed-nominal-complete-56563761.json")
_PIN_FILE = os.path.join(
    _REPO, "docs", "orchestration", "state",
    "canonical-namespace-field-pins-20260817.json")

# The pinned field, and a SIBLING inside the same protected directory. The sibling is the
# whole point: the occurrence count this replaces cannot see this edit, because the count of
# `fullevent_nominal/` is identical before and after.
_PINNED_VALUE = '"nd-unfolding/pet/fullevent_nominal/pet_fullevent_nominal_weights.npz"'  # NS-EXEMPT: mutation payload, substituted into a receipt and never opened
_SIBLING_VALUE = '"nd-unfolding/pet/fullevent_nominal/pet_fullevent_floor_weights.npz"'  # NS-EXEMPT: mutation payload, substituted into a receipt and never opened


def _verifier():
    return subprocess.run([sys.executable, _VERIFIER, "--root", _REPO],
                          capture_output=True, text=True)


def _with_mutation(path, old, new):
    """Apply one byte-level substitution, run the verifier, restore, assert restoration."""
    with open(path, "rb") as f:
        original = f.read()
    assert old.encode() in original, (
        f"anchor absent from {os.path.basename(path)} -- the receipt moved and this test is "
        f"asserting nothing. Re-read the file rather than deleting the case.")
    try:
        with open(path, "wb") as f:
            f.write(original.replace(old.encode(), new.encode(), 1))
        return _verifier()
    finally:
        with open(path, "wb") as f:
            f.write(original)
        with open(path, "rb") as f:
            assert f.read() == original, f"RESTORE FAILED for {path}"


@pytest.mark.skipif(not os.path.exists(_PIN_FILE), reason="field pin file not present")
def test_field_pin_fires_on_an_in_directory_repoint():
    """The case the occurrence count is SILENT on -- measured, that is why these pins exist."""
    r = _with_mutation(_PIN_RECEIPT, _PINNED_VALUE, _SIBLING_VALUE)
    assert r.returncode == 1, (
        "a canonical-baseline repoint to a sibling in the same directory did NOT fail the "
        "verifier. That is the BEN-133 repoint class and the entire reason for OI-96.\n"
        + r.stdout + r.stderr)
    assert "FIELD PIN" in r.stdout, (
        "it failed, but not as a field pin -- the message must name the field, or the next "
        "reader cannot tell a repoint from a hash drift.\n" + r.stdout)


@pytest.mark.skipif(not os.path.exists(_PIN_FILE), reason="field pin file not present")
def test_field_pin_is_silent_on_a_prose_edit():
    """The direction that matters for adoption: the incumbent goes RED here and must not."""
    r = _with_mutation(
        _PIN_RECEIPT,
        '"fullevent_nominal/ IS NOT TOUCHED.',  # NS-EXEMPT: mutation anchor, never opened
        '"The canonical baseline directory IS NOT TOUCHED.')
    assert r.returncode == 0, (
        "editing PROSE tripped the verifier. A guard that fires on a documentation tidy is "
        "the defect OI-96 was filed about, reproduced in its own fix.\n" + r.stdout + r.stderr)


@pytest.mark.skipif(not os.path.exists(_PIN_FILE), reason="field pin file not present")
def test_field_pin_fires_when_the_pointer_disappears():
    """Absence must fail. `if the key is present, check it` is the vacuous form (PB2)."""
    r = _with_mutation(_PIN_RECEIPT, '"canonical_baseline"', '"canonical_baseline_renamed"')
    assert r.returncode == 1, (
        "renaming the pinned block away left the verifier green -- the check skips what it "
        "cannot find, which is the failure mode it exists to prevent.\n" + r.stdout + r.stderr)
    assert "UNRESOLVED" in r.stdout, (
        "it failed, but did not report the pointer as UNRESOLVED, so a reader cannot tell a "
        "rename from a repoint.\n" + r.stdout)


@pytest.mark.skipif(not os.path.exists(_PIN_FILE), reason="field pin file not present")
def test_field_pin_floor_fires_on_an_emptied_pin_file():
    """A loop over an empty list reports success. That is BEN-184 one instrument along."""
    with open(_PIN_FILE, "rb") as f:
        original = f.read()
    doc = json.loads(original)
    assert doc["pins"], "the pin file is already empty -- this test would pass vacuously"
    doc["pins"] = []
    try:
        with open(_PIN_FILE, "w") as f:
            json.dump(doc, f, indent=1)
        r = _verifier()
    finally:
        with open(_PIN_FILE, "wb") as f:
            f.write(original)
        with open(_PIN_FILE, "rb") as f:
            assert f.read() == original, f"RESTORE FAILED for {_PIN_FILE}"
    assert r.returncode == 1, (
        "emptying the pin file left the verifier green. Zero pins must be BLIND, not a pass."
        "\n" + r.stdout + r.stderr)
    assert "FIELD PIN COLLECTOR WENT BLIND" in r.stdout, (
        "it failed, but not with the blind-collector message, so the remedy a reader reaches "
        "for would be wrong.\n" + r.stdout)


@pytest.mark.skipif(not os.path.exists(_PIN_FILE), reason="field pin file not present")
def test_coverage_fires_when_a_frozen_receipt_gains_an_unpinned_namespace_path():
    """Under-coverage reports as a clean pass unless something checks for it.

    The loop verifies the pins it HAS, so a RECORD-FROZEN receipt that newly names a
    protected path and is never pinned is invisible to it -- BEN-322's shape reproduced
    inside the guard written to fix it. Exercised on one of the five frozen receipts that
    legitimately carry NO namespace path field today.
    """
    victim = os.path.join(
        _REPO, "docs", "orchestration", "state",
        "p3f-pet-gate4-launch-code-gate-20260721.json")
    if not os.path.exists(victim):
        pytest.skip("frozen receipt absent")
    with open(victim, "rb") as f:
        original = f.read()
    doc = json.loads(original)
    assert "oi96_probe" not in doc, "probe key already present -- pick another receipt"
    doc["oi96_probe"] = "nd-unfolding/pet/fullevent_nominal/pet_fullevent_nominal_weights.npz"  # NS-EXEMPT: mutation payload, never opened
    try:
        with open(victim, "w") as f:
            json.dump(doc, f, indent=1)
        r = _verifier()
    finally:
        with open(victim, "wb") as f:
            f.write(original)
        with open(victim, "rb") as f:
            assert f.read() == original, f"RESTORE FAILED for {victim}"
    assert r.returncode == 1, (
        "a frozen receipt gained an unpinned path into the protected namespace and the "
        "verifier stayed green -- the pin set can then silently under-cover.\n"
        + r.stdout + r.stderr)
    assert "ARE NOT PINNED" in r.stdout, (
        "it failed, but not as a coverage gap, so the reader would reach for the wrong "
        "remedy -- regeneration is correct HERE and wrong for a mismatch.\n" + r.stdout)


@pytest.mark.skipif(not os.path.exists(_PIN_FILE), reason="field pin file not present")
def test_coverage_does_not_fire_on_a_receipt_whose_only_mention_is_prose():
    """The five receipts that carry only a SENTENCE must not be demanded of the pin set.

    The first version of the coverage check used a regex over the raw file and flagged all
    five -- the prose-versus-field confusion this item is about, reproduced inside its own
    fix. This asserts the shared rule, so a future 'simplification' back to a raw grep is a
    test failure rather than five phantom red receipts.
    """
    r = _verifier()
    assert r.returncode == 0, "baseline is not green; this case cannot be read\n" + r.stdout
    assert "ARE NOT PINNED" not in r.stdout, (
        "receipts whose only namespace occurrence is prose are being demanded of the pin "
        "set. The coverage rule must be the generator's field-level one, not a grep.\n"
        + r.stdout)


# ---------------------------------------------------------------------------
# OI-70: the inventory must be a property of the COMMIT, not of the disk.
#
# `receipt_inventory` used to resolve any bound path that merely EXISTED, while calling
# itself "committed repository inventory". Receipts bind data products, and data products
# are gitignored (`.gitignore` carries a bare `*.npz`), so a bound artifact present but
# untracked ADDED a live binding and tripped the identity check -- with the very same
# commit green in a clean checkout. That is how a docs-only commit got rejected on
# 2026-08-20 by `NONQUOTABLE-DIAGNOSTIC.xsec.slurm-56527676.npz`, which is ignored by
# `.gitignore:29`. 320 receipt-bound paths are gitignored, so on Perlmutter -- where those
# products actually exist -- the gate was systematically red for reasons unrelated to any
# edit, and its cheapest exit was bumping the constant the hook explicitly forbids bumping.
#
# THE FIXTURE IS A REAL GIT REPOSITORY, not a stubbed tracked-set. Gitignore semantics are
# git's, not this test's, and a fixture built from my own understanding of the rule cannot
# disagree with the rule. It is also why this is a unit test on `receipt_inventory` rather
# than on `main()`: `main()` asserts the real repo's 117/7586d636 constant, which a
# synthetic repo can never satisfy, and a test that has to fake the constant is testing the
# fake.
#
# A NARROWING GETS A TEST THAT IT DOES NOT FIRE, and one that it does not over-narrow. Both
# directions are asserted below off a single fixture, because "ignored file excluded" is
# only meaningful next to "same file, once tracked, included".
def _mkrepo(tmp_path):
    """A real git repo with an ignored data file bound by a committed receipt."""
    import hashlib
    import subprocess as sp
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    payload = b"synthetic bound product\n"
    (root / "data.npz").write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    (root / ".gitignore").write_text("*.npz\n")
    (root / "docs" / "receipt.json").write_text(
        json.dumps({"path": "data.npz", "sha256": digest}))
    git = ["git", "-C", str(root)]
    sp.run(git + ["init", "-q"], check=True)
    sp.run(git + ["add", ".gitignore", "docs/receipt.json"], check=True)
    sp.run(git + ["-c", "user.email=t@t", "-c", "user.name=t",
                  "commit", "-qm", "receipt"], check=True)
    return root, digest


def _verifier_module():
    spec = importlib.util.spec_from_file_location("vhb_under_test", _VERIFIER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_ignored_bound_artifact_is_not_inventoried(tmp_path):
    """The narrowing must NOT fire on an ignored artifact -- the OI-70 regression."""
    root, digest = _mkrepo(tmp_path)
    m = _verifier_module()
    pairs = [("data.npz", digest, "docs/receipt.json")]

    assert m.localize("data.npz", str(root)) is not None, (
        "fixture is inert: the bound file must EXIST, or this test would pass "
        "for the trivial reason that there was nothing to exclude")

    rows, _ = m.receipt_inventory(pairs, str(root), m.tracked_paths(str(root)))
    assert rows == [], (
        "an ignored, untracked bound artifact was inventoried as committed repository "
        f"inventory (OI-70). Present-on-disk is not committed. rows={rows}")


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_tracking_the_same_artifact_does_inventory_it(tmp_path):
    """...and must not over-narrow: tracked bound paths are still inventoried."""
    import subprocess as sp
    root, digest = _mkrepo(tmp_path)
    m = _verifier_module()
    pairs = [("data.npz", digest, "docs/receipt.json")]

    sp.run(["git", "-C", str(root), "add", "-f", "data.npz"], check=True)
    sp.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t",
            "commit", "-qm", "track the product"], check=True)

    rows, _ = m.receipt_inventory(pairs, str(root), m.tracked_paths(str(root)))
    assert rows == [("data.npz", digest)], (
        "force-adding the artifact made it committed content, so it MUST be "
        f"inventoried; the filter is over-narrow. rows={rows}")


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_tracked_paths_fails_closed_outside_a_repository(tmp_path):
    """An unreadable tracked-set must raise, never degrade to an empty inventory.

    An empty tracked set would drop every binding and report `0 / e3b0c442...` -- a
    green-looking number for a check that measured nothing, which is the exact quiet
    pass this file exists to prevent.
    """
    m = _verifier_module()
    with pytest.raises(RuntimeError, match="cannot enumerate tracked files"):
        m.tracked_paths(str(tmp_path))


# D02 listing scope (2026-12-20): main() asks `tracked_paths(root, candidates=...)`, exact per-path
# lookups with no whole-index listing. It must answer every candidate exactly as the listing does.
@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_candidate_lookup_equals_the_listing_on_every_spelling(tmp_path):
    import subprocess as sp
    root, _ = _mkrepo(tmp_path)
    m = _verifier_module()
    (root / "docs" / "sub").mkdir()
    (root / "docs" / "sub" / "kept.txt").write_text("k\n")
    os.symlink("kept.txt", root / "docs" / "sub" / "link.txt")
    sp.run(["git", "-C", str(root), "add", "docs/sub"], check=True)
    sp.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "more"],
           check=True)
    (root / "docs" / "staged.txt").write_text("s\n")
    sp.run(["git", "-C", str(root), "add", "docs/staged.txt"], check=True)     # in the index, not committed
    asked = {"docs/receipt.json", "docs/sub/kept.txt", "docs/sub/link.txt", "docs/staged.txt", "data.npz",
             "docs/sub", "docs", ".", "..", "../outside", "/abs/docs/receipt.json", "docs/./receipt.json",
             "docs/sub/../receipt.json", "docs/receipt.json/", "nope.txt", "a\nb"}
    full = m.tracked_paths(str(root))
    assert m.tracked_paths(str(root), candidates=asked) == asked & full == {
        "docs/receipt.json", "docs/sub/kept.txt", "docs/sub/link.txt", "docs/staged.txt"}
    assert m.tracked_paths(str(root), candidates=set()) == set()


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_candidate_lookup_fails_closed(tmp_path):
    """outside a repository, and when candidates exist but none is tracked: raise, never an empty inventory"""
    root, _ = _mkrepo(tmp_path)
    m = _verifier_module()
    with pytest.raises(RuntimeError, match="cannot enumerate tracked files"):
        m.tracked_paths(str(tmp_path), candidates={"docs/receipt.json"})
    with pytest.raises(RuntimeError, match="ZERO of 1 candidate"):
        m.tracked_paths(str(root), candidates={"data.npz"})


@pytest.mark.skipif(not os.path.exists(_VERIFIER), reason="verifier not present")
def test_main_asks_only_its_candidates(tmp_path, monkeypatch):
    """the receipt inventory in main() reaches git only through the candidate lookup: no `ls-files`"""
    m = _verifier_module()
    calls, real = [], m.subprocess.run
    monkeypatch.setattr(m.subprocess, "run", lambda a, *k, **kw: (calls.append(list(a)), real(a, *k, **kw))[1])
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    monkeypatch.setattr(m.sys, "argv", ["verify_hash_bindings.py", "--root", root])
    try:
        m.main()
    except SystemExit:
        pass
    git = [c for c in calls if c and c[0] == "git"]
    assert [c for c in git if "ls-files" in c or "ls-tree" in c] == [], git
    assert any("cat-file" in c for c in git), git


# --- A `revision`-pinned pair names a git object, not the worktree (talk provenance) ---

def _collect(doc):
    """Run the collector over one document and return (bindings, unpaired, revision_pinned)."""
    m = _verifier_module()
    out, unpaired, pinned = [], [], []
    m.collect(doc, "fixture.json", out, unpaired, pinned)
    return out, unpaired, pinned


def test_a_pair_without_a_revision_is_still_a_worktree_binding():
    """The control. If this stops holding, the narrowing below has eaten real coverage."""
    out, unpaired, pinned = _collect({"path": "a/b.py", "sha256": "0" * 64})
    assert out == [("a/b.py", "0" * 64, "fixture.json")]
    assert pinned == []


def test_a_pair_carrying_a_revision_is_routed_away_from_the_worktree_check():
    """`{path, revision, sha256}` pins a git object; the checkout cannot contradict it.

    Its readers fetch it with `git show <revision>:<path>` and never look at the working
    tree, so comparing the digest against the checkout is a category error that reports
    MISMATCH whenever the live file legitimately moves on.
    """
    out, unpaired, pinned = _collect(
        {"path": "VALIDATION_LEDGER.md", "revision": "deadbeef", "sha256": "1" * 64})
    assert out == []
    assert pinned == [("VALIDATION_LEDGER.md", "1" * 64, "fixture.json")]


def test_a_revision_pinned_role_key_is_routed_too():
    """The `<role>_sha256` shape needs the same treatment, or half the rule leaks."""
    out, _, pinned = _collect(
        {"driver": "x/y.py", "driver_sha256": "2" * 64, "revision": "cafe"})
    assert out == []
    assert pinned == [("x/y.py", "2" * 64, "fixture.json")]


def test_a_revision_pinned_pair_is_NOT_silently_dropped():
    """It must land somewhere a reader can see, for the reason `unpaired` exists.

    A collector that quietly stops seeing a shape reports ALL BINDINGS INTACT and is
    indistinguishable from one that looked. This is the test that fails if someone
    "simplifies" the routing into a bare `continue`.
    """
    _, _, pinned = _collect(
        {"sources": [{"path": "a", "revision": "r1", "sha256": "3" * 64},
                     {"path": "b", "revision": "r2", "sha256": "4" * 64}]})
    assert len(pinned) == 2


def test_a_revision_pinned_bare_sha_does_not_become_an_unpaired_complaint():
    """`unpaired` means "bound to nothing and never compared" -- a git pin is neither."""
    out, unpaired, pinned = _collect({"revision": "abc", "sha256": "5" * 64})
    assert out == [] and pinned == [] and unpaired == []


#: The revision-pinned pairs that have been REVIEWED, as (receipt, path, revision, sha256).
#: When the collector was narrowed (ab341cc4, 2026-09-09 13:37) the tree held zero such pairs.
#: One minute later f71ad116 landed the Sep-09 talk, whose measurement tables record the sources
#: they read as `{path, revision, sha256}` -- exactly the shape the narrowing was written for.
#: Reviewed 2026-09-23: all 12 digests match `git show <revision>:<path>`, and 11 of them name a
#: tracked path, so excluding them from the worktree comparison removes 11 rows that would
#: otherwise compare an immutable git object against a file that has legitimately moved on
#: (VALIDATION_LEDGER.md among them). A pair outside this set is unreviewed and fails below.
_TALK = "docs/sep-09-presentation/ai-research-talk/measurements/"
_REV_901F = "901f2c647355d69412b5c190fcb1df02d1c8aa14"
_RPD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/"
_EWF_PRE = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/e-witness/"
            "receipts/fetch-20261219T060631Z/root/e-witness-20261218/pre.json")
REVIEWED_REVISION_PINNED = frozenset({
    # Reviewed 2026-10-05 at the PET integration (pet-direct-token-comparison merged into main): the 17 pairs
    # of the comparison study's execution and local-validation receipts. Each digest matches
    # `git show <revision>:<path>` (17/17), and every revision is an ancestor of this tree.
    *{(f"nd-unfolding/pet/direct_token_comparison/{src}", path, rev, sha) for src, path, rev, sha in (
        ('execution_runs/20260911-calibration/execution-revision-binding.json',
         'nd-unfolding/pet/direct_token_comparison/calibration_measure.py',
         '106ba9a872989e2617a68f48333e7c831f94c67e', '70abab75ca3fc25df89bc71bfb79fd28c97e5fbd48f5331f02042f1314836aa3'),
        ('execution_runs/20260911-retry1/execution-revision-binding.json',
         'nd-unfolding/pet/direct_token_comparison/calibration_measure.py',
         '46fe3d7cd3c88570d7449a884adc4f8ffc44f041', 'e3458a17592588b78dca442cf586abd7d9133b1b6ed30a228c95db0370cdf51a'),
        ('execution_runs/20260911-retry1/execution-revision-binding.json',
         'nd-unfolding/pet/run_typed_token_comparison.py',
         '46fe3d7cd3c88570d7449a884adc4f8ffc44f041', '7597d48826fe0b1913dc89bb6a15bf5a4befa773ac2970bd7b7e3525080e51fb'),
        ('execution_runs/20260911-retry1/execution-revision-binding.json',
         'nd-unfolding/pet/typed_descriptor_keras.py',
         '46fe3d7cd3c88570d7449a884adc4f8ffc44f041', 'dccc8c616c03c24db2ce29bd0b6de56d08d37468fbdff2b6d1935c6ff2c9348f'),
        ('execution_runs/20260911-retry1/execution-revision-binding.json',
         'nd-unfolding/pet/typed_descriptors.py',
         '46fe3d7cd3c88570d7449a884adc4f8ffc44f041', '1a0469778cc86948c7da2ff7d5795f8d19625b2ebd755eb429c8e57f4fedf08b'),
        ('execution_runs/20260911-retry1/execution-revision-binding.json',
         'nd-unfolding/pet/typed_token_comparison.py',
         '46fe3d7cd3c88570d7449a884adc4f8ffc44f041', '905aac2dcad3eeb34dd4e21c2196af1ced6d2a58aaa68b7dc328ad737e332b95'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/direct_token_comparison/calibration_measure.py',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', '000dffd97ffc2cb43826ac2d1319b08e5bfdb8011e18d381b4c2e0434c2fee01'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/direct_token_comparison/compatibility-authorization.json',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', '0ddf01d3ed5b09b4519425fae5f0b0f9192202659236972bca62d92bcc8b4f83'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/direct_token_comparison/compatibility_preflight.py',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', 'b4092b3ac46ec5fcb3ea95f0903a8acae15042e80ec261edec0bd20ab0794d6c'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/direct_token_comparison/reference/typed_token_comparison_cpu.py',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', '905aac2dcad3eeb34dd4e21c2196af1ced6d2a58aaa68b7dc328ad737e332b95'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/direct_token_comparison/repair-manifest.json',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', '74ec7606e12eb43e29f98d23a70601913e00835b1853d9bcfdb91914aaf10074'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/direct_token_comparison/sbatch_compatibility_calibration.sh',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', 'd7b88fe9cba79d0e9f62ec86657c3e3311532005afdf7aca9d55e8230bafd375'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/run_typed_token_comparison.py',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', '7597d48826fe0b1913dc89bb6a15bf5a4befa773ac2970bd7b7e3525080e51fb'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/typed_descriptor_keras.py',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', 'dccc8c616c03c24db2ce29bd0b6de56d08d37468fbdff2b6d1935c6ff2c9348f'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/typed_descriptors.py',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', '1a0469778cc86948c7da2ff7d5795f8d19625b2ebd755eb429c8e57f4fedf08b'),
        ('execution_runs/20260913-compatibility/execution-revision-binding.json',
         'nd-unfolding/pet/typed_token_comparison.py',
         '7673b2de5210da0d2679ed98da62a4d0f2e042b2', '36306f3500a07764b537f8e1264bab757438a3610e26ed954b4327dcd14c70b7'),
        ('local_validation/20260913/validation.json',
         'nd-unfolding/pet/typed_token_comparison.py',
         '46fe3d7cd3c88570d7449a884adc4f8ffc44f041', '905aac2dcad3eeb34dd4e21c2196af1ced6d2a58aaa68b7dc328ad737e332b95'),
    )},
    # Reviewed 2026-11-30 (minerva-lib, on the director's ratchet ticket): RPD-RECO's prologue-4 strace, which
    # 29 receipts pin as {path, revision, sha256} at #929's merge (68a36cf8). The first reached main with #953
    # (a50aa606, 2026-11-08) unreviewed, and this test has failed since (bisected on main's first-parent line).
    # One distinct pair: `git show 68a36cf8:<strace> | sha256sum` is e925be68..., which is the pinned digest;
    # 68a36cf8 is an ancestor of this tree; and the worktree file has the same digest.
    *{(src, _RPD + "prologue4-20261108/run/prologue.strace", "68a36cf8f013aab145faf3cf7ed8d64971a433d8",
       "e925be68626e21f88d8ffb2dc5a2295bfe1b3047a00450b4a843ef307105d4ad") for src in (
        _RPD + 'd2s0-20261124/production-config.ready.json',
        _RPD + 'd2s0-20261124/run-20261124/records/production-config.ready.json',
        _RPD + 'd2s0e1-20261127/production-config.ready.json',
        _RPD + 'd2s0e1-20261127/run-20261127/records/production-config.ready.json',
        _RPD + 'flux1-20261111/production-config.ready.json',
        _RPD + 'flux1-20261111/run-61206960/records/run/extract-config.json',
        _RPD + 'flux1-20261111/run-61206960/records/run/original-config.json',
        _RPD + 'flux2-20261122/production-config.ready.json',
        _RPD + 'flux2-20261122/run-61806073/records/run/extract-config.json',
        _RPD + 'flux2-20261122/run-61806073/records/run/original-config.json',
        _RPD + 'flux3-20261123/production-config.ready.json',
        _RPD + 'flux3-20261123/run-61861637/records/run/extract-config.json',
        _RPD + 'flux3-20261123/run-61861637/records/run/original-config.json',
        _RPD + 'flux4-20261126/production-config.ready.json',
        _RPD + 'flux4-20261126/run-62051670/records/run/extract-config.json',
        _RPD + 'flux4-20261126/run-62051670/records/run/original-config.json',
        _RPD + 'late-platform-library-repair-20261108/TRACE-EVIDENCE.json',
        _RPD + 'late-platform-library-repair-20261108/production-config.draft.json',
        _RPD + 'p0-20261123/production-config.ready.json',
        _RPD + 'p0-20261123/run-20261124/records/production-config.ready.json',
        _RPD + 'p0e1-20261126/production-config.ready.json',
        _RPD + 'p0e1-20261126/run-20261127/records/production-config.ready.json',
        _RPD + 'prologue5-20261108/policy-config.json',
        _RPD + 'ready-config-proposal-20261111/production-config.proposed.json',
        _RPD + 'trace-classifier-repair-20261108/PROVENANCE-BINDINGS.json',
        _RPD + 'trace-classifier-repair-20261108/SOURCE-IDENTITIES.json',
        _RPD + 'trace-classifier-repair-20261108/TRACE-EVIDENCE.json',
        _RPD + 'trace-classifier-repair-20261108/production-config.draft.json',
        'nd-unfolding/tests/fixtures/fd_rpd_reco_trace/prologue4/manifest.json',
    )},
    # Reviewed 2026-12-09 (ens-build, the ENSEMBLE §8 lateral re-dump package): its table pins the dumper the ten
    # lateral dumps ran at, the producer commit c1cba7bf. `git show c1cba7bf:nd-unfolding/s5p_input_dumps.py | sha256sum`
    # is 8ea98b26..., the pinned digest; c1cba7bf is an ancestor of this tree; the worktree file has moved on (7e925087).
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209/"
     "tables/latredump.json", "nd-unfolding/s5p_input_dumps.py", "c1cba7bfb214a82abde5580c72c9ef3c4704e73f",
     "8ea98b26300db7016b862d4aba9a4c5af78471c00868b501bdab82705195c3a3"),
    (_TALK + "metrics.json", "docs/orchestration/receipts/RECEIPT-2d-agreement-windows-20260821.json",
     _REV_901F, "f84305193b8886f22d83a31269feaf4d73829a315e5a7be8096ac071e390dc82"),
    (_TALK + "metrics.json", "nd-unfolding/pet/fullevent_nominal/GATE_AB_PUSH_PROVENANCE.json",
     _REV_901F, "8d3079f828175119df7ea156547ecd6869c9ea3e5f7892b092c7521758cbdc4f"),
    (_TALK + "metrics.json",
     "nd-unfolding/pet/fullevent_nominal/GATE_AB_PUSH_PROVENANCE.slurm-56445883.batch512.json",
     _REV_901F, "9901a23bbe20dd614cfbfd8e24f19c24e259aa4f3303b9a203844e71f1f7484c"),
    (_TALK + "two_d_uncertainty.json",
     "2d-unfolding/uq/universe_stage2_MEFHC_full_matcorr_fluxfix/MEFHC_fig6_7_uncertainty_summary.txt",
     _REV_901F, "0571c4ade51f1d22eb2b4957db5aa8f417f10559cdb36a28ebb1b9332cc1b40b"),
    (_TALK + "two_d_uncertainty.json", "2d-unfolding/2D_OMNIFOLD_STUDY_STATUS.md",
     _REV_901F, "084a88ae4436b28a5df0989cba73c859fa6a659ce7cf858851b0f973f7036c04"),
    (_TALK + "two_d_uncertainty.json", "2d-unfolding/2D_OMNIFOLD_REFERENCE.md",
     _REV_901F, "9c7d2b195dab8e6ca419482be6b006a6cc95be1788ab08cc7b4d1d7516cae450"),
    (_TALK + "two_d_uncertainty.json", "VALIDATION_LEDGER.md",
     _REV_901F, "46110d7be0507701bf5314bc4ed14f56995744bd78bb43fda1da6312974078e9"),
    (_TALK + "two_d_uncertainty.json", "2d-unfolding/uq/analyze_universes.py",
     _REV_901F, "c070e852cda3e647b4ede439fc4fcc38ad73c313b1fa071d44a856039dcbc148"),
    (_TALK + "two_d_uncertainty.json", "2d-unfolding/minerva_paper_anc/README",
     _REV_901F, "715fd56e53d61bf07565dac4195b1f7d71d2f6453ea014f19144d1965a6ffe2a"),
    (_TALK + "corner_comparison.json", "VALIDATION_LEDGER.md",
     _REV_901F, "46110d7be0507701bf5314bc4ed14f56995744bd78bb43fda1da6312974078e9"),
    (_TALK + "corner_comparison.json", "docs/analysis-note/sec_eavailw.tex",
     _REV_901F, "d59a0604c217cf72a38354564a08df0c87443fb2d4fe9beaadb27207f4af7e9b"),
    (_TALK + "corner_comparison.json", "docs/COLLABORATOR_QUESTIONS.md",
     _REV_901F, "8648f2a848b92e6d8db6e9ae8a2d46169c764542ba77735610f0150953b342cf"),
    # Reviewed 2026-12-19 (tier3-design, DIR-GO-EW-SUBMIT-FETCH-20261219): the e-witness pre step's code identity for
    # job 63462610 (fetch receipt c1154b44). e_witness.py step 3 records each reference row's code file with the
    # reference deploy's pin as its revision: t0 rows at ce85acbe (fs4-20261210-deploy), E1 at 2741a8b0
    # (pfbs-20261209-deploy). 33 pairs, 23 distinct quads; each digest equals `git show <revision>:<path>` (23/23).
    (_EWF_PRE,
     '2d-unfolding/unfold_2d_omnifold_unbinned.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', '74a4ed69c3fa9c4ae5b6866f36343212b8d3f903fddde6c7bd40c382c1167d56'),
    (_EWF_PRE,
     '2d-unfolding/unfold_2d_omnifold_unbinned.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '74a4ed69c3fa9c4ae5b6866f36343212b8d3f903fddde6c7bd40c382c1167d56'),
    (_EWF_PRE,
     'docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-package/newpins-20261208/relocation.json',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', 'b66bc9c208d0be22cb4b8b96067d83ffad450ad4fecd31659b56f19aab23435e'),
    (_EWF_PRE,
     'nd-unfolding/estimator_stability_probe.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', '37ff9d028e53685db1c5adc606061235b21e5cb8a86752f5f0f987e6851dd9b0'),
    (_EWF_PRE,
     'nd-unfolding/estimator_stability_probe.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '37ff9d028e53685db1c5adc606061235b21e5cb8a86752f5f0f987e6851dd9b0'),
    (_EWF_PRE,
     'nd-unfolding/fs4_t0_entry.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '75057b37eec329f89351970991d7a94baa64b8eabce82f16f2cdff831ac755af'),
    (_EWF_PRE,
     'nd-unfolding/omnifold_nn_core.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', '24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582'),
    (_EWF_PRE,
     'nd-unfolding/omnifold_nn_core.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582'),
    (_EWF_PRE,
     'nd-unfolding/s5c_pseudo.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', 'd81d4f46fb55f25fdf7ce2e4b9a9a63bf876beaf754bdc250eee974579e11f5d'),
    (_EWF_PRE,
     'nd-unfolding/s5c_pseudo.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', 'd81d4f46fb55f25fdf7ce2e4b9a9a63bf876beaf754bdc250eee974579e11f5d'),
    (_EWF_PRE,
     'nd-unfolding/s5c_unfold.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', '510d749a2e82fa448de6172753ae2adc9ebd81a89d4f18bf76beb5faa8bb3968'),
    (_EWF_PRE,
     'nd-unfolding/s5c_unfold.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '510d749a2e82fa448de6172753ae2adc9ebd81a89d4f18bf76beb5faa8bb3968'),
    (_EWF_PRE,
     'nd-unfolding/s5e_candidate.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', 'bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7'),
    (_EWF_PRE,
     'nd-unfolding/s5e_candidate.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', 'bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7'),
    (_EWF_PRE,
     'nd-unfolding/s5e_deform.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', '6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f'),
    (_EWF_PRE,
     'nd-unfolding/s5e_deform.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f'),
    (_EWF_PRE,
     'nd-unfolding/s5e_trace.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', 'c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1'),
    (_EWF_PRE,
     'nd-unfolding/s5n_pseudo.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', '8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c'),
    (_EWF_PRE,
     'nd-unfolding/s5n_pseudo.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c'),
    (_EWF_PRE,
     'nd-unfolding/s5p_nullexp.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab'),
    (_EWF_PRE,
     'nd-unfolding/s5p_numerics.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', '7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185'),
    (_EWF_PRE,
     'nd-unfolding/xsec_nd.py',
     '2741a8b0556c94ae7ce159655cc903d6acb58ae1', '454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5'),
    (_EWF_PRE,
     'nd-unfolding/xsec_nd.py',
     'ce85acbeb54ba9b50c19e9befcc021a39101cbaf', '454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5'),
})
#: How many TRACKED worktree bindings excluding the reviewed set costs. Measured 2026-09-23 at 11 (the Sep-09
#: talk). Re-measured 2026-10-05 at the PET integration: 24 = those 11 + 13, the distinct (path, sha256) pairs of the
#: 17 PET comparison pairs reviewed above (several receipts pin the same file at the same digest). Enumerated, not
#: inferred: no other binding is excluded, and every one of the 13 names an immutable revision of a PET comparison
#: file that has since moved on -- the case this narrowing exists for.
#: Re-measured 2026-11-30 with the 29 RPD-RECO strace pairs reviewed: still 24, because excluding them removes no
#: tracked binding.
#: Re-measured 2026-12-02 with the Tune v1 integral receipt (state/note-audit-20261202/tunev1-integral/; the
#: director's ruling of 2026-12-02 on PR #1627): 23. Enumerated with and without that receipt: with_pins 205 -> 209,
#: without 181 -> 186, and the receipt's five inputs are the only rows added to either. One of them,
#: 2d-unfolding/minerva_paper_anc/README 715fd56e, was already bound only through the reviewed revision-pinned pair
#: (two_d_uncertainty.json at _REV_901F). It is now also bound unpinned, so excluding the pinned pairs no longer
#: loses it, and it leaves the cost set. No other row joins or leaves it. Delta: tunev1-integral/binding-delta.txt.
#: Re-measured 2026-12-09 with the ENSEMBLE §8 lateral re-dump table (.../ensemble-20261207/lateral-redump-20261209/
#: tables/latredump.json; PENDING the director's ruling at its PR:head): 24. Enumerated with and without that table: one
#: row joins the cost set, (nd-unfolding/s5p_input_dumps.py, 8ea98b26), the dumper at the producer commit c1cba7bf
#: reviewed above, which nothing binds unpinned; none leaves. Delta: lateral-redump-20261209/binding-delta.txt.
#: Re-measured 2026-12-19 with the e-witness fetch receipt (job 63462610, .../step4/e-witness/receipts/
#: fetch-20261219T060631Z; DIR-GO-EW-SUBMIT-FETCH-20261219): 38. Enumerated with and without its pre.json: 14 rows join
#: the cost set, exactly the 14 distinct (path, sha256) pairs of the 23 quads reviewed above (the reference deploys' code
#: at ce85acbe and 2741a8b0, which nothing binds unpinned); none leaves. Delta: fetch-20261219T060631Z/binding-delta.txt.
REVIEWED_NARROWING_COST = 38


def _live_receipts(m, root):
    import glob
    for f in (glob.glob(os.path.join(root, "docs/**/*.json"), recursive=True)
              + glob.glob(os.path.join(root, "nd-unfolding/**/*.json"), recursive=True)):
        try:
            doc = json.load(open(f))
        except (json.JSONDecodeError, OSError):
            continue
        if isinstance(doc, dict) and m.NEGATIVE_CONTROL_MARKER in doc:
            continue
        yield os.path.relpath(f, root), doc


def _revision_pinned_quads(m, root):
    """(receipt, path, revision, sha256) for every pair `collect` routes to `revision_pinned`.

    `collect` returns (path, sha256, receipt) and drops the revision, so the revision is read
    off the enclosing dict here; the count is cross-checked against `collect` so the two
    readings cannot silently diverge.
    """
    quads, via_collect = [], []

    def walk(obj, src):
        if isinstance(obj, dict):
            rev = obj.get("revision")
            if isinstance(rev, str):
                sink = []
                m.collect({k: v for k, v in obj.items()
                           if not isinstance(v, (dict, list))}, src, [], [], sink)
                quads.extend((src, p, rev, s) for p, s, _ in sink)
            for v in obj.values():
                walk(v, src)
        elif isinstance(obj, list):
            for v in obj:
                walk(v, src)

    for src, doc in _live_receipts(m, root):
        walk(doc, src)
        m.collect(doc, src, [], [], via_collect)
    assert len(quads) == len(via_collect), (
        f"revision reader saw {len(quads)} pinned pairs, collect() routed {len(via_collect)}")
    return quads


def test_the_narrowing_costs_only_the_reviewed_bindings():
    """Measured, not argued: excluding revision-pinned pairs costs exactly the reviewed set.

    The justification for narrowing a shared gate's collector is that no coverage is lost
    silently. The tree held zero revision-pinned pairs when the narrowing landed; it now holds
    the reviewed set above. A new pinned pair, or a change in what excluding them costs, fails
    here so the delta is reviewed rather than absorbed.
    """
    m = _verifier_module()
    root = _REPO
    quads = _revision_pinned_quads(m, root)
    unreviewed = sorted(set(quads) - REVIEWED_REVISION_PINNED)
    vanished = sorted(REVIEWED_REVISION_PINNED - set(quads))
    assert not unreviewed, (
        "revision-pinned pairs not yet reviewed (verify each at its revision, then add it to "
        f"REVIEWED_REVISION_PINNED): {unreviewed}")
    assert not vanished, f"reviewed revision-pinned pairs no longer in the tree: {vanished}"

    plain, pinned = [], []
    for src, doc in _live_receipts(m, root):
        m.collect(doc, src, plain, [], pinned)
    tracked = m.tracked_paths(root, candidates=m.receipt_candidates(plain + pinned, root))   # exact: D02 scope
    with_pins, _ = m.receipt_inventory(plain + pinned, root, tracked)
    without, _ = m.receipt_inventory(plain, root, tracked)
    assert len(with_pins) - len(without) == REVIEWED_NARROWING_COST, (
        f"excluding revision-pinned pairs now costs {len(with_pins) - len(without)} tracked "
        f"binding(s), reviewed at {REVIEWED_NARROWING_COST}; review that delta rather than "
        f"updating the constant")


def test_every_revision_pinned_pair_verifies_at_its_revision():
    """The check the narrowing moved these pairs TO: the digest of `git show <rev>:<path>`.

    Excluding a pair from the worktree comparison is only safe if something still compares it
    against the object it names. Fails closed if the revision is unreachable.
    """
    import hashlib
    m = _verifier_module()
    quads = _revision_pinned_quads(m, _REPO)
    assert quads, "no revision-pinned pairs found -- the reviewed set says there are 12"
    bad = []
    for src, path, rev, sha in quads:
        r = subprocess.run(["git", "-C", _REPO, "show", f"{rev}:{path}"], capture_output=True)
        if r.returncode != 0:
            bad.append((src, path, rev, "UNREADABLE: " + r.stderr.decode(errors="replace").strip()))
        elif hashlib.sha256(r.stdout).hexdigest() != sha:
            bad.append((src, path, rev, "MISMATCH"))
    assert not bad, f"revision-pinned pairs that do not verify at their revision: {bad}"


# --- AUDIT-FINDINGS-20260731 J11-J14: shell and python pins, exact exemptions -----------------

_HEX_A, _HEX_B = "a" * 64, "b" * 64


def test_a_shell_path_assignment_with_a_trailing_comment_is_collected():
    """J12. `_VAR_DEF` anchored on `\\s*$`, so `X="p"   # note` never parsed and its pin was lost."""
    m = _verifier_module()
    text = ('EXPECTED_V_SHA="%s"\n'
            'V="${REPO}/nd-unfolding/pet/v.py"       # authored by Agent B (do not edit)\n'
            'REPO="/r"\n'
            'g=$(sha_of "$V"); [[ "$g" == "$EXPECTED_V_SHA" ]] || die "drift"\n' % _HEX_A)
    out, unwalked = [], []
    m.collect_shell(text, "fixture.sh", out, unwalked)
    assert out == [("/r/nd-unfolding/pet/v.py", _HEX_A, "fixture.sh")]
    assert unwalked == []


def test_a_defined_shell_pin_no_line_pairs_is_reported_unwalked():
    """J12's independent side: the definition count, not the collector's own pairing count."""
    m = _verifier_module()
    text = ('EXPECTED_V_SHA="%s"\nV="/r/v.py"\n'
            'gs="$(sha_of "$V")"\n[[ "$gs" == "$EXPECTED_V_SHA" ]] || die x\n' % _HEX_A)
    out, unwalked = [], []
    m.collect_shell(text, "fixture.sh", out, unwalked)
    assert out == [] and unwalked == [("fixture.sh", "EXPECTED_V_SHA")]


def test_a_python_pin_compared_to_a_file_digest_is_walked():
    """J14. Direct, reversed, `!=`, and one-hop-through-a-local forms all pair; a pin compared
    only against a receipt field names no file and is reported unwalked, never guessed."""
    m = _verifier_module()
    text = ('import os\n'
            'P1 = "%s"\nP2 = "%s"\nP3 = "%s"\nP4 = "%s"\nFIELD_ONLY = "%s"\n'
            'def main(repo, rec):\n'
            '    ok = sha256(repo / "nd-unfolding/pet/a.py") == P1\n'
            '    ok &= P2 == _sha256_file(os.path.join(repo, "docs/b.sh"))\n'
            '    if sha_of("lib/c.py") != P3: raise SystemExit(1)\n'
            '    d = sha256(repo / "2d-unfolding/d.py")\n'
            '    if d != P4: raise SystemExit(1)\n'
            '    return rec.get("sha256") == FIELD_ONLY\n'
            % ("1" * 64, "2" * 64, "3" * 64, "4" * 64, "5" * 64))
    out, unwalked = [], []
    m.collect_python(text, "fixture.py", out, unwalked)
    assert sorted(out) == sorted([
        ("nd-unfolding/pet/a.py", "1" * 64, "fixture.py"),
        ("docs/b.sh", "2" * 64, "fixture.py"),
        ("lib/c.py", "3" * 64, "fixture.py"),
        ("2d-unfolding/d.py", "4" * 64, "fixture.py"),
    ])
    assert unwalked == [("fixture.py", "FIELD_ONLY")]


def test_the_live_python_pins_are_walked_and_point_at_tracked_files():
    """J14 on the real tree: `validate_g2_gate1_pairs.py` is the one module using the idiom."""
    m = _verifier_module()
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = []
    for f in m.py_files(root):
        m.collect_python(open(f).read(), os.path.relpath(f, root), out)
    resolved = {os.path.relpath(m.localize(p, root), root)
                for p, _s, _src in out if m.localize(p, root)}
    tracked = m.tracked_paths(root, candidates=resolved)     # asked exactly: no whole-index listing (D02 scope)
    assert "nd-unfolding/pet/validate_g2_fullevent_domain.py" in resolved
    assert len(resolved & tracked) >= m.PY_PIN_FLOOR


def test_the_premerge_gate_pins_the_validators_it_executes():
    """J13. `merge_g2_gate1_mefhc.sh` runs `validate_g2_gate1_pairs.py`; it must freeze it."""
    m = _verifier_module()
    rel = "nd-unfolding/pet/merge_g2_gate1_mefhc.sh"
    out = []
    m.collect_shell(open(os.path.join(_REPO, rel)).read(), rel, out)
    targets = {p.rsplit("/", 1)[-1] for p, _s, _src in out}
    assert {"validate_g2_gate1_pairs.py", "validate_g2_fullevent_domain.py"} <= targets


def _run_main_with(monkeypatch, capsys, **overrides):
    m = _verifier_module()
    for k, v in overrides.items():
        monkeypatch.setattr(m, k, v)
    monkeypatch.setattr(sys, "argv", ["verify_hash_bindings.py", "--root", _REPO])
    rc = m.main()
    return rc, capsys.readouterr().out


def test_a_stale_exemption_fails_the_run(monkeypatch, capsys):
    """J11. An expected-red entry that no longer drifts is a dead waiver, and must be loud."""
    m = _verifier_module()
    extra = ("docs/orchestration/verify_hash_bindings.py", "some-receipt.json", "0" * 64)
    rc, out = _run_main_with(monkeypatch, capsys,
                             KNOWN_PREEXISTING=set(m.KNOWN_PREEXISTING) | {extra})
    assert rc == 1 and "STALE EXEMPTION docs/orchestration/verify_hash_bindings.py" in out


def test_an_exemption_is_source_qualified(monkeypatch, capsys):
    """J11 / DECISION-20260804 D3: dropping the declared entry turns its drift red again."""
    rc, out = _run_main_with(monkeypatch, capsys, KNOWN_PREEXISTING=set())
    assert rc == 1 and "MISMATCH nd-unfolding/pet/sbatch_dump_g2_mefhc.sh" in out


def test_an_undeclared_unwalked_shell_pin_fails_the_run(monkeypatch, capsys):
    """J12. Removing one declaration makes that pin a NEW unwalked pin, and the run goes red."""
    m = _verifier_module()
    victim = sorted(m.SHELL_UNWALKED_PINS)[0]
    rc, out = _run_main_with(monkeypatch, capsys,
                             SHELL_UNWALKED_PINS=set(m.SHELL_UNWALKED_PINS) - {victim})
    assert rc == 1 and f"UNWALKED SHELL PIN {victim[1]} in {victim[0]}" in out


def test_a_declared_unwalked_pin_that_is_gone_fails_the_run(monkeypatch, capsys):
    m = _verifier_module()
    rc, out = _run_main_with(
        monkeypatch, capsys,
        SHELL_UNWALKED_PINS=set(m.SHELL_UNWALKED_PINS) | {("nope.sh", "EXPECTED_NOPE_SHA")})
    assert rc == 1 and "DECLARED-UNWALKED SHELL PIN EXPECTED_NOPE_SHA in nope.sh" in out


def test_backfill_enumerator_shares_the_verifiers_var_def():
    """J12 follow-up: `lib/enumerate_backfill_families.py` kept its own copy of the old regex, with
    the trailing-comment defect. It must now USE the verifier's single definition."""
    m = _verifier_module()
    path = os.path.join(_REPO, "lib", "enumerate_backfill_families.py")
    spec = importlib.util.spec_from_file_location("ebf_under_test", path)
    ebf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ebf)
    assert ebf._VAR_DEF.pattern == m._VAR_DEF.pattern
    text = 'OUT="/r/x.root"   # annotated\n'
    assert dict(ebf._VAR_DEF.findall(text)) == {"OUT": "/r/x.root"}
    assert "_VAR_DEF = re.compile" not in open(path).read(), "a second definition came back"
