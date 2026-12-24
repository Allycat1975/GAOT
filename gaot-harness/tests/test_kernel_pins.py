#!/usr/bin/env python
"""Kernel integrity pins -- the kernel on disk is the kernel the pins describe.

The GAOT kernel lives outside this repository, at
``_warehouse/tools/gaot1/``. Until 2026-10-27 that directory was not under
version control, and the only record of the patched state was a rescue copy plus
sha256s quoted in commit messages. A restore from that copy would have silently
reverted the proven kernel -- eight authorised defect fixes -- and every
behavioural suite here would have gone on passing, because they test behaviour
that the older kernel also happened to satisfy on the paths they exercise.

This suite closes that hole. It reads ``KERNEL_PINS.json`` from the kernel root
and asserts the sha256 of each pinned file's current bytes matches. A reverted
file, a hand-edited file, a deleted file or a pin file with entries quietly
removed all turn this red.

Hermetic: filesystem reads and hashing only. Nothing here imports the kernel,
dispatches work, or writes to ``runs/``.

Note on bytes: the pins are over exact bytes. The kernel repo sets
``core.autocrlf=false`` and ``.gitattributes`` ``* -text`` for that reason; a
checkout that rewrote line endings would fail these pins, and should.
"""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
KERNEL_DIR = REPO_ROOT / "_warehouse" / "tools" / "gaot1"
PINS_PATH = KERNEL_DIR / "KERNEL_PINS.json"

# Every pin that must be present for the pin file to be meaningful. Without this,
# "make the gate green" is one dict-key deletion away: an empty or partial pin map
# would otherwise satisfy a naive loop over its own contents.
REQUIRED_PINS = ("runner.py", "inbox.py", "benchmark.py", "verify_run.py")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class KernelPinsPresent(unittest.TestCase):
    """The pin file exists, parses, and covers the files that matter."""

    def test_kernel_dir_exists(self) -> None:
        self.assertTrue(
            KERNEL_DIR.is_dir(),
            f"kernel directory not found at {KERNEL_DIR}; the harness cannot verify "
            "a kernel it cannot reach",
        )

    def test_pins_file_exists(self) -> None:
        self.assertTrue(
            PINS_PATH.is_file(),
            f"{PINS_PATH} is missing. The kernel is versioned at {KERNEL_DIR} "
            "(git, branch main); regenerate the pins from that checkout rather than "
            "deleting this check.",
        )

    def test_pins_file_is_a_non_empty_mapping(self) -> None:
        pins = json.loads(PINS_PATH.read_text(encoding="utf-8"))
        self.assertIsInstance(pins, dict, "KERNEL_PINS.json must be a {filename: sha256} object")
        self.assertTrue(pins, "KERNEL_PINS.json is empty -- it pins nothing and proves nothing")
        for name, digest in pins.items():
            self.assertIsInstance(name, str)
            self.assertIsInstance(digest, str)
            self.assertRegex(
                digest.lower(),
                r"^[0-9a-f]{64}$",
                f"{name}: pin is not a 64-character hex sha256 ({digest!r})",
            )

    def test_required_files_are_pinned(self) -> None:
        pins = json.loads(PINS_PATH.read_text(encoding="utf-8"))
        missing = [name for name in REQUIRED_PINS if name not in pins]
        self.assertFalse(
            missing,
            "KERNEL_PINS.json no longer pins: " + ", ".join(missing)
            + ". Removing a pin disables the check for that file -- if a file was "
            "genuinely retired, delete it and update REQUIRED_PINS in this test in "
            "the same commit, so the change is reviewable.",
        )


class KernelHashesMatch(unittest.TestCase):
    """Every pinned file's current bytes hash to its pin."""

    def test_every_pinned_file_matches_its_hash(self) -> None:
        pins = json.loads(PINS_PATH.read_text(encoding="utf-8"))
        mismatched: list[str] = []
        absent: list[str] = []

        for name, expected in sorted(pins.items()):
            target = KERNEL_DIR / name
            if not target.is_file():
                absent.append(name)
                continue
            actual = sha256_of(target)
            if actual.lower() != expected.lower():
                mismatched.append(
                    f"  {name}\n"
                    f"    pinned: {expected.lower()}\n"
                    f"    actual: {actual}"
                )

        problems: list[str] = []
        if absent:
            problems.append("pinned file(s) missing from disk: " + ", ".join(absent))
        if mismatched:
            problems.append(
                "kernel file(s) do not match KERNEL_PINS.json:\n" + "\n".join(mismatched)
                + "\n  This is what a silent revert looks like: the file on disk is not "
                "the kernel the pins describe. If the change was authorised, re-pin it in "
                "a commit that says why -- do not loosen this test."
            )
        self.assertFalse(problems, "\n".join(problems))

    def test_pins_describe_the_committed_kernel(self) -> None:
        """The pins must correspond to a real kernel state, not a scratch copy.

        If the kernel directory is a git checkout, the pinned hashes should match
        the working tree of a clean file. This does not shell out to git -- it is
        the same byte comparison as above, and exists to name the failure when the
        checkout is dirty at the pinned paths.
        """
        pins = json.loads(PINS_PATH.read_text(encoding="utf-8"))
        for name, expected in sorted(pins.items()):
            target = KERNEL_DIR / name
            if not target.is_file():
                continue
            self.assertEqual(
                sha256_of(target).lower(),
                expected.lower(),
                f"{name} differs from its pin",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
