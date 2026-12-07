#!/usr/bin/env python3

from pathlib import Path
from datetime import datetime
from PIL import Image
import sqlite3
import hashlib
import argparse
import re
import cv2


IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".heic",
    ".tif",
    ".tiff",
}

VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".avi",
    ".mkv",
    ".3gp",
    ".m4v",
    ".webm",
}

MEDIA_EXTENSIONS = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS

DEFAULT_DATETIME = datetime(1970, 1, 1)

UNPARSED_FILES = []


def compute_hash(path, chunk_size=1024 * 1024):
    sha = hashlib.sha256()

    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            sha.update(chunk)

    return sha.hexdigest()


def get_filename_datetime(path):
    """
    Extract datetime from common image/video filename patterns.
    """

    filename = path.name

    patterns = [
        # BURST20180926180850
        (
            re.compile(r"BURST(\d{14})"),
            lambda m: datetime.strptime(
                m.group(1),
                "%Y%m%d%H%M%S",
            ),
        ),

        # IMG_20151209_213947.jpg
        (
            re.compile(r"IMG_(\d{8})_(\d{6})"),
            lambda m: datetime.strptime(
                m.group(1) + m.group(2),
                "%Y%m%d%H%M%S",
            ),
        ),

        # VID_20220514_183015.mp4
        (
            re.compile(r"VID_(\d{8})_(\d{6})"),
            lambda m: datetime.strptime(
                m.group(1) + m.group(2),
                "%Y%m%d%H%M%S",
            ),
        ),

        # MVIMG_20210902_174455.jpg
        (
            re.compile(r"MVIMG_(\d{8})_(\d{6})"),
            lambda m: datetime.strptime(
                m.group(1) + m.group(2),
                "%Y%m%d%H%M%S",
            ),
        ),

        # PXL_20220617_142533123.jpg
        (
            re.compile(r"PXL_(\d{8})_(\d{6})"),
            lambda m: datetime.strptime(
                m.group(1) + m.group(2),
                "%Y%m%d%H%M%S",
            ),
        ),

        # IMG-20170107-WA0019.jpg
        (
            re.compile(r"IMG-(\d{8})-"),
            lambda m: datetime.strptime(
                m.group(1),
                "%Y%m%d",
            ),
        ),

        (
            re.compile(r"(?<!\d)(\d{13})(?:_\d+)?"),
            lambda m: datetime.fromtimestamp(
                int(m.group(1)) / 1000
            ),
        ),

        # Any 14-digit timestamp
        (
            re.compile(r"(\d{14})"),
            lambda m: datetime.strptime(
                m.group(1),
                "%Y%m%d%H%M%S",
            ),
        ),

        # Any standalone 8-digit date
        (
            re.compile(r"(?<!\d)(\d{8})(?!\d)"),
            lambda m: datetime.strptime(
                m.group(1),
                "%Y%m%d",
            ),
        ),

        # 2012-03-14-085.jpg
        (
            re.compile(r"(\d{4}-\d{2}-\d{2})"),
            lambda m: datetime.strptime(
                m.group(1),
                "%Y-%m-%d",
            ),
        ),
    ]

    for pattern, parser in patterns:
        match = pattern.search(filename)

        if match:
            try:
                return parser(match)
            except Exception:
                pass

    UNPARSED_FILES.append(str(path))
    return DEFAULT_DATETIME


def get_media_size(path):
    suffix = path.suffix.lower()

    # Images
    if suffix in IMAGE_EXTENSIONS:
        try:
            with Image.open(path) as img:
                return img.width, img.height
        except Exception:
            return None, None

    # Videos
    if suffix in VIDEO_EXTENSIONS:
        try:
            cap = cv2.VideoCapture(str(path))

            if not cap.isOpened():
                return None, None

            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            cap.release()

            return width, height

        except Exception:
            return None, None

    return None, None


def init_db(conn):
    conn.execute("PRAGMA journal_mode=WAL")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS photos (
            id INTEGER PRIMARY KEY,
            path TEXT UNIQUE NOT NULL,
            filename TEXT NOT NULL,
            media_type TEXT,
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

    try:
        init_db(conn)

        root = Path(photo_directory)

        files = {
            p
            for p in root.rglob("*")
            if p.is_file() and p.suffix.lower() in MEDIA_EXTENSIONS
        }

        files = sorted(files)

        print(f"Found {len(files)} media files")

        added = 0
        skipped = 0

        for i, file in enumerate(files, start=1):

            if already_indexed(conn, file):
                skipped += 1
                continue

            try:
                dt = get_filename_datetime(file)

                width, height = get_media_size(file)

                filesize = file.stat().st_size

                sha256 = compute_hash(file)

                media_type = (
                    "video"
                    if file.suffix.lower() in VIDEO_EXTENSIONS
                    else "image"
                )

                conn.execute(
                    """
                    INSERT INTO photos
                    (
                        path,
                        filename,
                        media_type,
                        timestamp,
                        year,
                        month,
                        day,
                        width,
                        height,
                        filesize,
                        sha256
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(file),
                        file.name,
                        media_type,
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

                if added % 100 == 0:
                    conn.commit()

                if i % 500 == 0:
                    print(
                        f"{i}/{len(files)} "
                        f"added={added} "
                        f"skipped={skipped}"
                    )

            except Exception as e:
                print(f"Error processing {file}: {e}")

        conn.commit()

        print()
        print("Done")
        print(f"Added: {added}")
        print(f"Skipped: {skipped}")

        if UNPARSED_FILES:

            report_path = Path("unparsed_files.txt")

            with open(report_path, "w", encoding="utf-8") as f:
                for file in sorted(UNPARSED_FILES):
                    f.write(file + "\n")

            print()
            print(
                f"Could not determine timestamps for "
                f"{len(UNPARSED_FILES)} files."
            )

            print(
                f"List written to: "
                f"{report_path.resolve()}"
            )

    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--photos",
        required=True,
        help="Media directory",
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