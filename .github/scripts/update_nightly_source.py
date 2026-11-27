#!/usr/bin/env python3
"""Refresh a Nightly-only LiveContainer + SideStore source using official metadata."""
import json
import re
import urllib.request
from pathlib import Path

UPSTREAM = "https://raw.githubusercontent.com/LiveContainer/LiveContainer/main/.github/apps_ss_lc.json"
RELEASE_API = "https://api.github.com/repos/LiveContainer/LiveContainer/releases/tags/nightly"
NIGHTLY_METADATA = "https://github.com/LiveContainer/LiveContainer/releases/download/nightly/apps_nightly.json"
TARGET = Path("apps_nightly_ss_lc.json")
SOURCE_NAME = "LiveContainer + SideStore (Nightly)"
SOURCE_ID = "com.livecontainer.source.nightly"

def get_json(url):
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "zduxzhu-livecontainer-nightly-source-updater",
    })
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.load(response)

def main():
    # Use the official combined LiveContainer + SideStore source schema.
    template = get_json(UPSTREAM)
    release = get_json(RELEASE_API)
    nightly_metadata = get_json(NIGHTLY_METADATA)

    official_app = next(
        (item for item in template.get("apps", [])
         if item.get("bundleIdentifier") == "com.kdt.livecontainer"),
        None,
    )
    nightly_app = next(
        (item for item in nightly_metadata.get("apps", [])
         if item.get("bundleIdentifier") == "com.kdt.livecontainer"),
        None,
    )
    if official_app is None or nightly_app is None:
        raise RuntimeError("Could not find LiveContainer in official source metadata.")

    assets = {asset["name"]: asset for asset in release.get("assets", [])}
    ipa = assets.get("LiveContainer+SideStore.ipa")
    if ipa is None:
        raise RuntimeError("Nightly release is missing LiveContainer+SideStore.ipa.")

    # The nightly JSON supplies the app version only; never use its
    # non-combined app metadata as the SideStore source template.
    version = nightly_app.get("version")
    if not version:
        raise RuntimeError("Official Nightly metadata has no app version.")

    published_at = release.get("published_at") or nightly_app.get("versionDate")
    body = release.get("body") or ""
    commit_match = re.search(r"\\*\\*Commit:\\*\\* \\[([0-9a-f]{7,40})\\]", body)
    commit_sha = commit_match.group(1)[:7] if commit_match else ""
    message_match = re.search(r"\\*\\*Message:\\*\\* (.+)", body)
    commit_message = message_match.group(1).strip() if message_match else ""
    description = (
        f"Nightly build from [{commit_sha}](https://github.com/LiveContainer/LiveContainer/commit/{commit_sha}): "
        f"{commit_message}"
    ).strip() if commit_sha else (nightly_app.get("versionDescription") or body)

    entry = {
        "version": version,
        "date": published_at,
        "localizedDescription": description,
        "downloadURL": ipa["browser_download_url"],
        "size": ipa["size"],
    }

    app = json.loads(json.dumps(official_app))
    nightly_channel = next(
        (channel for channel in app.get("releaseChannels", [])
         if channel.get("track") == "nightly"),
        None,
    )
    if nightly_channel is None:
        raise RuntimeError("Official combined-source template has no nightly release channel.")

    app["name"] = "LiveContainer + SideStore (Nightly)"
    app.update({
        "version": version,
        "versionDate": published_at,
        "versionDescription": description,
        "downloadURL": ipa["browser_download_url"],
        "size": ipa["size"],
        "versions": [entry],
        # Keep exactly one channel so this source cannot offer stable releases.
        "releaseChannels": [{"track": "nightly", "releases": [entry]}],
    })

    template.update({
        "name": SOURCE_NAME,
        "identifier": SOURCE_ID,
        "website": "https://github.com/LiveContainer/LiveContainer",
        "subtitle": "Automatically updated from the official LiveContainer Nightly release.",
        "description": (
            "LiveContainer + SideStore Nightly source. Uses the official combined-app "
            "metadata and the latest combined Nightly IPA."
        ),
        "apps": [app],
        "news": [],
    })

    rendered = json.dumps(template, ensure_ascii=False, indent=2) + "\\n"
    json.loads(rendered)
    TARGET.write_text(rendered, encoding="utf-8")
    print(
        f"Updated {TARGET}: version={version}, published_at={published_at}, "
        f"IPA size={ipa['size']}, release_id={release.get('id')}"
    )

if __name__ == "__main__":
    main()
