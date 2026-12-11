"""Read song selections, metadata, and file paths from the console."""

from pathlib import Path

from playlist import Playlist, Song


def read_song(current: Song | None = None) -> Song:
    """Read all three fields, keeping existing values on empty edit inputs."""
    if current is None:
        return Song(input("Title: "), input("Singer: "), input("Genre: "))
    print("Press Enter to keep an existing value.")
    # Editing song details creates a replacement and carries over the MP3 link.
    return Song(
        input(f"Title [{current.title}]: ") or current.title,
        input(f"Singer [{current.singer}]: ") or current.singer,
        input(f"Genre [{current.genre}]: ") or current.genre,
        current.mp3_path,
    )


def choose_song(playlist: Playlist) -> int:
    """Find a song by title and disambiguate repeated titles by number."""
    if not playlist.songs:
        raise ValueError(f"{playlist.name!r} is empty.")
    for song in playlist.songs:
        print(f"  - {song.describe()}")
    title = input("Song title: ").strip().casefold()
    matches = [
        index for index, song in enumerate(playlist.songs)
        if song.title.casefold() == title
    ]
    if not matches:
        raise ValueError("No song with that title in this playlist.")
    if len(matches) == 1:
        return matches[0]

    # Map the displayed numbers back to positions in the original playlist.
    choices = {}
    for number, index in enumerate(matches, start=1):
        choices[str(number)] = index
        print(f"{number}. {playlist.songs[index].describe()}")
    choice = input("Choose a matching song number: ").strip()
    if choice not in choices:
        raise ValueError("Choose a number shown in the matching songs.")
    return choices[choice]


def read_path(label: str) -> Path:
    """Read a file path, accepting the quotes added by Windows Copy as path."""
    value = read_path_text(label)
    if not value:
        raise ValueError("A file path is required.")
    return Path(value).expanduser()


def read_path_text(label: str) -> str:
    """Read path text, stripping a pair of surrounding quotes if present."""
    value = input(f"{label}: ").strip()
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    return value


def confirm(question: str) -> bool:
    """Require an explicit affirmative response before discarding data."""
    return input(f"{question} [y/N]: ").strip().casefold() in {"y", "yes"}


def browse_for_mp3() -> Path | None:
    """Open the system file picker and return None if the user cancels."""
    try:
        from tkinter import TclError, Tk, filedialog
    except ImportError as error:
        raise OSError("File picker unavailable. Use option 14 to paste an MP3 path.") from error

    window = None
    try:
        window = Tk()
        window.withdraw()
        selected = filedialog.askopenfilename(
            parent=window,
            title="Choose an MP3 to play",
            filetypes=[("MP3 audio", "*.mp3")],
        )
    except TclError as error:
        raise OSError("File picker unavailable. Use option 14 to paste an MP3 path.") from error
    finally:
        if window is not None:
            window.destroy()
    return Path(selected) if selected else None
