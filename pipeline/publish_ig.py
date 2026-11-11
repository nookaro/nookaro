"""Publish today's Story images to Instagram (Instagram API with Instagram Login).

Env:
  IG_USER_ID   Instagram professional account id (secret)
  IG_TOKEN     long-lived Instagram user access token with instagram_business_content_publish (secret)
  SITE         public base URL where dist/ is deployed (default https://nookaro.com)
Images must already be live at SITE/stories/<date>/<file>.
"""
import json, os, pathlib, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
_TOKEN = os.environ.get("IG_TOKEN", "")
# Instagram-login tokens (IG...) use graph.instagram.com; Facebook/system-user tokens (EAA...) use graph.facebook.com
_HOST = "graph.facebook.com" if _TOKEN.startswith("EA") else "graph.instagram.com"
API = f"https://{_HOST}/" + os.environ.get("IG_API_VERSION", "v23.0")
MAX_STORIES = int(os.environ.get("MAX_STORIES") or "6")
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


def wait_ready(container, tries=20):
    for _ in range(tries):
        st = call("GET", container, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise SystemExit(f"container {container} status {st}")
        time.sleep(6)
    raise SystemExit(f"container {container} not ready in time")


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else sorted((ROOT / "dist" / "stories").iterdir())[-1].name
    man = json.loads((ROOT / "dist" / "stories" / date / "stories.json").read_text())
    user = os.environ["IG_USER_ID"]
    # Instagram shows Stories oldest-first, so Deal 1 is published first.
    for s in man["stories"][:MAX_STORIES]:
        url = f"{SITE}/stories/{date}/{s['file']}"
        c = call("POST", f"{user}/media", image_url=url, media_type="STORIES")["id"]
        wait_ready(c)
        pid = call("POST", f"{user}/media_publish", creation_id=c)["id"]
        print(f"published deal {s['no']}: {s['name']} -> {pid}", flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main()
