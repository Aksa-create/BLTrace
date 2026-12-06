
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import os
from pathlib import Path

from app.constants import ALLOWED_EXTENSIONS, MAX_FILE_SIZE


def is_valid_image_bytes(header: bytes, ext: str) -> bool:
    """Check common image signatures against the declared extension."""
    if ext in {"jpg", "jpeg"}:
        return header.startswith(b"\xff\xd8\xff")
    if ext == "png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == "webp":
        return len(header) >= 12 and header.startswith(b"RIFF") and header[8:12] == b"WEBP"
    return False


def validate_photo_upload(file):
    """
    Validate uploaded image and return:
    (image_bytes, mimetype, None) on success,
    (None, None, None) if no image was uploaded,
    (None, None, error) on failure.
    """
    if file is None or not getattr(file, "filename", ""):
        return None, None, None

    original = file.filename

    if "." not in original:
        return None, None, "File tidak memiliki ekstensi yang valid."

    ext = original.rsplit(".", 1)[-1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        return None, None, "Format tidak didukung. Gunakan JPG, JPEG, PNG, atau WEBP."

    allowed_mimes = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
    }

    expected_mime = allowed_mimes[ext]
    content_type = (getattr(file, "mimetype", "") or "").lower()

    if content_type and content_type != expected_mime:
        return None, None, "Tipe konten foto tidak sesuai dengan ekstensi file."

    try:
        file.seek(0, os.SEEK_END)
        size = file.tell()
        file.seek(0)
    except Exception:
        return None, None, "Gagal memeriksa ukuran foto."

    if size == 0:
        return None, None, "File foto kosong."

    if size > MAX_FILE_SIZE:
        return None, None, "Ukuran foto terlalu besar. Maksimal 5 MB."

    try:
        header = file.read(16)
        file.seek(0)
    except Exception:
        return None, None, "Gagal membaca foto yang diunggah."

    if not is_valid_image_bytes(header, ext):
        return None, None, "Isi file tidak cocok dengan format gambar. Unggah foto JPG, PNG, atau WEBP yang valid."

    try:
        image_data = file.read()
        file.seek(0)
    except Exception:
        return None, None, "Gagal membaca foto yang diunggah."

    return image_data, expected_mime, None


def remove_photo(filename, upload_folder):
    """Remove legacy locally stored photo, if it exists."""
    if not filename:
        return

    safe_name = Path(filename).name

    try:
        target = Path(upload_folder) / safe_name
        if target.is_file():
            target.unlink(missing_ok=True)
    except OSError:
        pass


def to_wib(value, fmt="%d %b %Y, %H:%M"):
    """Format a UTC database datetime as WIB (Asia/Jakarta)."""
    if value is None:
        return ""

    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return value

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(ZoneInfo("Asia/Jakarta")).strftime(fmt)
