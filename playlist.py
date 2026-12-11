"""In-memory song and playlist models for SongShuffler."""

from dataclasses import dataclass, field
from pathlib import Path
from random import shuffle


def clean_text(value: str, label: str) -> str:
    """Trim a field and reject blank values and terminal control characters."""
    value = value.strip()
    if not value:
        raise ValueError(f"{label} cannot be blank.")
    if not value.isprintable():
        raise ValueError(f"{label} must contain only printable characters.")
    return value


@dataclass(frozen=True)
class Song:
    """A song's metadata and optional local MP3 path."""

    title: str
    singer: str
    genre: str
    mp3_path: Path | None = None

    def __post_init__(self) -> None:
        """Normalize the display text while keeping each song immutable."""
        # A frozen song can be cleaned during setup but cannot be edited in place later.
        for name in ("title", "singer", "genre"):
            object.__setattr__(self, name, clean_text(getattr(self, name), name.title()))
        if self.mp3_path is not None and self.mp3_path.suffix.casefold() != ".mp3":
            raise ValueError("The audio path must end in .mp3.")

    @property
    def identity(self) -> tuple[str, str]:
        """Match recordings by title and singer regardless of letter case."""
        # Genre and file path can differ without making this a different song.
        return self.title.casefold(), self.singer.casefold()

    def describe(self) -> str:
        """Format the song for both console display and text export."""
        return f"{self.title} — {self.singer} ({self.genre})"


@dataclass
class Playlist:
    """A named collection that keeps songs in their current order."""

    name: str
    # Give each playlist its own list so adding a song doesn't affect other playlists.
    songs: list[Song] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        """Require a non-blank name when creating a playlist."""
        self.name = clean_text(self.name, "Playlist name")

    def add_song(self, song: Song) -> None:
        """Append a song, keeping duplicates available for later reporting."""
        self.songs.append(song)

    def replace_song(self, index: int, song: Song) -> None:
        """Replace one occurrence at a zero-based position."""
        self.songs[index] = song

    def remove_song(self, index: int) -> Song:
        """Remove and return one occurrence at a zero-based position."""
        return self.songs.pop(index)

    def sort_songs(self) -> None:
        """Sort songs by title, ignoring case."""
        self.songs.sort(key=lambda song: song.title.casefold())

    def shuffle_songs(self) -> None:
        """Shuffle only the songs that belong to this playlist."""
        shuffle(self.songs)


@dataclass
class PlaylistLibrary:
    """Manage an ordered collection of uniquely named playlists."""

    playlists: list[Playlist] = field(default_factory=list, init=False)

    def find(self, name: str) -> Playlist | None:
        """Return a playlist by name, ignoring case and surrounding spaces."""
        key = name.strip().casefold()
        return next((item for item in self.playlists if item.name.casefold() == key), None)

    def get(self, name: str) -> Playlist:
        """Return the selected playlist or explain why it could not be found."""
        playlist = self.find(name)
        if playlist is None:
            raise ValueError(f"No playlist named {name!r}.")
        return playlist

    def create(self, name: str) -> Playlist:
        """Add an empty playlist, requiring a unique name."""
        playlist = Playlist(name)
        if self.find(playlist.name) is not None:
            raise ValueError(f"A playlist named {playlist.name!r} already exists.")
        self.playlists.append(playlist)
        return playlist

    def rename(self, playlist: Playlist, new_name: str) -> None:
        """Rename a playlist without changing its songs or position."""
        name = clean_text(new_name, "Playlist name")
        existing = self.find(name)
        if existing is not None and existing is not playlist:
            raise ValueError(f"A playlist named {name!r} already exists.")
        playlist.name = name

    def remove(self, playlist: Playlist) -> None:
        """Remove the whole playlist without affecting other playlists."""
        self.playlists.remove(playlist)

    def sort_playlists(self) -> None:
        """Sort playlists by name, leaving song order unchanged."""
        self.playlists.sort(key=lambda playlist: playlist.name.casefold())

    def duplicates(self) -> list[tuple[Song, dict[str, int]]]:
        """Return repeated songs with counts in every affected playlist."""
        # Keep the first spelling for display and count each match by playlist name.
        occurrences: dict[tuple[str, str], tuple[Song, dict[str, int]]] = {}
        for playlist in self.playlists:
            for song in playlist.songs:
                _, counts = occurrences.setdefault(song.identity, (song, {}))
                counts[playlist.name] = counts.get(playlist.name, 0) + 1
        # A duplicate can be two copies in one playlist or one copy in each of two.
        return [entry for entry in occurrences.values() if sum(entry[1].values()) > 1]
