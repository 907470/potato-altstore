import json
import urllib.request
import os
import re
import io
import glob
import zipfile
import plistlib

USERNAME = "907470"
REPO_NAME = "potato-altstore"

# Known fallback icons for apps that don't host an icon image directly in their repo
DEFAULT_ICONS = {
    "Prisim": "https://github.com/Alzaden.png",
    "Prisim (Old UI)": "https://github.com/Alzaden.png",
    "LiveContainer": "https://github.com/LiveContainer.png",
    "LiveContainer+SideStore": "https://github.com/LiveContainer.png",
    "MeloNX": "https://git.ryujinx.app/projects/MeloNX/raw/branch/master/assets/icon.png",
    "Manic EMU": "https://raw.githubusercontent.com/Manic-EMU/ManicEMU/main/Assets.xcassets/AppIcon.appiconset/1024.png",
    "ARMSX2": "https://raw.githubusercontent.com/ARMSX2/ARMSX2/main/assets/icon.png",
    "Gen1Recomp": "https://raw.githubusercontent.com/twitter/twemoji/master/assets/72x72/1f0cf.png",
    "Fallout 1 CE": "https://raw.githubusercontent.com/alexbatalov/fallout1-ce/main/res/fallout.ico",
    "Fallout 2 CE": "https://raw.githubusercontent.com/alexbatalov/fallout2-ce/main/res/fallout2.ico",
}

TARGET_REPOS = [
    # Fallout Community Editions
    ("https://api.github.com/repos/alexbatalov/fallout1-ce/releases", "Fallout 1 CE", "com.alexbatalov.fallout1ce", "https://api.github.com/repos/alexbatalov/fallout1-ce"),
    ("https://api.github.com/repos/alexbatalov/fallout2-ce/releases", "Fallout 2 CE", "com.alexbatalov.fallout2ce", "https://api.github.com/repos/alexbatalov/fallout2-ce"),
    
    # Chris Sotraidis' Pad Ports
    ("https://api.github.com/repos/chrissotraidis/sunpad/releases", "SunPad", "com.chrissotraidis.sunpad", "https://api.github.com/repos/chrissotraidis/sunpad"),
    ("https://api.github.com/repos/chrissotraidis/spaghettipad/releases", "SpaghettiPad", "com.chrissotraidis.spaghettipad", "https://api.github.com/repos/chrissotraidis/spaghettipad"),
    ("https://api.github.com/repos/chrissotraidis/ctrpad/releases", "CTRPad", "com.chrissotraidis.ctrpad", "https://api.github.com/repos/chrissotraidis/ctrpad"),
    ("https://api.github.com/repos/chrissotraidis/ballpad/releases", "BallPad", "com.chrissotraidis.ballpad", "https://api.github.com/repos/chrissotraidis/ballpad"),
    ("https://api.github.com/repos/chrissotraidis/annepad/releases", "AnnePad", "com.chrissotraidis.annepad", "https://api.github.com/repos/chrissotraidis/annepad"),
    ("https://api.github.com/repos/chrissotraidis/galaxypad/releases", "GalaxyPad", "com.chrissotraidis.galaxypad", "https://api.github.com/repos/chrissotraidis/galaxypad"),
    ("https://api.github.com/repos/chrissotraidis/paperpad/releases", "PaperPad", "com.chrissotraidis.paperpad", "https://api.github.com/repos/chrissotraidis/paperpad"),
    ("https://api.github.com/repos/chrissotraidis/meleepad/releases", "MeleePad", "com.chrissotraidis.meleepad", "https://api.github.com/repos/chrissotraidis/meleepad"),
    ("https://api.github.com/repos/chrissotraidis/harkinianpad/releases", "HarkinianPad", "com.chrissotraidis.harkinianpad", "https://api.github.com/repos/chrissotraidis/harkinianpad"),
    ("https://api.github.com/repos/chrissotraidis/kartpad/releases", "KartPad", "com.chrissotraidis.kartpad", "https://api.github.com/repos/chrissotraidis/kartpad"),
    ("https://api.github.com/repos/chrissotraidis/bellpad/releases", "BellPad", "com.chrissotraidis.bellpad", "https://api.github.com/repos/chrissotraidis/bellpad"),
    ("https://api.github.com/repos/chrissotraidis/bananapad/releases", "BananaPad", "com.chrissotraidis.bananapad", "https://api.github.com/repos/chrissotraidis/bananapad"),
    ("https://api.github.com/repos/chrissotraidis/bearbirdpad/releases", "BearBirdPad", "com.chrissotraidis.bearbirdpad", "https://api.github.com/repos/chrissotraidis/bearbirdpad"),
    ("https://api.github.com/repos/chrissotraidis/brawlerpad/releases", "BrawlerPad", "com.chrissotraidis.brawlerpad", "https://api.github.com/repos/chrissotraidis/brawlerpad"),
    
    # Emulators & Native Ports
    ("https://git.ryujinx.app/api/v1/repos/projects/MeloNX/releases", "MeloNX", "com.stossy11.MeloNX", "https://git.ryujinx.app/api/v1/repos/projects/MeloNX"),
]

