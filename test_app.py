"""Verify authentication, playlist operations, file I/O, and menu workflows."""

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from auth import LOCKOUT_SECONDS, Login, LoginResult
from console import Console
from main import main
from playlist import PlaylistLibrary, Song
from playlist_files import export_playlists, load_playlists


class TestLogin(unittest.TestCase):
    """Exercise the required account and time-based lockout."""

    def test_only_exact_credentials_are_accepted(self) -> None:
        """A successful login resets the failed-attempt count."""
        login = Login()
        self.assertIs(login.attempt("other", "Givemetheykey123"), LoginResult.REJECTED)
        self.assertIs(login.attempt("user123", "givemetheykey123"), LoginResult.REJECTED)
        self.assertIs(login.attempt("user123", "Givemetheykey123"), LoginResult.ACCEPTED)
        self.assertIs(login.attempt("user123", "wrong"), LoginResult.REJECTED)

    def test_lockout_expires_after_five_minutes(self) -> None:
        """Even the correct password is refused until all 300 seconds elapse."""
        now = 100.0
        login = Login(clock=lambda: now)
        for expected in (LoginResult.REJECTED, LoginResult.REJECTED, LoginResult.LOCKED):
            self.assertIs(login.attempt("user123", "wrong"), expected)
        self.assertEqual(login.seconds_until_retry(), 300)
        now += LOCKOUT_SECONDS - 1
        self.assertIs(login.attempt("user123", "Givemetheykey123"), LoginResult.LOCKED)
        self.assertEqual(login.seconds_until_retry(), 1)
        now += 1
        self.assertEqual(login.seconds_until_retry(), 0)
        self.assertIs(login.attempt("user123", "Givemetheykey123"), LoginResult.ACCEPTED)


class TestLibrary(unittest.TestCase):
    """Verify exact edits, duplicate reports, and ordering."""

    def setUp(self) -> None:
        """Give each test two playlists and three song values."""
        self.library = PlaylistLibrary()
        self.road = self.library.create("Road Trip")
        self.focus = self.library.create("focus")
        self.open_road = Song("Open Road", "Mira Blue", "Pop")
        self.after_dark = Song("after dark", "The Signals", "Rock")
        self.other_open_road = Song("Open Road", "The Signals", "Rock")

    def test_edit_and_remove_target_one_occurrence(self) -> None:
        """Editing a repeated song does not edit the other copy."""
        self.road.add_song(self.open_road)
        self.road.add_song(self.open_road)
        self.road.replace_song(1, self.after_dark)
        self.assertEqual(self.road.songs, [self.open_road, self.after_dark])
        self.assertEqual(self.road.remove_song(0), self.open_road)
        self.assertEqual(self.road.songs, [self.after_dark])

    def test_rename_rejects_conflicts_and_preserves_songs(self) -> None:
        """A rejected rename does not change names or playlist content."""
        self.road.add_song(self.open_road)
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.library.rename(self.road, " FOCUS ")
        self.assertIs(self.library.get("road trip"), self.road)
        self.library.rename(self.road, " Long Drives ")
        self.assertIsNone(self.library.find("Road Trip"))
        self.assertIs(self.library.get("long drives"), self.road)
        self.assertEqual(self.road.songs, [self.open_road])

    def test_remove_playlist_leaves_other_copies_intact(self) -> None:
        """Removing a playlist drops it and its entries from the library."""
        for playlist in (self.road, self.focus):
            playlist.add_song(self.open_road)
        self.library.remove(self.road)
        self.assertEqual(self.library.playlists, [self.focus])
        self.assertEqual(self.focus.songs, [self.open_road])
        self.assertEqual(self.library.duplicates(), [])

    def test_duplicate_report_includes_counts_within_and_across_playlists(self) -> None:
        """Case differences match; the same title by a different singer does not."""
        self.road.add_song(self.open_road)
        self.road.add_song(Song(" open ROAD ", "mira blue", "Rock"))
        self.road.add_song(self.other_open_road)
        self.assertEqual(self.library.duplicates(), [(self.open_road, {"Road Trip": 2})])
        self.focus.add_song(self.open_road)
        self.assertEqual(
            self.library.duplicates(), [(self.open_road, {"Road Trip": 2, "focus": 1})]
        )

    def test_sorts_playlists_and_songs_independently(self) -> None:
        """Sorting ignores case and does not move songs between playlists."""
        self.road.add_song(self.open_road)
        self.road.add_song(self.after_dark)
        self.library.sort_playlists()
        self.assertEqual(self.library.playlists, [self.focus, self.road])
        self.assertEqual(self.road.songs, [self.open_road, self.after_dark])
        self.road.sort_songs()
        self.assertEqual(self.road.songs, [self.after_dark, self.open_road])
        self.assertEqual(self.focus.songs, [])

    def test_shuffle_preserves_song_counts_and_other_playlists(self) -> None:
        """Verify the permutation without assuming any particular random order."""
        before = [self.open_road, self.open_road, self.after_dark, self.other_open_road]
        for song in before:
            self.road.add_song(song)
        self.focus.add_song(self.after_dark)
        self.road.shuffle_songs()
        self.assertCountEqual(self.road.songs, before)
        self.assertEqual(self.focus.songs, [self.after_dark])
        with patch("playlist.shuffle") as shuffler:
            self.road.shuffle_songs()
        shuffler.assert_called_once_with(self.road.songs)


