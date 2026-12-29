"""Builds the finished website in the _site folder. GitHub runs this on every update.

To add photos by hand, upload them into a folder inside my-photos (see my-photos/README.md).
To change the genres, edit GENRES below and add a folder with the same name in my-photos.
Photos from the Telegram bot also appear in a genre when their hashtag is listed there.
Try it on your computer: pip install pillow pillow-heif, then python build_site.py
"""
import datetime, hashlib, html, json, pathlib, re, shutil, subprocess

from PIL import Image, ImageOps

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()               # iPhone photos (.heic)
except ImportError:
    print("pillow-heif is not installed, so .heic photos will be skipped.")

# folder: (title, hashtags, genres inside it)
GENRES = {
    "architecture": ("Architecture", "architecture", {}),
    "vibes": ("Vibes", "viby vibe vibes", {}),
    "nature": ("Nature", "nature mountains mountain sea cat sunset moon stars", {}),
    "seasons": ("Seasons", "", {
        "spring": ("Spring", "spring", {}),
        "summer": ("Summer", "summer", {}),
        "autumn": ("Autumn", "autumn fall", {}),
        "winter": ("Winter", "winter", {}),
    }),
}

# Pages kept here but not on the website yet. To bring one back, remove its name.
HIDDEN = {"writings.html"}

ROOT = pathlib.Path(__file__).resolve().parent
SITE, UPLOADS = ROOT / "_site", ROOT / "my-photos"
TYPES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
MARK = "<!-- GENRES -->"
STRIP = re.compile("<!-- PHOTOS START -->.*<!-- PHOTOS END -->", re.S)
IN_STRIP = 12   # how many photos the film strip shows


def taken(im, path):
    """When the photo was taken, or else when it was uploaded."""
    try:
        text = im.getexif().get_ifd(0x8769).get(0x9003) or ""
        return datetime.datetime.strptime(text[:19], "%Y:%m:%d %H:%M:%S").timestamp()
    except (ValueError, TypeError):
        log = subprocess.run(["git", "log", "-1", "--format=%ct", "--", str(path)],
                             cwd=ROOT, capture_output=True, text=True)
        return float(log.stdout.strip() or 0)


def captions():
    """Reads my-photos/captions.txt: one "file name: caption" on each line."""
    found = {}
    file = UPLOADS / "captions.txt"
    for line in file.read_text(encoding="utf-8").splitlines() if file.exists() else []:
        name, colon, caption = line.partition(":")
        if colon and not line.startswith("#"):
            found[name.strip().lower()] = caption.strip()
    return found


def uploaded(folder, title):
    """Photos added by hand. The copies on the site carry no camera or location data."""
    photos, words = [], captions()
    for path in sorted(p for p in (UPLOADS / folder).glob("*") if p.is_file()):
        if path.suffix.lower() not in TYPES:
            if path.name != ".gitkeep":
                print(f"Skipped {path.relative_to(ROOT)}: not a photo type the site can show.")
            continue
        try:
            with Image.open(path) as original:
                date, icc = taken(original, path), original.info.get("icc_profile")
                im = ImageOps.exif_transpose(original).convert("RGB")
        except (OSError, Image.DecompressionBombError) as e:
            print(f"Skipped {path.relative_to(ROOT)}: {e}")
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", path.name.lower()).strip("-")
        name = f"photos/{folder.replace('/', '-')}-{slug}"
        for suffix, size, quality in (("", 1600, 86), ("-small", 640, 80)):
            copy = im.copy()
            copy.thumbnail((size, size), Image.LANCZOS)
            copy.save(SITE / f"{name}{suffix}.jpg", quality=quality, progressive=True, icc_profile=icc)
        caption = words.get(path.name.lower(), "")
        photos.append((date, name, caption or f"{title} photo", caption))
    return photos


def from_telegram(tags=None):
    """Photos the bot saved: those with one of the tags, or all of them."""
    data = ROOT / "photos.json"
    if not data.exists():
        return []
    photos = []
    for p in json.loads(data.read_text(encoding="utf-8"))["photos"]:
        if tags is not None and not set(p["tags"]) & set(tags.split()):
            continue
        day = datetime.datetime.fromtimestamp(p["date"], datetime.timezone(datetime.timedelta(hours=5)))
        day = f"{day.day} {day:%B %Y}"
        alt = "Photo: " + ", ".join(p["tags"]) if p["tags"] else f"Photo from {day}"
        photos.append((p["date"], f"photos/{p['name']}", alt, day))
    return photos


def rows(entries):
    """The list of genres. One without photos is left out, and comes back by itself with its first photo."""
    items = []
    for page, title, photos in entries:
        if photos:
            count = f"{len(photos)} photo{'s' * (len(photos) != 1)}"
            items.append(f'<li><a class="genre" href="{page}">{html.escape(title)}</a>'
                         f'<span class="count">{count}</span></li>')
    return '<ul class="genres" aria-label="Genres">\n' + "\n".join(items) + "\n</ul>" if items else ""


