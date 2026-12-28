"""Copies new photos from the Foniy Telegram channel into the website.

GitHub runs this every few hours (see .github/workflows/site.yml).
- New photos posted in the channel are added to photography.html, newest first.
- Older photos: forward them from the channel to the bot in a private chat.
- To keep a photo off the site, put #nosite in its caption, or edit the caption later.
The bot token is read from the TELEGRAM_BOT_TOKEN secret. Never write it in this file.
"""
import datetime, html, io, json, os, pathlib, re, subprocess, sys
import urllib.error, urllib.parse, urllib.request

from PIL import Image, ImageOps

CHANNEL = "thefoniy"   # channel username, without @
SHOWN = 99             # how many photos the page shows
HIDE = "nosite"

ROOT = pathlib.Path(__file__).resolve().parent
DATA, PAGE, FOLDER = ROOT / "photos.json", ROOT / "photography.html", ROOT / "photos"
API = os.environ.get("TELEGRAM_API", "https://api.telegram.org")
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
START, END = "<!-- PHOTOS START -->", "<!-- PHOTOS END -->"


def call(method, **params):
    data = urllib.parse.urlencode({k: json.dumps(v) if isinstance(v, (list, dict)) else v
                                   for k, v in params.items()}).encode()
    try:
        with urllib.request.urlopen(f"{API}/bot{TOKEN}/{method}", data, timeout=60) as r:
            return json.load(r)["result"]
    except urllib.error.HTTPError as e:
        sys.exit(f"Telegram refused {method}: {e.code} {e.read().decode(errors='replace')[:300]}")


def download(file_id):
    path = call("getFile", file_id=file_id)["file_path"]
    with urllib.request.urlopen(f"{API}/file/bot{TOKEN}/{path}", timeout=120) as r:
        return r.read()


def is_channel(chat):
    return (chat.get("username") or "").lower() == CHANNEL.lower()


def tags_in(message):
    return [t.lower() for t in re.findall(r"#(\w+)", message.get("caption") or message.get("text") or "")]


def picture(message):
    """The best version of the image in a message, or None."""
    if message.get("photo"):
        return max(message["photo"], key=lambda p: p["width"] * p["height"])
    doc = message.get("document") or {}
    if doc.get("mime_type") in ("image/jpeg", "image/png", "image/webp"):
        if doc.get("file_size", 0) <= 20_000_000:
            return doc
        print("Skipped a file over Telegram's 20 MB bot limit.")
    return None


def save_image(raw, name):
    """Saves a large and a small copy. Re-saving also drops camera and location data."""
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
    icc = im.info.get("icc_profile")
    im = im.convert("RGB")
    FOLDER.mkdir(exist_ok=True)
    for suffix, size, quality in (("", 1600, 86), ("-small", 640, 80)):
        copy = im.copy()
        copy.thumbnail((size, size), Image.LANCZOS)
        copy.save(FOLDER / f"{name}{suffix}.jpg", quality=quality, progressive=True, icc_profile=icc)


def remove(data, photo_id):
    for p in [p for p in data["photos"] if p["id"] == photo_id]:
        data["photos"].remove(p)
        for f in FOLDER.glob(p["name"] + "*.jpg"):
            f.unlink()
    if photo_id not in data["hidden"]:
        data["hidden"].append(photo_id)


def add_photo(data, message, photo_id, date, edited):
    old = next((p for p in data["photos"] if p["id"] == photo_id), None)
    tags = tags_in(message)
    if HIDE in tags:
        return remove(data, photo_id)
    if edited and photo_id in data["hidden"]:
        data["hidden"].remove(photo_id)      # #nosite was taken off again
    elif photo_id in data["hidden"] or (edited and not old):
        return
    pic = picture(message)
    name = f"{photo_id}-{re.sub(r'[^A-Za-z0-9]', '', pic['file_unique_id'])}"
    if not old or old["name"] != name:
        try:
            save_image(download(pic["file_id"]), name)
        except (Image.UnidentifiedImageError, Image.DecompressionBombError) as e:
            return print(f"Skipped photo {photo_id}: {e}")
    if old:
        if old["name"] != name:
            for f in FOLDER.glob(old["name"] + "*.jpg"):
                f.unlink()
        old["name"], old["tags"] = name, tags or old["tags"]
    else:
        data["photos"].append({"id": photo_id, "name": name, "date": date, "tags": tags,
                               "group": message.get("media_group_id")})


