import os
import uuid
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


def validate_and_save_photo(file, upload_folder):
    """Return (random_filename, None), (None, None) for optional empty, or (None, error)."""
    if file is None or not getattr(file, "filename", ""):
        return None, None
    original = file.filename
    if "." not in original:
        return None, "File tidak memiliki ekstensi yang valid."
    ext = original.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return None, "Format tidak didukung. Gunakan JPG, JPEG, PNG, atau WEBP."
    allowed_mimes = {"jpg": {"image/jpeg"}, "jpeg": {"image/jpeg"}, "png": {"image/png"}, "webp": {"image/webp"}}
    content_type = (getattr(file, "mimetype", "") or "").lower()
    if content_type and content_type not in allowed_mimes[ext]:
        return None, "Tipe konten foto tidak sesuai dengan ekstensi file."
    try:
        file.seek(0, os.SEEK_END)
        size = file.tell()
        file.seek(0)
    except Exception:
        return None, "Gagal memeriksa ukuran foto."
    if size == 0:
        return None, "File foto kosong."
    if size > MAX_FILE_SIZE:
        return None, "Ukuran foto terlalu besar. Maksimal 5 MB."
    try:
        header = file.read(16)
        file.seek(0)
    except Exception:
        return None, "Gagal membaca foto yang diunggah."
    if not is_valid_image_bytes(header, ext):
        return None, "Isi file tidak cocok dengan format gambar. Unggah foto JPG, PNG, atau WEBP yang valid."
    save_ext = "jpg" if ext == "jpeg" else ext
    unique_filename = f"{uuid.uuid4().hex}.{save_ext}"
    folder = Path(upload_folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        file.save(folder / unique_filename)
    except Exception:
        return None, "Foto gagal disimpan. Coba lagi."
    return unique_filename, None


def remove_photo(filename, upload_folder):
    if not filename:
        return
    # Stored names are UUIDs, but still resolve only a basename within the upload folder.
    safe_name = Path(filename).name
    try:
        target = Path(upload_folder) / safe_name
        if target.is_file():
            target.unlink(missing_ok=True)
    except OSError:
        pass
