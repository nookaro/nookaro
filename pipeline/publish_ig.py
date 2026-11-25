"""Publish today's Story images to Instagram (Instagram API with Instagram Login).

Env:
  IG_USER_ID   Instagram professional account id (secret)
  IG_TOKEN     long-lived Instagram user access token with instagram_business_content_publish (secret)
  SITE         public base URL where dist/ is deployed (default https://nookaro.com)
Images must already be live at SITE/stories/<date>/<file>.
"""
import datetime as dt, json, os, pathlib, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
_TOKEN = os.environ.get("IG_TOKEN", "")
# Instagram-login tokens (IG...) use graph.instagram.com; Facebook/system-user tokens (EAA...) use graph.facebook.com
_HOST = "graph.facebook.com" if _TOKEN.startswith("EA") else "graph.instagram.com"
API = f"https://{_HOST}/" + os.environ.get("IG_API_VERSION", "v23.0")
_MAX = os.environ.get("MAX_STORIES") or "all"
MAX_STORIES = None if _MAX == "all" else int(_MAX)
# Gentle restart after the Meta restriction (Nov 2026): day 0 = 2 Stories, no Reel; day 1 = 4 Stories + Reel; then normal.
RAMP_START = os.environ.get("IG_RAMP_START", "2026-11-16")
# Joseph 2026-11-16: every morning all new Stories (target at least 10) + 1 Reel; no cap after the ramp day.
FIXED_STORIES, FIXED_UNTIL = None, "0000-00-00"
SITE = os.environ.get("SITE", "https://nookaro.com")