def gh(repo):
    return f"https://api.github.com/repos/{repo}"

# More release-based apps: (repo, name, fallback bundle id, asset filename regex).
# Order matters: when two apps share a bundle id, the earlier one goes in apps.json.
VARIANT_REPOS = [
    ("Alzaden/PrisimBrowser", "Prisim", "com.alzaden.prisim", r"^Prisim(-v[\d.]+)?(-Liquid-Glass)?\.ipa$"),
    ("Alzaden/PrisimBrowser", "Prisim (Old UI)", "com.alzaden.prisim", r"Old-UI\.ipa$"),
    ("LiveContainer/LiveContainer", "LiveContainer", "com.kdt.livecontainer", r"^(LiveContainer|com\.kdt\.livecontainer[_\d.]*)\.ipa$"),
    ("LiveContainer/LiveContainer", "LiveContainer+SideStore", "com.kdt.livecontainer", r"^LiveContainer[+.]SideStore\.ipa$"),
]

# Published AltStore feeds, in priority order for bundle id clashes
UPSTREAM_SOURCES = [
    ("manic", "https://apps.manicemu.site/altstore"),
    ("armsx2", "https://ios.armsx2.net/apps.json"),
    ("gen1recomp", "https://github.com/bryanthaboi/gen1recomp/raw/refs/heads/main/mobile/ios/app-repo.json"),
    ("stikdebug", "https://stikdebug.xyz/index.json"),
    ("pokemmo", "https://pokemmo.com/altstore/"),
    ("fulldex", "https://fulldex.co.uk/altstore.json"),
    ("provenance", "https://provenance-emu.com/apps.json"),
    ("dvntm", "https://github.com/dvntm0/AltStore/raw/refs/heads/main/repo.json"),
    ("ytm", "https://raw.githubusercontent.com/mrdrvt99/Altstore-Repository/main/ytmusic.json"),
    ("epic", "https://raw.githubusercontent.com/ChuteSpyro/EpicGamesIPA/refs/heads/main/UnofficialEpicGamesIPASource.json"),
    ("sidestore", "https://community-apps.sidestore.io/sidecommunity.json"),
]

# YouTube Music tweaks all share one bundle id; this one wins the main source
PREFERRED_APPS = ["YTMACE"]

# Feed apps that also get older changelogs from their GitHub releases
RELEASE_HISTORY = {
    "com.aoshuang.manicemu": "Manic-EMU/ManicEMU",
    "com.theboisclub.gen1recompplusplus": "bryanthaboi/gen1recomp",
    "com.armsx2.ios": "ARMSX2/ARMSX2",
}

def fetch_json(url):
    headers = {'User-Agent': f'{REPO_NAME}/1.0 (+https://github.com/{USERNAME}/{REPO_NAME})'}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers['Authorization'] = f'Bearer {token}'

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req) as response:
        text = response.read().decode('utf-8-sig')
    try:
        return json.loads(text, strict=False)
    except json.JSONDecodeError:
        # Some hand-edited feeds leave a comma before a closing bracket
        return json.loads(re.sub(r",(\s*[\]}])", r"\1", text), strict=False)

