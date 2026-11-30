"""Read the new photos and their stored dates; set aside the ones we can't use."""
from datetime import date, datetime
from pathlib import Path

import pillow_heif
from PIL import ExifTags, Image, ImageOps

pillow_heif.register_heif_opener()
SUFFIXES = {".jpg", ".jpeg", ".png", ".heic", ".heif"}


def photo_date(path):
    """The stored date (DateTimeOriginal, then DateTime) as a datetime, or None."""
    try:
        exif = Image.open(path).getexif()
    except OSError:
        return None
    text = exif.get_ifd(ExifTags.IFD.Exif).get(ExifTags.Base.DateTimeOriginal) or exif.get(ExifTags.Base.DateTime)
    try:
        return datetime.strptime(str(text)[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def load_image(path):
    """Open a photo as upright RGB."""
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def read_photos(folder, report_day):
    """Returns (usable, set_aside). Each is a list of dicts; set_aside ones have a `reason`."""
    usable, aside = [], []
    for path in sorted(Path(folder).rglob("*")):
        if path.suffix.lower() not in SUFFIXES:
            continue
        photo = {"name": path.relative_to(folder).as_posix(), "path": str(path), "date": None}
        try:
            Image.open(path).load()  # a corrupt or fake image (e.g. a macOS "._x.jpg") is set aside, not a crash
        except Exception:
            aside.append({**photo, "reason": "can't read"})
            continue
        when = photo_date(path)
        photo["date"] = when and when.isoformat()
        if when is None:
            aside.append({**photo, "reason": "needs a date"})
        elif when.date() < date.fromisoformat(str(report_day)):
            aside.append({**photo, "reason": "older than report"})
        else:
            usable.append(photo)
    return usable, aside
