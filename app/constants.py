"""
BLTrace (Budi Luhur Trace) Constants
Faculties and Study Programs mapping, allowed file types, and categories.
"""

FACULTIES = [
    "FTI",
    "FISSIG",
    "FKDK",
    "FEB",
    "FTCB",
]

FACULTY_PROGRAMS = {
    "FTI": [
        "Teknik Informatika (S1)",
        "Sistem Informasi (S1)",
        "Sistem Komputer (S1)",
        "Magister Ilmu Komputer (S2)",
        "Doktoral Ilmu Komputer (S3)",
    ],
    "FEB": [
        "Manajemen (S1)",
        "Akuntansi (S1)",
        "Manajemen Bencana (S1)",
        "Pariwisata (S1)",
        "Sekretari (D3)",
        "Magister Manajemen (S2)",
        "Magister Akuntansi (S2)",
        "Doktor Ilmu Manajemen (S3)",
    ],
    "FTCB": [
        "Teknik Arsitektur (S1)",
        "Teknik Elektro (S1)",
    ],
    "FKDK": [
        "Ilmu Komunikasi (S1)",
        "DKV (S1)",
        "Magister Ilmu Komunikasi (S2)",
    ],
    "FISSIG": [
        "Hubungan Internasional (S1)",
        "Kriminologi (S1)",
    ],
}

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 Megabytes

CATEGORIES = [
    "Dompet",
    "Kartu identitas",
    "Elektronik",
    "Kunci",
    "Botol minum",
    "Tas",
    "Buku",
    "Lainnya",
]