def find_app_icon(base_name, repo_api_url, releases):
    # 1. Check override table first
    if base_name in DEFAULT_ICONS:
        return DEFAULT_ICONS[base_name]

    # 2. Check if an icon asset is attached directly to the latest release
    for rel in releases:
        assets = rel.get("assets", []) or []
        for asset in assets:
            name = str(asset.get("name") or "").lower()
            if any(ext in name for ext in [".png", ".jpg", ".jpeg"]) and "icon" in name:
                return asset.get("browser_download_url") or asset.get("download_url")

    # 3. Check GitHub/Forgejo Repository Details for Owner Avatar or Repo Assets
    try:
        repo_info = fetch_json(repo_api_url)
        if isinstance(repo_info, dict):
            # Check owner avatar as a clean fallback for pad ports
            owner = repo_info.get("owner", {}) or repo_info.get("repo", {}).get("owner", {})
            avatar_url = owner.get("avatar_url")
            if avatar_url:
                return avatar_url
    except Exception:
        pass

    # 4. Default fallback icon
    return "https://raw.githubusercontent.com/twitter/twemoji/master/assets/72x72/1f3ae.png"

def classify_channel(release):
    tag = str(release.get("tag_name") or "").lower()
    name = str(release.get("name") or "").lower()
    is_prerelease = bool(release.get("prerelease", False))

    if "nightly" in tag or "nightly" in name:
        return "Nightly"
    elif is_prerelease or "preview" in tag or "experimental" in tag:
        return "Pre-release"
    else:
        return "Stable"

def find_ipa_asset(release):
    if not isinstance(release, dict):
        return None, 0
    assets = release.get("assets", []) or []
    for asset in assets:
        if isinstance(asset, dict) and str(asset.get("name") or "").endswith(".ipa"):
            url = asset.get("browser_download_url") or asset.get("download_url")
            return url, asset.get("size", 0)
    return None, 0

def fetch_releases(api_url):
    releases = fetch_json(api_url + "?per_page=100")
    if not releases or not isinstance(releases, list):
        raise ValueError("No releases or empty payload returned from API.")
    return [r for r in releases if not r.get("draft")]

def release_version(release, ipa_url):
    """Version number from the tag, else from the file name, else the date."""
    for text in (str(release.get("tag_name") or ""), ipa_url.rsplit("/", 1)[-1]):
        match = re.search(r"\d+(\.\d+)+(-[0-9A-Za-z.]+)?", text.replace(".ipa", ""))
        if match:
            return match.group(0)
    return str(release.get("published_at") or "0")[:10].replace("-", ".")

class RemoteZip(io.RawIOBase):
    """Read a zip over HTTP range requests, so IPAs aren't downloaded whole."""
    def __init__(self, url):
        self.url, self.pos = url, 0
        with self._get("bytes=0-0") as r:
            self.size = int(r.headers["Content-Range"].split("/")[1])

    def _get(self, byte_range):
        req = urllib.request.Request(self.url, headers={"User-Agent": "Mozilla/5.0", "Range": byte_range})
        return urllib.request.urlopen(req, timeout=60)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + (0 if whence == 0 else self.pos if whence == 1 else self.size)
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size:
            return 0
        end = min(self.pos + len(buf), self.size) - 1
        with self._get(f"bytes={self.pos}-{end}") as r:
            data = r.read()
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)

def read_ipa_info(url):
    """Bundle id, version and build from the IPA's Info.plist."""
    try:
        with zipfile.ZipFile(io.BufferedReader(RemoteZip(url), 256 * 1024)) as ipa:
            path = next(n for n in ipa.namelist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n))
            info = plistlib.loads(ipa.read(path))
        return {
            "bundleIdentifier": info["CFBundleIdentifier"],
            "version": str(info.get("CFBundleShortVersionString") or ""),
            "buildVersion": str(info.get("CFBundleVersion") or ""),
        }
    except Exception as err:
        print(f"  Could not read Info.plist from {url}: {err}")
        return None

