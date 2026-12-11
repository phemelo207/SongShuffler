"""Read playlist CSV files and write human-readable playlist exports."""

import csv
from pathlib import Path

from playlist import PlaylistLibrary, Song

CSV_HEADER = ["playlist", "title", "singer", "genre"]
CSV_AUDIO_HEADER = [*CSV_HEADER, "mp3_path"]


def load_playlists(path: Path) -> PlaylistLibrary:
    """Parse an entire UTF-8 CSV before returning a replacement library."""
    library = PlaylistLibrary()
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.reader(source, strict=True)
        try:
            # Older CSV files still work without the optional MP3 column.
            header = [field.strip().casefold() for field in next(rows, [])]
            if header not in (CSV_HEADER, CSV_AUDIO_HEADER):
                raise ValueError("Expected CSV header: playlist,title,singer,genre (optional: mp3_path).")
            for row in rows:
                if not row:
                    continue
                try:
                    if len(row) != len(header):
                        raise ValueError(f"Expected {len(header)} fields to match the header.")
                    name, title, singer, genre, *audio = row
                    audio_value = audio[0].strip() if audio else ""
                    # Relative audio paths belong to the CSV's folder, not the launch folder.
                    mp3_path = path.absolute().parent / audio_value if audio_value else None
                    song = Song(title, singer, genre, mp3_path)
                    # Multiple rows with the same playlist name share one playlist.
                    playlist = library.find(name)
                    if playlist is None:
                        playlist = library.create(name)
                    playlist.add_song(song)
                except ValueError as error:
                    raise ValueError(f"CSV line {rows.line_num}: {error}") from error
        except csv.Error as error:
            raise ValueError(f"CSV line {rows.line_num}: {error}") from error
    return library


def export_playlists(path: Path, library: PlaylistLibrary) -> None:
    """Write one UTF-8 line per playlist without overwriting existing files."""
    # "x" creates a new file and refuses to overwrite an existing export.
    with path.open("x", encoding="utf-8") as target:
        for playlist in library.playlists:
            songs = "; ".join(song.describe() for song in playlist.songs)
            print(f"{playlist.name}: {songs or '(empty)'}", file=target)
