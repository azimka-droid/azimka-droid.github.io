"""Builds the finished website in the _site folder. GitHub runs this on every update.

To add photos by hand, upload them into a folder inside my-photos (see my-photos/README.md).
To change the genres, edit GENRES below and add a folder with the same name in my-photos.
Photos from the Telegram bot also appear in a genre when their hashtag is listed there.
Try it on your computer: pip install pillow pillow-heif, then python build_site.py
"""
import datetime, html, json, pathlib, re, shutil, subprocess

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

ROOT = pathlib.Path(__file__).resolve().parent
SITE, UPLOADS = ROOT / "_site", ROOT / "my-photos"
TYPES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
MARK = "<!-- GENRES -->"


def taken(im, path):
    """When the photo was taken, or else when it was uploaded."""
    try:
        text = im.getexif().get_ifd(0x8769).get(0x9003) or ""
        return datetime.datetime.strptime(text[:19], "%Y:%m:%d %H:%M:%S").timestamp()
    except (ValueError, TypeError):
        log = subprocess.run(["git", "log", "-1", "--format=%ct", "--", str(path)],
                             cwd=ROOT, capture_output=True, text=True)
        return float(log.stdout.strip() or 0)


def uploaded(folder, title):
    """Photos added by hand. The copies on the site carry no camera or location data."""
    photos = []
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
        photos.append((date, name, f"{title} photo"))
    return photos


def from_telegram(tags):
    data = ROOT / "photos.json"
    if not data.exists():
        return []
    return [(p["date"], f"photos/{p['name']}", "Photo: " + ", ".join(p["tags"]))
            for p in json.loads(data.read_text(encoding="utf-8"))["photos"] if set(p["tags"]) & set(tags.split())]


def tiles(entries):
    items = []
    for page, title, photos in entries:
        cover = f'<img src="{photos[0][1]}-small.jpg" alt="" loading="lazy">' if photos else ""
        count = f"{len(photos)} photo{'s' * (len(photos) != 1)}" if photos else "Soon"
        items.append(f'<li><a href="{page}"><span class="cover">{cover}</span>'
                     f'<span class="genre">{html.escape(title)}</span> <span class="count">{count}</span></a></li>')
    return '<ul class="genres" aria-label="Genres">\n' + "\n".join(items) + "\n</ul>"


def grid(photos):
    if not photos:
        return "<p>The first photos will appear here soon.</p>"
    return '<ul class="photo-grid" aria-label="Photos">\n' + "\n".join(
        f'<li><a href="{name}.jpg"><img src="{name}-small.jpg" alt="{html.escape(alt)}" loading="lazy"></a></li>'
        for _, name, alt in photos) + "\n</ul>"


def build(genres, template, parent, parent_page, prefix=""):
    """Writes a page for every genre and returns what their tiles need."""
    entries = []
    for key, (title, tags, inside) in genres.items():
        page, folder = f"photography-{key}.html", prefix + key
        photos = sorted(uploaded(folder, title) + from_telegram(tags), reverse=True)   # newest first
        if inside:
            below = build(inside, template, title, page, folder + "/")
            body = tiles(below) + (grid(photos) if photos else "")
            photos = sorted(photos + [p for entry in below for p in entry[2]], reverse=True)
        else:
            body = grid(photos)
        main = (f'<main class="page page-wide">\n<p class="up"><a href="{parent_page}">&larr; {parent}</a></p>\n'
                f"<h1>{html.escape(title)}</h1>\n{body}\n</main>")
        text = re.sub(r"<main.*</main>", lambda _: main, template, flags=re.S)
        text = text.replace("<title>Photography", f"<title>{html.escape(title)}")
        (SITE / page).write_text(text, encoding="utf-8")
        entries.append((page, title, photos))
    return entries


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "photos").mkdir(parents=True)
    for pattern in ("*.html", "*.css", "*.js"):
        for file in ROOT.glob(pattern):
            shutil.copy(file, SITE)
    if (ROOT / "photos").exists():
        shutil.copytree(ROOT / "photos", SITE / "photos", dirs_exist_ok=True)
    page = SITE / "photography.html"
    template = page.read_text(encoding="utf-8")
    entries = build(GENRES, template, "Photography", "photography.html")
    page.write_text(template.replace(MARK, tiles(entries)), encoding="utf-8")
    for _, title, photos in entries:
        print(f"{title}: {len(photos)} photos")


if __name__ == "__main__":
    main()