def call(method, path, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    req = urllib.request.Request(url if method == "POST" else f"{url}?{data.decode()}", data=data if method == "POST" else None, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace").replace(os.environ["IG_TOKEN"], "***")
        raise SystemExit(f"Instagram API error {e.code} on {path}: {body}")


def wait_ready(container, tries=20, pause=6):
    for _ in range(tries):
        st = call("GET", container, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise SystemExit(f"container {container} status {st}")
        time.sleep(pause)
    raise SystemExit(f"container {container} not ready in time")


def main():
    user = os.environ["IG_USER_ID"]
    check_only = os.environ.get("IG_CHECK_ONLY") == "1"
    if not check_only:
        date = sys.argv[1] if len(sys.argv) > 1 else sorted(p for p in (ROOT / "dist" / "stories").iterdir() if p.is_dir())[-1].name
        amazon = os.environ.get("PUBLISH_AMAZON") == "1"   # hand-picked Amazon Stories instead of the Coolblue ones
        daisycon = os.environ.get("PUBLISH_DAISYCON") == "1"   # Daisycon shop Stories (12:00-13:00 Dutch time)
        kind = "amazon" if amazon else "daisycon" if daisycon else ""
        mf = ROOT / "dist" / "stories" / date / (f"{kind}.json" if kind else "stories.json")
        if not mf.exists():
            print(f"nothing to publish: {mf.name} missing for {date}"); return
        man = json.loads(mf.read_text())
    me = call("GET", user, fields="username")
    quota = call("GET", f"{user}/content_publishing_limit", fields="quota_usage,config").get("data", [{}])[0]
    print(f"API ok for @{me.get('username')}; publishing quota used {quota.get('quota_usage')} of {quota.get('config', {}).get('quota_total')} per 24h", flush=True)
    if os.environ.get("IG_CHECK_ONLY") == "1":
        live = call("GET", f"{user}/stories", fields="id,timestamp,media_type").get("data", [])
        print(f"live Stories right now: {len(live)}", flush=True)
        for m in live:
            print(f"  {m.get('timestamp')} {m.get('media_type')} {m.get('id')}", flush=True)
        return
    limit, reel = MAX_STORIES, os.environ.get("PUBLISH_REEL", "1") == "1" and not kind
    if os.environ.get("SCHEDULED") == "1":   # the morning run: gentle ramp, then Joseph's daily plan
        day = (dt.date.fromisoformat(date) - dt.date.fromisoformat(RAMP_START)).days
        if day == 0:
            limit, reel = min(limit if limit is not None else 2, 2), False
        elif FIXED_STORIES and date <= FIXED_UNTIL:
            limit = min(limit if limit is not None else FIXED_STORIES, FIXED_STORIES)
    skip = int(os.environ.get("SKIP_STORIES") or 0)   # e.g. 2 = start at Story 3 (rest of a day already partly posted)
    room = (quota.get("config", {}).get("quota_total") or 100) - (quota.get("quota_usage") or 0) - (2 if reel else 0) - 1
    # Joseph 2026-11-17: some Stories may go out early (ONLY_STORIES="1,11"); data/ig_published.json remembers
    # which Story numbers were already posted per date so the morning run never posts them twice.
    pub_file = ROOT / "data" / "ig_published.json"
    published = json.loads(pub_file.read_text() or "{}") if pub_file.exists() else {}
    done = set(published.get(f"{date}{'-' + kind if kind else ''}", []))
    only = {int(x) for x in (os.environ.get("ONLY_STORIES") or "").replace(" ", "").split(",") if x}
    pool = [s for s in man["stories"] if s["no"] not in done and (not only or s["no"] in only)]
    if only:
        limit, reel = None, False
    stories = pool[skip:][:limit][:max(room, 0)]
    print(f"publishing {len(stories)} of {len(man['stories'])} Stories (already posted: {sorted(done) or 'none'}), reel={reel}", flush=True)
    share_on = os.environ.get("SHARE_STORY") == "1"
    if share_on and amazon:   # manual Amazon run: share Story first, then the Amazon deals
        publish_share(date, user)
    # Instagram shows Stories oldest-first, so Story 1 is published first.
    for s in stories:
        if s.get("video"):   # video Stories stay on screen ~12 s instead of ~5 s for a photo
            c = call("POST", f"{user}/media", video_url=f"{SITE}/stories/{date}/{s['video']}", media_type="STORIES")["id"]
            wait_ready(c, tries=40, pause=6)
        else:
            c = call("POST", f"{user}/media", image_url=f"{SITE}/stories/{date}/{s['file']}", media_type="STORIES")["id"]
            wait_ready(c)
        pid = call("POST", f"{user}/media_publish", creation_id=c)["id"]
        print(f"published deal {s['no']}: {s['name']} -> {pid}", flush=True)
        done.add(s["no"]); published[f"{date}{'-' + kind if kind else ''}"] = sorted(done)
        pub_file.write_text(json.dumps(published, indent=1))
        time.sleep(5)

    if share_on and not amazon:   # Joseph: once a day, after the morning deal Stories
        publish_share(date, user)

    if reel:
        publish_reel(date, user)


def publish_share(date, user):
    share = ROOT / "dist" / "stories" / date / "share-nl-en.mp4"
    if not share.exists():
        print("no share story for", date); return
    c = call("POST", f"{user}/media", video_url=f"{SITE}/stories/{date}/{share.name}", media_type="STORIES")["id"]
    wait_ready(c, tries=40, pause=6)
    print(f"published share story -> {call('POST', f'{user}/media_publish', creation_id=c)['id']}", flush=True)


def publish_reel(date, user):
    """Joseph 2026-11-17: one Reel per country -> reel.mp4 (Netherlands) and reel-be.mp4 (Belgium)."""
    folder = ROOT / "dist" / "reels" / date
    for sfx in ("", "-be"):
        if not (folder / f"reel{sfx}.mp4").exists():
            print("no reel" + sfx, "for", date); continue
        caption = (folder / f"caption{sfx}.txt").read_text(encoding="utf-8")
        c = call("POST", f"{user}/media", media_type="REELS", video_url=f"{SITE}/reels/{date}/reel{sfx}.mp4",
                 cover_url=f"{SITE}/reels/{date}/cover{sfx}.jpg", caption=caption, share_to_feed="true")["id"]
        wait_ready(c, tries=30, pause=10)
        pid = call("POST", f"{user}/media_publish", creation_id=c)["id"]
        print(f"published reel{sfx or '-nl'} -> {pid}", flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main()
