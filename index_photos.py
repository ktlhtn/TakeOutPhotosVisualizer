#!/usr/bin/env python3

from pathlib import Path
from datetime import datetime
from PIL import Image
from PIL.ExifTags import TAGS
import sqlite3
import hashlib
import argparse


IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".heic",
    ".tif",
    ".tiff",
}


def compute_hash(path, chunk_size=1024 * 1024):
    sha = hashlib.sha256()

    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            sha.update(chunk)

    return sha.hexdigest()


def get_exif_datetime(path):

    try:
        img = Image.open(path)

        exif = img.getexif()

        if exif:

            for tag_id, value in exif.items():

                tag = TAGS.get(tag_id)

                if tag == "DateTimeOriginal":

                    return datetime.strptime(
                        value,
                        "%Y:%m:%d %H:%M:%S",
                    )

    except Exception:
        pass

    return datetime.fromtimestamp(path.stat().st_mtime)


def get_image_size(path):

    try:
        with Image.open(path) as img:
            return img.width, img.height

    except Exception:
        return None, None


def init_db(conn):

    conn.execute("PRAGMA journal_mode=WAL")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS photos (
            id INTEGER PRIMARY KEY,

            path TEXT UNIQUE NOT NULL,
            filename TEXT NOT NULL,

            timestamp DATETIME,

            year INTEGER,
            month INTEGER,
            day INTEGER,

            width INTEGER,
            height INTEGER,

            filesize INTEGER,
            sha256 TEXT,

            indexed_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_timestamp
        ON photos(timestamp)
        """
    )

    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_year_month
        ON photos(year, month)
        """
    )

    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_sha256
        ON photos(sha256)
        """
    )

    conn.commit()


def already_indexed(conn, path):

    row = conn.execute(
        """
        SELECT id
        FROM photos
        WHERE path = ?
        """,
        (str(path),),
    ).fetchone()

    return row is not None


def index_directory(photo_directory, database_path):

    conn = sqlite3.connect(database_path)

    init_db(conn)

    files = []

    root = Path(photo_directory)

    for ext in IMAGE_EXTENSIONS:
        files.extend(root.rglob(f"*{ext}"))
        files.extend(root.rglob(f"*{ext.upper()}"))

    files = sorted(files)

    print(f"Found {len(files)} images")

    added = 0
    skipped = 0

    for i, file in enumerate(files, start=1):

        if already_indexed(conn, file):
            skipped += 1
            continue

        try:

            dt = get_exif_datetime(file)

            width, height = get_image_size(file)

            filesize = file.stat().st_size

            sha256 = compute_hash(file)

            conn.execute(
                """
                INSERT INTO photos
                (
                    path,
                    filename,
                    timestamp,
                    year,
                    month,
                    day,
                    width,
                    height,
                    filesize,
                    sha256
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(file),
                    file.name,
                    dt.isoformat(),
                    dt.year,
                    dt.month,
                    dt.day,
                    width,
                    height,
                    filesize,
                    sha256,
                ),
            )

            added += 1

            if i % 100 == 0:
                conn.commit()

            if i % 500 == 0:
                print(
                    f"{i}/{len(files)} "
                    f"added={added} "
                    f"skipped={skipped}"
                )

        except Exception as e:

            print(
                f"Error processing {file}: {e}"
            )

    conn.commit()

    print()
    print("Done")
    print(f"Added: {added}")
    print(f"Skipped: {skipped}")

    conn.close()


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--photos",
        required=True,
        help="Photo directory",
    )

    parser.add_argument(
        "--db",
        default="photos.db",
        help="SQLite database path",
    )

    args = parser.parse_args()

    index_directory(
        args.photos,
        args.db,
    )