def release_versions(releases, pattern=None):
    channels = {"Stable": [], "Pre-release": [], "Nightly": []}
    for rel in releases:
        ipa_url, size = None, 0
        for asset in rel.get("assets") or []:
            name = str(asset.get("name") or "")
            if name.endswith(".ipa") and (not pattern or re.search(pattern, name)):
                ipa_url = asset.get("browser_download_url") or asset.get("download_url")
                size = asset.get("size", 0)
                break
        if not ipa_url:
            continue
        channels[classify_channel(rel)].append({
            "version": release_version(rel, ipa_url),
            "date": str(rel.get("published_at") or rel.get("created_at") or "2026-01-01"),
            "downloadURL": ipa_url,
            "size": size,
            # Full changelog, exactly as the developer wrote it
            "localizedDescription": str(rel.get("body") or "").strip() or "No changelog provided.",
        })
    return channels

def fix_date(value):
    return re.sub(r"^(\d{4})-(\d{1,2})-(\d{1,2})",
                  lambda m: f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}", str(value or ""))

def finish_app(app):
    """Copy the newest version's fields to the top level for older clients."""
    latest = app["versions"][0]
    app["version"] = latest["version"]
    app["versionDate"] = latest["date"]
    app["versionDescription"] = latest.get("localizedDescription", "")
    app["downloadURL"] = latest["downloadURL"]
    app["size"] = latest.get("size", 0)
    return app

def normalize_feed_app(app, key):
    app = {k: v for k, v in app.items() if k not in ("sourceName", "sourceIdentifier")}
    versions = app.get("versions") or [{
        "version": app.get("version"),
        "date": app.get("versionDate"),
        "downloadURL": app.get("downloadURL"),
        "size": app.get("size"),
        "localizedDescription": app.get("versionDescription") or "No changelog provided.",
    }]
    for v in versions:
        v["date"] = fix_date(v.get("date"))
        v["size"] = int(v.get("size") or 0)
    app["versions"] = [v for v in versions if v.get("downloadURL") and v.get("version")]
    if not app["versions"] or not app.get("bundleIdentifier"):
        return None
    # Manic puts the version in the name, which goes stale
    app["name"] = re.sub(r"\s+v\d+(\.\d+)+$", "", app["name"])
    app["potatoSource"] = key
    return finish_app(app)

def release_apps(api_url, base_name, base_bundle, repo_api_url, pattern, previous):
    releases = fetch_releases(api_url)
    channels = release_versions(releases, pattern)
    if not any(channels.values()):
        raise ValueError("Releases found, but none contained a matching .ipa file asset.")
    icon_url = find_app_icon(base_name, repo_api_url, releases)
    apps = []
    newest_stable = channels["Stable"][0]["date"] if channels["Stable"] else ""
    for channel, versions in channels.items():
        # Skip test builds that a newer stable release has already replaced
        if not versions or (channel != "Stable" and versions[0]["date"] < newest_stable):
            continue
        latest = versions[0]
        old = next((p for p in previous if p.get("ipaURL") == latest["downloadURL"]
                    and p.get("size") == latest["size"]), None)
        info = old["ipaInfo"] if old else read_ipa_info(latest["downloadURL"])
        bundle = base_bundle if channel == "Stable" else f"{base_bundle}.{channel.lower().replace('-', '')}"
        if info:
            bundle = info["bundleIdentifier"]
            latest["version"] = info["version"] or latest["version"]
            latest["buildVersion"] = info["buildVersion"]
            # Some releases ship an IPA whose version wasn't bumped; list it once
            versions = [latest] + [v for v in versions[1:] if v["version"] != latest["version"]]
        suffix = "" if channel == "Stable" else f" ({channel})"
        app = {
            "name": f"{base_name}{suffix}",
            "bundleIdentifier": bundle,
            "developerName": api_url.split("/repos/")[1].split("/")[0],
            "subtitle": f"{base_name} - {channel} Build",
            "localizedDescription": f"{channel} releases for {base_name}.",
            "iconURL": icon_url,
            "tintColor": "4A90E2" if channel == "Stable" else ("F5A623" if channel == "Pre-release" else "D0021B"),
            "versions": versions,
            "potatoSource": base_name,
        }
        if info:
            app["ipaURL"], app["ipaInfo"] = latest["downloadURL"], info
        apps.append(finish_app(app))
    return apps

def load_previous():
    """Last run's output, reused when a site is down."""
    apps, news = [], []
    for path in ["apps.json"] + sorted(glob.glob("extras*.json")):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            apps += data.get("apps", [])
            news += data.get("news", [])
    return apps, news

