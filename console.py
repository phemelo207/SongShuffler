"""Display the playlist menu and run the selected actions."""

import os
from dataclasses import replace
from pathlib import Path

from console_input import browse_for_mp3, choose_song, confirm, read_path, read_path_text, read_song
from playlist import Playlist, PlaylistLibrary
from playlist_files import export_playlists, load_playlists


class Console:
    """Translate menu choices and user input into playlist operations."""

    def __init__(self) -> None:
        """Start with no playlists until the user creates or imports them."""
        self.library = PlaylistLibrary()

    def run(self) -> None:
        """Dispatch menu actions and let users recover from expected errors."""
        # Use the same list of choices to print the menu and run the selected action.
        actions = {
            "1": ("Import playlists from CSV", self.import_file),
            "2": ("List playlists and songs", self.show_playlists),
            "3": ("Create playlist", self.create_playlist),
            "4": ("Add song", self.add_song),
            "5": ("Edit song", self.edit_song),
            "6": ("Remove song", self.remove_song),
            "7": ("Rename playlist", self.rename_playlist),
            "8": ("Remove playlist", self.remove_playlist),
            "9": ("Find duplicate songs", self.show_duplicates),
            "10": ("Sort playlists by name", self.sort_playlists),
            "11": ("Sort songs by title", self.sort_songs),
            "12": ("Shuffle songs", self.shuffle_songs),
            "13": ("Export playlists to text", self.export_file),
            "14": ("Choose or clear a song's MP3 file", self.set_mp3_path),
            "15": ("Play song (Windows media player)", self.play_song),
        }
        menu = "\n".join(f"{number}. {label}" for number, (label, _) in actions.items())
        while True:
            print(f"\n{menu}\n0. Exit")
            choice = input("Choose an option: ").strip()
            if choice == "0":
                return
            if choice not in actions:
                print("Choose a number shown on the menu.")
                continue
            _, action = actions[choice]
            try:
                action()
            except (OSError, ValueError) as error:
                # A bad input or file should send the user back to the menu, not exit.
                print(f"Could not complete the action: {error}")

    def import_file(self) -> None:
        """Replace the current collection only after a successful import."""
        path = read_path("CSV file")
        # Read and validate the whole file before replacing the current playlists.
        imported = load_playlists(path)
        if self.library.playlists and not confirm("Replace the current playlists?"):
            print("Import cancelled.")
            return
        self.library = imported
        songs = sum(len(playlist.songs) for playlist in imported.playlists)
        print(f"Imported {len(imported.playlists)} playlist(s) and {songs} song(s).")

    def show_playlists(self) -> None:
        """Display playlists and songs in their current order."""
        if not self.library.playlists:
            print("No playlists yet. Import a CSV or create a playlist.")
            return
        for playlist in self.library.playlists:
            print(f"{playlist.name} ({len(playlist.songs)} songs)")
            for song in playlist.songs:
                print(f"  - {song.describe()}")

    def create_playlist(self) -> None:
        """Create an empty playlist that can receive songs immediately."""
        playlist = self.library.create(input("Playlist name: "))
        print(f"Created {playlist.name!r}.")

    def choose_playlist(self) -> Playlist:
        """Show the available names and return the one the user specifies."""
        if not self.library.playlists:
            raise ValueError("Import or create a playlist first.")
        names = ", ".join(playlist.name for playlist in self.library.playlists)
        print(f"Playlists: {names}")
        return self.library.get(input("Playlist name: "))

    def add_song(self) -> None:
        """Add a new song to the named playlist."""
        playlist = self.choose_playlist()
        playlist.add_song(read_song())
        print(f"Added song to {playlist.name!r}.")

    def edit_song(self) -> None:
        """Validate the replacement before changing the selected occurrence."""
        playlist = self.choose_playlist()
        index = choose_song(playlist)
        playlist.replace_song(index, read_song(playlist.songs[index]))
        print("Song updated.")

    def remove_song(self) -> None:
        """Remove only the occurrence selected by the user."""
        playlist = self.choose_playlist()
        song = playlist.remove_song(choose_song(playlist))
        print(f"Removed {song.title!r} from {playlist.name!r}.")

    def rename_playlist(self) -> None:
        """Rename the selected playlist while preserving its songs."""
        playlist = self.choose_playlist()
        self.library.rename(playlist, input("New name: "))
        print(f"Playlist renamed to {playlist.name!r}.")

    def remove_playlist(self) -> None:
        """Ask before removing a playlist and its songs."""
        playlist = self.choose_playlist()
        if confirm(f"Remove {playlist.name!r} and its {len(playlist.songs)} song(s)?"):
            self.library.remove(playlist)
            print("Playlist removed.")
        else:
            print("Removal cancelled.")

    def show_duplicates(self) -> None:
        """Display each duplicated song and every affected playlist."""
        duplicates = self.library.duplicates()
        if not duplicates:
            print("No duplicate songs found.")
            return
        for song, counts in duplicates:
            locations = ", ".join(f"{name} ({count})" for name, count in counts.items())
            print(f"{song.title} — {song.singer}: {locations}")

    def sort_playlists(self) -> None:
        """Sort the collection and display the resulting order."""
        self.library.sort_playlists()
        self.show_playlists()

    def sort_songs(self) -> None:
        """Sort each playlist's songs independently and show the result."""
        for playlist in self.library.playlists:
            playlist.sort_songs()
        self.show_playlists()

    def shuffle_songs(self) -> None:
        """Shuffle each playlist independently and show the result."""
        for playlist in self.library.playlists:
            playlist.shuffle_songs()
        self.show_playlists()

    def export_file(self) -> None:
        """Write the current collection to a new text file."""
        if not self.library.playlists:
            raise ValueError("There are no playlists to export.")
        path = read_path("New text file")
        export_playlists(path, self.library)
        print(f"Exported playlists to {path}.")

    def set_mp3_path(self) -> None:
        """Attach an MP3 path or clear it without changing the song's metadata."""
        playlist = self.choose_playlist()
        index = choose_song(playlist)
        song = playlist.songs[index]
        print(f"Current MP3 path: {song.mp3_path or '(none)'}")
        value = read_path_text("Press Enter to browse, paste a path, or type CLEAR to unlink")
        if not value:
            path = browse_for_mp3()
            if path is None:
                print("No file selected. MP3 link unchanged.")
                return
        else:
            path = None if value.casefold() == "clear" else Path(value).absolute()
        playlist.replace_song(index, replace(song, mp3_path=path))
        print("MP3 path saved for this session." if path is not None else "MP3 path cleared.")

    def play_song(self) -> None:
        """Open the selected MP3 in the default Windows media player."""
        playlist = self.choose_playlist()
        index = choose_song(playlist)
        song = playlist.songs[index]
        path = song.mp3_path
        if path is None:
            print("Choose the MP3 for this song in the file picker.")
            path = browse_for_mp3()
            if path is None:
                print("No file selected. Playback cancelled.")
                return
            song = replace(song, mp3_path=path)
        if not path.is_file():
            raise FileNotFoundError(f"MP3 file not found: {path}. Use option 14 to choose a new file.")
        if not hasattr(os, "startfile"):
            raise OSError("Opening the default media player is supported on Windows only.")
        # Windows opens its default MP3 player; playback is controlled there.
        os.startfile(path.absolute())
        # Remember a newly picked file only after Windows accepts it.
        playlist.replace_song(index, song)
        print(f"Opened {song.title!r} in your default media player.")