def add_tags(data, message, photo_id):
    """A message with only hashtags describes the photo (or album) posted just before it."""
    text, tags = message.get("text") or "", tags_in(message)
    if not tags or re.sub(r"#\w+", "", text).strip():
        return
    last = next((p for p in data["photos"] if p["id"] == photo_id - 1), None)
    if not last:
        return
    for p in [p for p in data["photos"] if p is last or (last["group"] and p["group"] == last["group"])]:
        if HIDE in tags:
            remove(data, p["id"])
        else:
            p["tags"] = tags


def handle(data, update, admins):
    post = update.get("channel_post") or update.get("edited_channel_post")
    if post:
        if not is_channel(post["chat"]):
            return
        if picture(post):
            add_photo(data, post, post["message_id"], post["date"], "edited_channel_post" in update)
        else:
            add_tags(data, post, post["message_id"])
        return
    message = update.get("message") or {}
    origin = message.get("forward_origin") or {}
    # Forwards count only if they come from the channel and one of its admins sent them.
    if origin.get("type") == "channel" and is_channel(origin["chat"]) \
            and message.get("from", {}).get("id") in admins():
        if picture(message):
            add_photo(data, message, origin["message_id"], origin["date"], False)
        else:
            add_tags(data, message, origin["message_id"])


def render(data):
    if not data["photos"]:
        return
    items = []
    for p in data["photos"][:SHOWN]:
        day = datetime.datetime.fromtimestamp(p["date"], datetime.timezone(datetime.timedelta(hours=5)))
        alt = "Photo: " + ", ".join(p["tags"]) if p["tags"] else f"Photo from {day.day} {day:%B %Y}"
        items.append(f'<li><a href="photos/{p["name"]}.jpg"><img src="photos/{p["name"]}-small.jpg" '
                     f'alt="{html.escape(alt)}" loading="lazy"></a></li>')
    page = PAGE.read_text(encoding="utf-8")
    if page.count(START) != 1 or page.count(END) != 1:
        sys.exit("photography.html must contain the PHOTOS START and PHOTOS END lines once each.")
    before, rest = page.split(START)
    grid = '\n<ul class="photo-grid" aria-label="Photos">\n' + "\n".join(items) + "\n</ul>\n"
    PAGE.write_text(before + START + grid + END + rest.split(END)[1], encoding="utf-8")


def store(data):
    data["photos"].sort(key=lambda p: p["id"], reverse=True)
    DATA.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    render(data)
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    git = lambda *a, **k: subprocess.run(["git", *a], cwd=ROOT, check=True, **k)
    git("add", "-A", "photos.json", "photography.html", *(["photos"] if FOLDER.exists() else []))
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode:
        git("commit", "-q", "-m", "Update photos from Telegram")
        git("pull", "-q", "--rebase")
        git("push", "-q")


def main():
    if not TOKEN:
        return print("No TELEGRAM_BOT_TOKEN secret yet, so no photos were fetched.")
    data = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {"photos": [], "hidden": []}
    cache = []

    def admins():
        if not cache:
            cache.append({a["user"]["id"] for a in call("getChatAdministrators", chat_id="@" + CHANNEL)})
        return cache[0]

    offset = 0
    while True:
        # Asking from the next number tells Telegram the earlier updates are done,
        # so each batch is saved before the next request.
        updates = call("getUpdates", offset=offset, limit=100, timeout=0,
                       allowed_updates=["channel_post", "edited_channel_post", "message"])
        if not updates:
            break
        for u in sorted(updates, key=lambda u: u["update_id"]):
            handle(data, u, admins)
        store(data)
        offset = max(u["update_id"] for u in updates) + 1
    print(f"Done. {len(data['photos'])} photos on file.")


if __name__ == "__main__":
    main()