def split_by_bundle(apps):
    """A source can't list one bundle id twice, so clashes overflow into extras files."""
    buckets = []
    for app in sorted(apps, key=lambda a: 0 if a["name"] in PREFERRED_APPS else 1):
        for bucket in buckets:
            if app["bundleIdentifier"] not in bucket:
                bucket[app["bundleIdentifier"]] = app
                break
        else:
            buckets.append({app["bundleIdentifier"]: app})
    return [sorted(b.values(), key=lambda a: a["name"].lower()) for b in buckets]

def build_source():
    previous_apps, previous_news = load_previous()
    parsed_apps, news, failed_apps = [], [], []

    def previous_for(key):
        return [a for a in previous_apps if a.get("potatoSource") == key]

    def fail(name, url, err):
        kept = previous_for(name)
        failed_apps.append({"name": name, "url": url, "reason": str(err),
                            "keptPreviousEntries": len(kept)})
        parsed_apps.extend(kept)

    for key, url in UPSTREAM_SOURCES:
        print(f"Fetching {key}...")
        try:
            feed = fetch_json(url)
            apps = [x for x in (normalize_feed_app(a, key) for a in feed.get("apps", [])) if x]
            if not apps:
                raise ValueError("Feed had no usable apps.")
            parsed_apps += apps
            news += [dict(n, notify=False, potatoSource=key) for n in feed.get("news", [])]
        except Exception as err:
            fail(key, url, err)
            news += [n for n in previous_news if n.get("potatoSource") == key]

    # Add older changelogs from GitHub releases to the feed apps
    for app in parsed_apps:
        repo = RELEASE_HISTORY.get(app["bundleIdentifier"])
        if not repo:
            continue
        try:
            older = release_versions(fetch_releases(gh(repo) + "/releases"))["Stable"]
        except Exception as err:
            failed_apps.append({"name": f"{app['name']} history", "url": repo, "reason": str(err)})
            continue
        have = {v["version"] for v in app["versions"]} | {v["downloadURL"] for v in app["versions"]}
        app["versions"] += [v for v in older if v["version"] not in have and v["downloadURL"] not in have]
        app["versions"].sort(key=lambda v: v["date"][:10], reverse=True)
        finish_app(app)

    targets = [(api, name, bundle, repo_api, None) for api, name, bundle, repo_api in TARGET_REPOS]
    targets += [(gh(repo) + "/releases", name, bundle, gh(repo), pattern)
                for repo, name, bundle, pattern in VARIANT_REPOS]
    for api_url, base_name, base_bundle, repo_api_url, pattern in targets:
        print(f"Fetching {base_name}...")
        try:
            parsed_apps += release_apps(api_url, base_name, base_bundle, repo_api_url,
                                        pattern, previous_for(base_name))
        except Exception as err:
            fail(base_name, api_url, err)

    for stale in glob.glob("extras*.json"):
        os.remove(stale)
    for index, apps in enumerate(split_by_bundle(parsed_apps)):
        filename = "apps.json" if index == 0 else ("extras.json" if index == 1 else f"extras-{index}.json")
        title = "Potato AltStore Source" if index == 0 else f"Potato Extras {index}"
        full_source = {
            "name": title,
            "identifier": "com.potato.altstore.source" + ("" if index == 0 else f".extras{index}"),
            "subtitle": "Community Apps & Emulators" if index == 0 else "Alternate builds",
            "description": "Auto-updated iOS source for emulators, ports, and tools.",
            "iconURL": "https://raw.githubusercontent.com/twitter/twemoji/master/assets/72x72/1f3ae.png",
            "website": f"https://{USERNAME}.github.io/{REPO_NAME}/",
            "apps": apps,
            "news": sorted(news, key=lambda n: str(n.get("date")), reverse=True) if index == 0 else [],
        }
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(full_source, f, indent=2, ensure_ascii=False)
        print(f"Wrote {filename}: {len(apps)} apps")

    with open("errors.json", "w", encoding="utf-8") as f:
        json.dump({"failed_count": len(failed_apps), "failed_apps": failed_apps}, f, indent=2)

if __name__ == "__main__":
    build_source()
