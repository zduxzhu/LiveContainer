#!/usr/bin/env python3
"""Refresh the LiveContainer + SideStore Nightly source from upstream metadata."""
import json
import os
import tempfile
import urllib.request
from pathlib import Path

REPO = "LiveContainer/LiveContainer"
TAG = "nightly"
TARGET = Path("apps_nightly_ss_lc.json")
API = f"https://api.github.com/repos/{REPO}/releases/tags/{TAG}"

def get_json(url):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "zduxzhu-livecontainer-nightly-source-updater",
        },
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.load(response)

def main():
    template = json.loads(TARGET.read_text(encoding="utf-8"))
    release = get_json(API)
    assets = {asset["name"]: asset for asset in release.get("assets", [])}

    ipa = assets.get("LiveContainer+SideStore.ipa")
    source_asset = assets.get("apps_nightly.json")
    if not ipa or not source_asset:
        raise RuntimeError("Upstream nightly release is missing the combined IPA or apps_nightly.json asset.")

    upstream_source = get_json(source_asset["browser_download_url"])
    if not upstream_source.get("apps"):
        raise RuntimeError("Upstream apps_nightly.json contains no app entries.")

    upstream_app = upstream_source["apps"][0]
    version = upstream_app.get("version")
    if not version:
        raise RuntimeError("Upstream nightly metadata does not contain an app version.")

    app = template["apps"][0]
    # Take app identity, permissions and display metadata from the official nightly source.
    for key in (
        "beta", "name", "bundleIdentifier", "developerName", "subtitle",
        "localizedDescription", "iconURL", "tintColor", "category",
        "screenshotURLs", "appPermissions",
    ):
        if key in upstream_app:
            app[key] = upstream_app[key]

    published_at = release.get("published_at") or upstream_app.get("versionDate")
    description = upstream_app.get("versionDescription") or release.get("body", "")
    download_url = ipa["browser_download_url"]
    size = ipa["size"]

    app.update({
        "version": version,
        "versionDate": published_at,
        "versionDescription": description,
        "downloadURL": download_url,
        "size": size,
        "versions": [{
            "version": version,
            "date": published_at,
            "localizedDescription": description,
            "downloadURL": download_url,
            "size": size,
        }],
        "releaseChannels": [{
            "track": "nightly",
            "releases": [{
                "version": version,
                "date": published_at,
                "localizedDescription": description,
                "downloadURL": download_url,
                "size": size,
            }],
        }],
    })

    template["name"] = "LiveContainer + SideStore (Nightly)"
    template["identifier"] = "com.livecontainer.source.nightly"
    template["subtitle"] = "Automatically updated from the official LiveContainer Nightly release."
    template["description"] = (
        "LiveContainer + SideStore Nightly source. Metadata and the combined IPA "
        "download are refreshed automatically from the official upstream Nightly release."
    )
    template["news"] = []

    rendered = json.dumps(template, ensure_ascii=False, indent=2) + "\n"
    # Validate the exact output before replacing the tracked file.
    json.loads(rendered)
    TARGET.write_text(rendered, encoding="utf-8")
    print(f"Updated {TARGET}: version={version}, published_at={published_at}, "
          f"IPA size={size}, release_id={release.get('id')}")

if __name__ == "__main__":
    main()
