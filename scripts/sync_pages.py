#!/usr/bin/env python3
"""Discover GitHub Pages sites and refresh sites.json and sitemap.xml."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "sites.config.json"
SITES_PATH = ROOT / "sites.json"
SITEMAP_PATH = ROOT / "sitemap.xml"
API_ROOT = "https://api.github.com"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", SITEMAP_NS)


def github_json(path: str, token: str) -> Any:
    url = path if path.startswith("https://") else API_ROOT + path
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "timreOS-pages-indexer",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.load(response)


def fetch_account_repositories(account: dict[str, str], token: str) -> list[dict[str, Any]]:
    login = account["login"]
    account_type = account["type"]
    endpoint = f"/orgs/{login}/repos" if account_type == "org" else f"/users/{login}/repos"
    repositories: list[dict[str, Any]] = []
    page = 1

    while True:
        repo_type = "public" if account_type == "org" else "owner"
        query = urllib.parse.urlencode({"per_page": 100, "page": page, "type": repo_type, "sort": "updated"})
        batch = github_json(f"{endpoint}?{query}", token)
        if not isinstance(batch, list) or not batch:
            break
        repositories.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    return repositories


def normalize_url(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    if not re.match(r"^https?://", value, re.IGNORECASE):
        value = "https://" + value
    parsed = urllib.parse.urlsplit(value)
    hostname = (parsed.hostname or "").lower()
    if not hostname:
        return ""
    path = parsed.path or "/"
    if not path.endswith("/") and not Path(path).suffix:
        path += "/"
    return urllib.parse.urlunsplit(("https", hostname, path, "", ""))


def safe_description(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "")).strip()


def collect_sites(config: dict[str, Any], token: str) -> list[dict[str, Any]]:
    repos_by_full_name: dict[str, dict[str, Any]] = {}
    sites_by_url: dict[str, dict[str, Any]] = {}

    for account in config.get("accounts", []):
        repos = fetch_account_repositories(account, token)
        for repo in repos:
            full_name = repo.get("full_name")
            if not full_name:
                continue
            repos_by_full_name[full_name.lower()] = repo

            # The Pages endpoint is the source of truth. A 404 means Pages is
            # not configured or is not visible to the workflow token.
            try:
                pages = github_json(f"/repos/{full_name}/pages", token)
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    continue
                raise

            page_url = normalize_url(pages.get("cname") or pages.get("html_url") or "")
            if not page_url:
                continue

            sites_by_url[page_url] = make_site(repo, page_url, pages)

    # Keep explicitly configured custom domains and older project Pages URLs
    # visible even before the first successful Pages API discovery run.
    for manual in config.get("manual_sites", []):
        url = normalize_url(manual.get("url", ""))
        if not url:
            continue
        repo_name = manual.get("repo", "")
        repo = repos_by_full_name.get(repo_name.lower()) if repo_name else None
        existing = sites_by_url.get(url, {})
        merged = dict(existing)
        merged.update({key: value for key, value in manual.items() if value not in (None, "")})
        merged["url"] = url
        if repo:
            discovered = make_site(repo, url, {})
            merged.update(discovered)
            # Keep curated copy when a repository description is blank.
            if not discovered.get("description") and manual.get("description"):
                merged["description"] = manual["description"]
            # A curated title is more useful than a repository's raw name.
            if manual.get("name"):
                merged["name"] = manual["name"]
        merged.setdefault("repo_url", f"https://github.com/{repo_name}" if repo_name else "")
        merged.setdefault("stars", None)
        merged.setdefault("forks", None)
        merged["description"] = safe_description(merged.get("description", ""))
        sites_by_url[url] = merged

    sites = list(sites_by_url.values())
    sites.sort(key=lambda site: (site.get("name") or site.get("url", "")).casefold())
    return sites


def make_site(repo: dict[str, Any], url: str, pages: dict[str, Any]) -> dict[str, Any]:
    full_name = repo.get("full_name", "")
    return {
        "name": repo.get("name") or full_name,
        "url": url,
        "repo": full_name,
        "repo_url": repo.get("html_url") or f"https://github.com/{full_name}",
        "description": safe_description(repo.get("description", "")),
        "stars": repo.get("stargazers_count"),
        "forks": repo.get("forks_count"),
        "owner": (repo.get("owner") or {}).get("login", ""),
        "pages_status": pages.get("status", "unknown"),
    }


def write_sites(sites: list[dict[str, Any]]) -> None:
    data = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "GitHub Pages API and sites.config.json",
        "sites": sites,
    }
    SITES_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_sitemap(sites: list[dict[str, Any]]) -> None:
    urlset = ET.Element(f"{{{SITEMAP_NS}}}urlset")
    for site in sites:
        description = safe_description(site.get("description", ""))
        repo = site.get("repo", "")
        stars = site.get("stars")
        comment = f"repo: {repo}; stars: {stars if stars is not None else 'not synced'}; description: {description}"
        # XML comments cannot contain '--' or end in '-'.
        comment = comment.replace("--", "- -").rstrip("-")
        urlset.append(ET.Comment(comment[:1500]))
        url_node = ET.SubElement(urlset, f"{{{SITEMAP_NS}}}url")
        ET.SubElement(url_node, f"{{{SITEMAP_NS}}}loc").text = site["url"]

    xml = ET.tostring(urlset, encoding="unicode", xml_declaration=False)
    SITEMAP_PATH.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + xml + "\n", encoding="utf-8")


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"Missing configuration: {CONFIG_PATH}", file=sys.stderr)
        return 1

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
    sites = collect_sites(config, token)
    write_sites(sites)
    write_sitemap(sites)
    print(f"Wrote {len(sites)} sites to sites.json and sitemap.xml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
