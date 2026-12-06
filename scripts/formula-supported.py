#!/usr/bin/env python3
"""Decide whether a Homebrew formula can be installed on this runner.

Used by .github/workflows/test.yml so CI skips formulas whose declared OS,
architecture, macOS, or Linux glibc requirements the runner cannot satisfy,
instead of failing at `brew install`.

Prefers `brew info --json=v2` when Homebrew can load the formula, because
that is the same requirement brew itself enforces for macOS and arch.
Falls back to parsing the formula file so the check can be run and tested
without Homebrew. Platform `url` blocks and `# linux_glibc` comments are
always read from the formula file, because brew info does not describe
them.

Exit codes:
  0  formula is supported on this runner
  2  formula should be skipped (a SKIP notice is printed to stdout)
  1  usage or parse error
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from typing import Iterable, Optional


# Homebrew macOS marketing-name symbols and their numeric versions, from
# Library/Homebrew/macos_version.rb RELEASES (Homebrew 7, 2026). Keep this
# table in step when Homebrew adds a new macOS name; an unknown symbol is
# an error, not a silent skip or install.
MACOS_RELEASES = {
    "golden_gate": "27",
    "tahoe": "26",
    "sequoia": "15",
    "sonoma": "14",
    "ventura": "13",
    "monterey": "12",
    "big_sur": "11",
    "catalina": "10.15",
    "mojave": "10.14",
    "high_sierra": "10.13",
    "sierra": "10.12",
    "el_capitan": "10.11",
}

# Inverse map for SKIP messages, e.g. 27 -> Golden Gate.
MACOS_NAMES = {version: symbol.replace("_", " ").title() for symbol, version in MACOS_RELEASES.items()}


class CheckError(Exception):
    """Unrecoverable parse or usage failure (exit 1)."""


def parse_version(text: str) -> tuple[int, ...]:
    parts = text.split(".")
    if not parts or any(not part.isdigit() for part in parts):
        raise CheckError(f"invalid version {text!r}")
    return tuple(int(part) for part in parts)


def version_at_least(have: str, need: str) -> bool:
    have_parts = parse_version(have)
    need_parts = parse_version(need)
    width = max(len(have_parts), len(need_parts))
    have_parts = have_parts + (0,) * (width - len(have_parts))
    need_parts = need_parts + (0,) * (width - len(need_parts))
    return have_parts >= need_parts


def macos_symbol_version(symbol: str) -> str:
    try:
        return MACOS_RELEASES[symbol]
    except KeyError as exc:
        raise CheckError(
            f"unknown macOS symbol :{symbol}; update MACOS_RELEASES in "
            "scripts/formula-supported.py to match Homebrew's RELEASES table"
        ) from exc


def normalize_arch(arch: str) -> str:
    aliases = {
        "aarch64": "arm64",
        "arm64": "arm64",
        "amd64": "x86_64",
        "x86_64": "x86_64",
        "x64": "x86_64",
        "intel": "x86_64",
        "arm": "arm64",
    }
    key = arch.strip().lower()
    if key not in aliases:
        return key
    return aliases[key]


def formula_name(path: str) -> str:
    base = os.path.basename(path)
    if base.endswith(".rb"):
        return base[:-3]
    return base


def macos_label(version: str) -> str:
    # "27" and "27.0" should both show as Golden Gate when that is the
    # marketing name for the major version.
    major = version.split(".")[0]
    for candidate in (version, major):
        if candidate in MACOS_NAMES:
            return f"macOS {version} ({MACOS_NAMES[candidate]})"
    return f"macOS {version}"


def _uncommented_lines(text: str) -> Iterable[str]:
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        yield stripped.split("#", 1)[0].strip()


# depends_on macos: :sequoia
# depends_on macos: ">= :sequoia"
# depends_on macos: ">= 13.3"
# depends_on macos: "12.3"
MACOS_SYMBOL_RE = re.compile(r'^depends_on\s+macos:\s*:([A-Za-z_][A-Za-z0-9_]*)$')
MACOS_SYMBOL_STR_RE = re.compile(
    r'^depends_on\s+macos:\s*["\']>=?\s*:([A-Za-z_][A-Za-z0-9_]*)["\']$'
)
MACOS_VERSION_RE = re.compile(
    r'^depends_on\s+macos:\s*["\'](?:>=\s*)?([0-9]+(?:\.[0-9]+)*)["\']$'
)
ARCH_SINGLE_RE = re.compile(r'^depends_on\s+arch:\s*:([A-Za-z0-9_]+)$')
ARCH_LIST_RE = re.compile(r'^depends_on\s+arch:\s*\[([^\]]+)\]$')
ARCH_ITEM_RE = re.compile(r':([A-Za-z0-9_]+)|["\']([A-Za-z0-9_]+)["\']')
PLATFORM_DO_RE = re.compile(r'^(on_macos|on_linux|on_arm|on_intel)\s+do$')
URL_RE = re.compile(r'^url\s+')
LINUX_GLIBC_RE = re.compile(r'linux_glibc:?\s*([0-9]+(?:\.[0-9]+)*)')


def _raise_macos_or_arch(line: str, macos: Optional[str], archs: list[str]) -> tuple[Optional[str], list[str], bool]:
    m = MACOS_SYMBOL_RE.match(line) or MACOS_SYMBOL_STR_RE.match(line)
    if m:
        ver = macos_symbol_version(m.group(1))
        macos = ver if macos is None else (macos if version_at_least(macos, ver) else ver)
        return macos, archs, True
    m = MACOS_VERSION_RE.match(line)
    if m:
        ver = m.group(1)
        macos = ver if macos is None else (macos if version_at_least(macos, ver) else ver)
        return macos, archs, True
    m = ARCH_SINGLE_RE.match(line)
    if m:
        archs.append(normalize_arch(m.group(1)))
        return macos, archs, True
    m = ARCH_LIST_RE.match(line)
    if m:
        found = [normalize_arch(a or b) for a, b in ARCH_ITEM_RE.findall(m.group(1))]
        if not found:
            raise CheckError(f"could not parse arch list: {line}")
        archs.extend(found)
        return macos, archs, True
    return macos, archs, False


def _unique(archs: list[str]) -> list[str]:
    seen = set()
    unique_archs = []
    for arch in archs:
        if arch not in seen:
            seen.add(arch)
            unique_archs.append(arch)
    return unique_archs


def iter_scoped_lines(text: str):
    """Yield (os_ctx, arch_ctx, code, raw_line) using indentation of on_* do blocks."""
    stack: list[tuple[int, str, str]] = []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        indent = len(raw) - len(raw.lstrip())
        while stack and indent <= stack[-1][0]:
            stack.pop()
        code = raw.strip().split("#", 1)[0].strip()
        m = PLATFORM_DO_RE.match(code)
        if m:
            key = m.group(1)
            if key in ("on_macos", "on_linux"):
                stack.append((indent, "os", "macos" if key == "on_macos" else "linux"))
            else:
                stack.append((indent, "arch", "arm64" if key == "on_arm" else "x86_64"))
            os_ctx = next((v for _, k, v in reversed(stack) if k == "os"), None)
            arch_ctx = next((v for _, k, v in reversed(stack) if k == "arch"), None)
            yield os_ctx, arch_ctx, code, raw
            continue
        os_ctx = next((v for _, k, v in reversed(stack) if k == "os"), None)
        arch_ctx = next((v for _, k, v in reversed(stack) if k == "arch"), None)
        yield os_ctx, arch_ctx, code, raw


def parse_formula_file(path: str) -> dict:
    """Read urls, glibc, and scoped depends_on from a formula file."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError as exc:
        raise CheckError(f"cannot read {path}: {exc}") from exc

    urls: set[tuple[str, Optional[str]]] = set()
    top_level_url = False
    linux_glibc: dict[Optional[str], str] = {}
    macos: Optional[str] = None
    archs: list[str] = []
    macos_by_os: dict[str, Optional[str]] = {"macos": None, "linux": None}
    archs_by_os: dict[str, list[str]] = {"macos": [], "linux": []}

    for os_ctx, arch_ctx, code, raw in iter_scoped_lines(text):
        m = LINUX_GLIBC_RE.search(raw)
        if m:
            linux_glibc[arch_ctx] = m.group(1)
        if not code:
            continue
        if URL_RE.match(code):
            if os_ctx is None:
                top_level_url = True
            else:
                urls.add((os_ctx, arch_ctx))
            continue
        target_macos = macos if os_ctx is None else macos_by_os[os_ctx]
        target_archs = archs if os_ctx is None else archs_by_os[os_ctx]
        new_macos, new_archs, matched = _raise_macos_or_arch(code, target_macos, target_archs)
        if not matched:
            continue
        if os_ctx is None:
            macos, archs = new_macos, new_archs
        else:
            macos_by_os[os_ctx] = new_macos
            archs_by_os[os_ctx] = new_archs

    return {
        "macos": macos,
        "archs": _unique(archs),
        "macos_by_os": macos_by_os,
        "archs_by_os": {k: _unique(v) for k, v in archs_by_os.items()},
        "urls": urls,
        "top_level_url": top_level_url,
        "linux_glibc": linux_glibc,
    }