class TestFiles(unittest.TestCase):
    """Use temporary files to verify the app's actual import and export formats."""

    def setUp(self) -> None:
        """Give each file test an isolated working directory."""
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_import_groups_names_and_reads_quoted_fields(self) -> None:
        """Accept UTF-8 with a BOM and CSV quoting without losing duplicates."""
        path = self.folder / "mix.csv"
        path.write_text(
            'playlist,title,singer,genre\nRoad,"Hello, Sunday",Mira,Pop\n'
            'road,"Hello, Sunday",Mira,Pop\nFocus,Écho,North,Ambient\n',
            encoding="utf-8-sig",
        )
        library = load_playlists(path)
        self.assertEqual([item.name for item in library.playlists], ["Road", "Focus"])
        self.assertEqual(library.get("Road").songs, [Song("Hello, Sunday", "Mira", "Pop")] * 2)
        self.assertEqual(library.get("Focus").songs, [Song("Écho", "North", "Ambient")])

    def test_import_resolves_optional_mp3_paths_from_csv_folder(self) -> None:
        """An audio path is optional and not relative to the launch directory."""
        path = self.folder / "audio.csv"
        path.write_text(
            "playlist,title,singer,genre,mp3_path\n"
            "Road,Open Road,Mira,Pop,tracks/Open Road.MP3\n"
            "Road,Night Drive,Signals,Rock,\n",
            encoding="utf-8",
        )
        first, second = load_playlists(path).get("Road").songs
        self.assertEqual(first.mp3_path, self.folder / "tracks" / "Open Road.MP3")
        self.assertIsNone(second.mp3_path)

    def test_import_reports_malformed_rows_and_invalid_headers(self) -> None:
        """Bad quoting, missing fields, and blank values are all rejected."""
        path = self.folder / "broken.csv"
        for row in ('Road,"unclosed,Mira,Pop', "Road,Title,Mira", "Road,Title,,Pop"):
            with self.subTest(row=row):
                path.write_text(f"playlist,title,singer,genre\n{row}\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "CSV line 2"):
                    load_playlists(path)
        path.write_text("title,singer,genre\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Expected CSV header"):
            load_playlists(path)

    def test_export_writes_one_line_per_playlist_and_does_not_overwrite(self) -> None:
        """Export includes all three song fields and represents empty playlists."""
        library = PlaylistLibrary()
        library.create("Road").add_song(Song("Écho", "Mira", "Pop"))
        library.create("Focus")
        output = self.folder / "mix.txt"
        export_playlists(output, library)
        expected = ["Road: Écho — Mira (Pop)", "Focus: (empty)"]
        self.assertEqual(output.read_text(encoding="utf-8").splitlines(), expected)
        with self.assertRaises(FileExistsError):
            export_playlists(output, library)
        self.assertEqual(output.read_text(encoding="utf-8").splitlines(), expected)


class TestConsole(unittest.TestCase):
    """Exercise the application's entry point and the real menu dispatcher."""

    def test_mp3_path_survives_edits_and_can_be_played_or_cleared(self) -> None:
        """The menu opens the correct file and never launches missing attachments."""
        console = Console()
        playlist = console.library.create("Road")
        playlist.add_song(Song("Open Road", "Mira", "Pop"))
        with TemporaryDirectory() as folder:
            track = Path(folder) / "my song.mp3"
            track.touch()
            answers = [
                "14", "Road", "Open Road", f'"{track.with_suffix(".wav")}"',
                "14", "Road", "Open Road", "",
                "5", "Road", "Open Road", "Early Start", "", "",
                "15", "Road", "Early Start",
                "14", "Road", "Early Start", "",
                "15", "Road", "Early Start",
                "14", "Road", "Early Start", "CLEAR",
                "15", "Road", "Early Start",
                "14", "Road", "Early Start", str(track.with_name("missing.mp3")),
                "15", "Road", "Early Start", "0",
            ]
            with (
                patch("builtins.input", side_effect=answers),
                patch("console.browse_for_mp3", side_effect=[track, None, None]),
                patch("console.os.startfile", create=True) as opener,
                redirect_stdout(io.StringIO()) as output,
            ):
                console.run()
            # Check the handoff without opening a real media player during tests.
            self.assertEqual(opener.call_count, 2)
            opener.assert_called_with(track)
        self.assertIn("must end in .mp3", output.getvalue())
        self.assertIn("MP3 link unchanged", output.getvalue())
        self.assertIn("Playback cancelled", output.getvalue())
        self.assertIn("MP3 file not found", output.getvalue())

    def test_first_play_browses_once_and_remembers_the_selected_mp3(self) -> None:
        """Playing again in the same session needs no file selection."""
        console = Console()
        playlist = console.library.create("Road")
        playlist.add_song(Song("Open Road", "Mira", "Pop"))
        with TemporaryDirectory() as folder:
            track = Path(folder) / "track.mp3"
            track.touch()
            with (
                patch("builtins.input", side_effect=["15", "Road", "Open Road"] * 2 + ["0"]),
                patch("console.browse_for_mp3", return_value=track) as picker,
                patch("console.os.startfile", create=True) as opener,
                redirect_stdout(io.StringIO()),
            ):
                console.run()
        picker.assert_called_once()
        self.assertEqual(opener.call_count, 2)
        self.assertEqual(playlist.songs[0].mp3_path, track)

    def test_failed_login_never_displays_menu(self) -> None:
        """The app exits from lockout without accepting menu commands."""
        with (
            patch("builtins.input", side_effect=["user123", "user123", "user123", "q"]),
            patch("main.getpass", return_value="wrong"),
            redirect_stdout(io.StringIO()) as output,
        ):
            main()
        self.assertIn("Login locked for five minutes", output.getvalue())
        self.assertNotIn("Import playlists from CSV", output.getvalue())

    def test_import_edit_export_workflow_survives_invalid_input(self) -> None:
        """Recover from a missing file and edit exactly one repeated title."""
        with TemporaryDirectory() as folder:
            path = Path(folder)
            source = Path(__file__).with_name("sample_playlists.csv")
            export = path / "result.txt"
            answers = [
                "user123", "wrong-option", "1", str(path / "missing.csv"),
                "1", str(source), "5", "Road Trip", "ESPRESSO", "2",
                "Taste", "", "", "13", str(export), "0",
            ]
            with (
                patch("builtins.input", side_effect=answers),
                patch("main.getpass", return_value="Givemetheykey123"),
                redirect_stdout(io.StringIO()) as output,
            ):
                main()
            self.assertIn("Choose a number shown", output.getvalue())
            self.assertIn("Could not complete the action", output.getvalue())
            self.assertIn("Imported 3 playlist(s) and 9 song(s)", output.getvalue())
            road = export.read_text(encoding="utf-8").splitlines()[0]
            self.assertIn("Espresso — Sabrina Carpenter (Pop)", road)
            self.assertIn("Taste — Sabrina Carpenter (Pop)", road)
            self.assertNotIn("espresso —", road)

    def test_failed_import_preserves_current_library(self) -> None:
        """A bad row cannot replace existing playlists with a partial import."""
        console = Console()
        existing = console.library.create("Keep")
        with TemporaryDirectory() as folder:
            source = Path(folder) / "broken.csv"
            source.write_text(
                "playlist,title,singer,genre\nRoad,Title,Singer,Pop\nRoad,,Singer,Pop\n",
                encoding="utf-8",
            )
            with (
                patch("builtins.input", side_effect=["1", str(source), "0"]),
                redirect_stdout(io.StringIO()) as output,
            ):
                console.run()
        self.assertIn("CSV line 3", output.getvalue())
        self.assertEqual(console.library.playlists, [existing])