def grid(photos, sizes="(max-width: 700px) 90vw, 24rem"):
    items = []
    for _, name, alt, caption in photos:
        with Image.open(SITE / f"{name}.jpg") as large, Image.open(SITE / f"{name}-small.jpg") as small:
            (width, height), small_width = large.size, small.width
        words = f'<span class="caption">{html.escape(caption)}</span>' if caption else ""
        shape = ' class="tall"' if height > width else ""   # upright photos get more height on phones
        items.append(f'<li{shape}><a href="{name}.jpg"><img src="{name}-small.jpg" '
                     f'srcset="{name}-small.jpg {small_width}w, {name}.jpg {width}w" sizes="{sizes}" '
                     f'width="{width}" height="{height}" alt="{html.escape(alt)}" loading="lazy"></a>{words}</li>')
    return '<ul class="photo-grid" aria-label="Photos">\n' + "\n".join(items) + "\n</ul>"


def strip(photos):
    """The film strip at the top of the Photography page."""
    return ('<div class="strip" tabindex="0" role="region" aria-label="Latest photos">\n'
            + grid(photos, "(max-width: 870px) 84vw, 46rem") + "\n</div>") if photos else ""


def write_page(template, page, title, body, parent, parent_page):
    main = (f'<main class="wrap">\n<p class="up"><a href="{parent_page}">&larr; {parent}</a></p>\n'
            f"<h1>{html.escape(title)}</h1>\n{body}\n</main>")
    text = re.sub(r"<main.*</main>", lambda _: main, template, flags=re.S)
    text = text.replace("<title>Photography", f"<title>{html.escape(title)}")
    text = text.replace('og:title" content="Photography', f'og:title" content="{html.escape(title)}')
    text = text.replace("muminov.com/photography.html", f"muminov.com/{page}")
    (SITE / page).write_text(text, encoding="utf-8")


def build(genres, template, parent, parent_page, prefix=""):
    """Writes a page for every genre that has photos, and returns what their rows need."""
    entries = []
    for key, (title, tags, inside) in genres.items():
        page, folder = f"photography-{key}.html", prefix + key
        photos = sorted(uploaded(folder, title) + from_telegram(tags), reverse=True)   # newest first
        if inside:
            below = build(inside, template, title, page, folder + "/")
            body = rows(below) + (grid(photos) if photos else "")
            photos = sorted(photos + [p for entry in below for p in entry[2]], reverse=True)
        else:
            body = grid(photos)
        if photos:   # an empty genre gets no page
            write_page(template, page, title, body, parent, parent_page)
        entries.append((page, title, photos))
    return entries


def mark_versions():
    """Adds ?v=... to the site's own files, so that a browser never mixes a new page with old saved files."""
    link = re.compile(r"""(["'])((?:\./|/)?[\w./-]+\.(?:css|js|glb|webp|jpg|svg|png))\1""")

    def versioned(match):
        file = SITE / match[2].lstrip("./")
        if not file.is_file() or match[2].lstrip("./").startswith("photos/"):   # a photo's name never gets a new picture
            return match[0]
        return f"{match[1]}{match[2]}?v={hashlib.sha256(file.read_bytes()).hexdigest()[:8]}{match[1]}"

    for pattern in ("*.js", "*.html"):   # scripts first: their own versions depend on what they load
        for file in SITE.glob(pattern):
            file.write_text(link.sub(versioned, file.read_text(encoding="utf-8")), encoding="utf-8")


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "photos").mkdir(parents=True)
    for pattern in ("*.html", "*.css", "*.js"):
        for file in ROOT.glob(pattern):
            if file.name not in HIDDEN:
                shutil.copy(file, SITE)
    if (ROOT / "photos").exists():
        shutil.copytree(ROOT / "photos", SITE / "photos", dirs_exist_ok=True)
    for folder in ("images", "mac"):
        shutil.copytree(ROOT / folder, SITE / folder)
    page = SITE / "photography.html"
    template = page.read_text(encoding="utf-8")
    entries = build(GENRES, template, "Photography", "photography.html")
    mine = {p for _, _, photos in entries for p in photos if p[1] not in {t[1] for t in from_telegram()}}
    # Photos uploaded by hand come first, then the ones from Foniy, each newest first.
    everything = sorted(mine, reverse=True) + sorted(from_telegram(), reverse=True)
    write_page(template, "photography-all.html", "All photos", grid(everything), "Photography", "photography.html")
    text = STRIP.sub(lambda _: strip(everything[:IN_STRIP]), template)
    page.write_text(text.replace(MARK, rows([("photography-all.html", "All photos", everything)] + entries)),
                    encoding="utf-8")
    mark_versions()
    for _, title, photos in entries:
        print(f"{title}: {len(photos)} photos")


if __name__ == "__main__":
    main()