def requirements_from_formula_file(path: str) -> tuple[Optional[str], list[str]]:
    """Return (minimum macOS version or None, allowed archs; empty means any).

    Combines top-level and macOS-scoped requirements so existing macOS CI
    checks keep working when depends_on lives inside `on_macos do`.
    """
    info = parse_formula_file(path)
    macos = info["macos"]
    scoped = info["macos_by_os"]["macos"]
    if scoped is not None:
        macos = scoped if macos is None else (macos if version_at_least(macos, scoped) else scoped)
    archs = list(info["archs"])
    archs.extend(info["archs_by_os"]["macos"])
    return macos, _unique(archs)


def requirements_from_brew(path: str) -> tuple[Optional[str], list[str]]:
    proc = subprocess.run(
        ["brew", "info", "--json=v2", "--formula", path],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise CheckError(
            f"brew info --json=v2 failed for {path}: {proc.stderr.strip() or proc.stdout.strip() or proc.returncode}"
        )
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise CheckError(f"brew info --json=v2 for {path} was not JSON: {exc}") from exc

    formulae = data.get("formulae") or []
    if not formulae:
        raise CheckError(f"brew info --json=v2 for {path} listed no formulae")

    macos: Optional[str] = None
    archs: list[str] = []
    for formula in formulae:
        for req in formula.get("requirements") or []:
            name = req.get("name")
            version = req.get("version")
            if name == "macos" and version:
                ver = str(version)
                macos = ver if macos is None else (macos if version_at_least(macos, ver) else ver)
            elif name == "arch" and version:
                archs.append(normalize_arch(str(version)))
    return macos, _unique(archs)


def load_requirements(path: str, source: str) -> tuple[Optional[str], list[str], str]:
    if source not in {"auto", "brew", "file"}:
        raise CheckError(f"unknown source {source!r}")
    if source == "file":
        macos, archs = requirements_from_formula_file(path)
        return macos, archs, "file"
    if source == "brew" or shutil.which("brew"):
        try:
            macos, archs = requirements_from_brew(path)
            return macos, archs, "brew"
        except CheckError:
            if source == "brew":
                raise
    macos, archs = requirements_from_formula_file(path)
    return macos, archs, "file"


def platform_has_archive(info: dict, runner_os: str, runner_arch: str) -> bool:
    if info["top_level_url"] and not info["urls"]:
        return True
    if info["top_level_url"] and info["urls"]:
        # Source url plus optional on_* blocks still installs everywhere
        # the on_* blocks do not restrict a binary.
        if (runner_os, runner_arch) in info["urls"] or (runner_os, None) in info["urls"]:
            return True
        if runner_os not in {os_name for os_name, _ in info["urls"]}:
            return True
        return False
    if not info["urls"]:
        # No url at all: treat as unrestricted (tests use stub formulas).
        return True
    return (runner_os, runner_arch) in info["urls"] or (runner_os, None) in info["urls"]


def detect_os(override: Optional[str]) -> str:
    if override:
        key = override.strip().lower()
        if key in {"macos", "darwin"}:
            return "macos"
        if key == "linux":
            return "linux"
        raise CheckError(f"unknown OS {override!r}; use macos or linux")
    proc = subprocess.run(["uname", "-s"], check=True, capture_output=True, text=True)
    sysname = proc.stdout.strip().lower()
    if sysname == "darwin":
        return "macos"
    if sysname == "linux":
        return "linux"
    raise CheckError(f"unsupported kernel {proc.stdout.strip()!r}; pass --os macos or --os linux")


def detect_macos(override: Optional[str]) -> str:
    if override:
        parse_version(override)
        return override
    try:
        proc = subprocess.run(
            ["sw_vers", "-productVersion"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        proc = None
    if proc is not None and proc.returncode == 0 and proc.stdout.strip():
        version = proc.stdout.strip()
        parse_version(version)
        return version
    raise CheckError(
        "cannot detect macOS version (sw_vers failed); pass --macos VERSION, "
        "for example --macos 15.0"
    )


def detect_arch(override: Optional[str]) -> str:
    if override:
        return normalize_arch(override)
    proc = subprocess.run(["uname", "-m"], check=True, capture_output=True, text=True)
    return normalize_arch(proc.stdout.strip())


def detect_glibc(override: Optional[str]) -> Optional[str]:
    if override:
        parse_version(override)
        return override
    try:
        proc = subprocess.run(
            ["ldd", "--version"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    match = re.search(r"GLIBC\s+([0-9]+(?:\.[0-9]+)+)", text, re.I)
    if match:
        return match.group(1)
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    match = re.search(r"([0-9]+(?:\.[0-9]+)+)\s*$", first)
    if match:
        return match.group(1)
    return None


def evaluate(
    path: str,
    runner_os: str,
    runner_macos: str,
    runner_arch: str,
    source: str,
    runner_glibc: Optional[str] = None,
) -> tuple[int, str]:
    if not os.path.isfile(path):
        raise CheckError(f"formula not found: {path}")
    info = parse_formula_file(path)
    name = formula_name(path)

    if not platform_has_archive(info, runner_os, runner_arch):
        return (
            2,
            f"SKIP {name}: no {runner_os} {runner_arch} archive in the formula",
        )

    if runner_os == "linux":
        archs = list(info["archs"])
        archs.extend(info["archs_by_os"]["linux"])
        archs = _unique(archs)
        if archs and runner_arch not in archs:
            allowed = ", ".join(archs)
            return (
                2,
                f"SKIP {name}: requires arch {allowed}; runner is {runner_arch}",
            )
        need = info["linux_glibc"].get(runner_arch, info["linux_glibc"].get(None))
        if need:
            have = runner_glibc if runner_glibc is not None else detect_glibc(None)
            if have is not None and not version_at_least(have, need):
                return (
                    2,
                    f"SKIP {name}: requires glibc {need} or later; runner is {have}",
                )
        return 0, ""

    macos, archs, _used = load_requirements(path, source)
    # File-scoped macOS depends_on apply even when brew info is used, if
    # brew flattened them already they will match.
    if archs and runner_arch not in archs:
        allowed = ", ".join(archs)
        return (
            2,
            f"SKIP {name}: requires arch {allowed}; runner is {runner_arch}",
        )
    if macos is not None and not version_at_least(runner_macos, macos):
        return (
            2,
            f"SKIP {name}: requires {macos_label(macos)} or later; runner is {runner_macos}",
        )
    return 0, ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check whether a Homebrew formula can be installed on this runner."
    )
    parser.add_argument("formula", help="path to a formula .rb file")
    parser.add_argument(
        "--os",
        dest="os_name",
        help="runner OS: macos or linux (default: uname -s)",
    )
    parser.add_argument(
        "--macos",
        help="runner macOS product version (default: sw_vers -productVersion)",
    )
    parser.add_argument(
        "--arch",
        help="runner architecture (default: uname -m; aarch64 is treated as arm64)",
    )
    parser.add_argument(
        "--glibc",
        help="runner glibc version on Linux (default: ldd --version)",
    )
    parser.add_argument(
        "--source",
        choices=("auto", "brew", "file"),
        default="auto",
        help="how to read requirements (default: brew info when available, else the formula file)",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        runner_os = detect_os(args.os_name)
        runner_arch = detect_arch(args.arch)
        if runner_os == "macos":
            runner_macos = detect_macos(args.macos)
        else:
            runner_macos = args.macos or ""
        runner_glibc = detect_glibc(args.glibc) if args.glibc else None
        if runner_os == "linux" and runner_glibc is None and args.glibc:
            runner_glibc = args.glibc
        status, message = evaluate(
            args.formula,
            runner_os,
            runner_macos,
            runner_arch,
            args.source,
            runner_glibc,
        )
    except CheckError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if message:
        print(message)
    return status


if __name__ == "__main__":
    sys.exit(main())
