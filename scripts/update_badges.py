#!/usr/bin/env python3
"""Update project language and star badges in README.md via the GitHub API."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

README_PATH = Path("README.md")

# Keep badge colors and icons aligned with the existing README style.
LANGUAGE_BADGES: dict[str, tuple[str, str | None, str]] = {
    "TypeScript": ("3178C6", "typescript", "white"),
    "JavaScript": ("F7DF1E", "javascript", "black"),
    "Python": ("3776AB", "python", "white"),
    "Go": ("00ADD8", "go", "white"),
    "Kotlin": ("7F52FF", "kotlin", "white"),
    "Dart": ("0175C2", "dart", "white"),
    "CSS": ("663399", "css", "white"),
    "Java": ("ED8B00", "openjdk", "white"),
    "Rust": ("000000", "rust", "white"),
    "C": ("A8B9CC", "c", "black"),
    "C++": ("00599C", "cplusplus", "white"),
    "C#": ("512BD4", None, "white"),
    "Swift": ("F05138", "swift", "white"),
    "Shell": ("4EAA25", "gnubash", "white"),
    "HTML": ("E34F26", "html5", "white"),
    "Vue": ("4FC08D", "vuedotjs", "white"),
    "Svelte": ("FF3E00", "svelte", "white"),
    "Ruby": ("CC342D", "ruby", "white"),
    "PHP": ("777BB4", "php", "white"),
    "Lua": ("2C2D72", "lua", "white"),
    "Dockerfile": ("2496ED", "docker", "white"),
    "SCSS": ("CC6699", "sass", "white"),
    "Markdown": ("000000", "markdown", "white"),
    "Zig": ("F7A41D", "zig", "black"),
    "Elixir": ("4B275F", "elixir", "white"),
    "Scala": ("DC322F", "scala", "white"),
    "PowerShell": ("5391FE", "powershell", "white"),
}

PROJECT_LINE_RE = re.compile(
    r"^(-\s+\*\*\[[^\]]+\]\(https://github\.com/([^/\s)]+)/([^/\s)#?]+?)(?:\.git)?/?\)\*\*.*)$"
)
TRAILING_STARS_RE = re.compile(
    r"\s+!\[Stars\]\(https://img\.shields\.io/badge/[^)]+\)\s*$"
)
TRAILING_BADGE_RE = re.compile(
    r"\s+!\[([^\]]+)\]\(https://img\.shields\.io/badge/[^)]+\)\s*$"
)


def encode_shields_segment(text: str) -> str:
    escaped = text.replace("-", "--").replace("_", "__")
    return urllib.parse.quote(escaped, safe="")


def build_language_badge(language: str) -> str:
    encoded = encode_shields_segment(language)
    if language in LANGUAGE_BADGES:
        color, logo, logo_color = LANGUAGE_BADGES[language]
        if logo:
            return (
                f"![{language}]"
                f"(https://img.shields.io/badge/{encoded}-{color}"
                f"?logo={logo}&logoColor={logo_color})"
            )
        return f"![{language}](https://img.shields.io/badge/{encoded}-{color})"
    return f"![{language}](https://img.shields.io/badge/{encoded}-555555)"


def build_stars_badge(stars: int) -> str:
    return f"![Stars](https://img.shields.io/badge/⭐-{stars}-yellow)"


def fetch_repo_info(owner: str, repo: str, token: str | None) -> tuple[str | None, int] | None:
    url = f"https://api.github.com/repos/{owner}/{repo}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "readme-badge-updater",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data.get("language"), int(data.get("stargazers_count", 0))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Warning: failed to fetch {owner}/{repo}: {exc}", file=sys.stderr)
        return None


def update_project_line(line: str, language: str | None, stars: int) -> str:
    line_ending = ""
    if line.endswith("\r\n"):
        line_ending = "\r\n"
        body = line[:-2]
    elif line.endswith("\n"):
        line_ending = "\n"
        body = line[:-1]
    else:
        body = line

    base = body.rstrip()

    stars_match = TRAILING_STARS_RE.search(base)
    if stars_match:
        base = base[: stars_match.start()]

    existing_lang_badge: str | None = None
    lang_match = TRAILING_BADGE_RE.search(base)
    if lang_match:
        existing_lang_badge = lang_match.group(0).strip()
        base = base[: lang_match.start()]

    badges: list[str] = []
    if language:
        badges.append(build_language_badge(language))
    elif existing_lang_badge:
        badges.append(existing_lang_badge)
    badges.append(build_stars_badge(stars))

    return f"{base} {' '.join(badges)}{line_ending}"


def main() -> int:
    if not README_PATH.exists():
        print(f"Error: {README_PATH} not found", file=sys.stderr)
        return 1

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    original = README_PATH.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)

    cache: dict[tuple[str, str], tuple[str | None, int] | None] = {}
    updated_lines: list[str] = []
    updated_count = 0

    for line in lines:
        stripped = line.rstrip("\r\n")
        match = PROJECT_LINE_RE.match(stripped)
        if not match:
            updated_lines.append(line)
            continue

        owner, repo = match.group(2), match.group(3)
        key = (owner.lower(), repo.lower())
        if key not in cache:
            cache[key] = fetch_repo_info(owner, repo, token)

        info = cache[key]
        if info is None:
            updated_lines.append(line)
            continue

        language, stars = info
        new_line = update_project_line(line, language, stars)
        if new_line != line:
            updated_count += 1
            print(f"Updated {owner}/{repo}: language={language}, stars={stars}")
        updated_lines.append(new_line)

    new_content = "".join(updated_lines)
    if new_content != original:
        README_PATH.write_text(new_content, encoding="utf-8")
        print(f"README.md updated ({updated_count} project(s) changed).")
    else:
        print("README.md is already up to date.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
