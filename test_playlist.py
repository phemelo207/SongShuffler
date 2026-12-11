"""Starter tests for playlist creation and adding songs."""

import unittest

from playlist import Playlist, Song


class TestPlaylist(unittest.TestCase):
    """Check how playlists store songs and handle blank names."""

    def test_add_song_preserves_order_and_duplicates(self) -> None:
        """Adding the same song again must not discard either occurrence."""
        playlist = Playlist("Road Trip")
        first = Song("Open Road", "Mira Blue", "Pop")
        second = Song("Night Drive", "The Signals", "Rock")

        playlist.add_song(first)
        playlist.add_song(second)
        playlist.add_song(first)

        self.assertEqual(playlist.songs, [first, second, first])

    def test_playlists_do_not_share_songs(self) -> None:
        """Adding a song to one playlist must leave another unchanged."""
        first = Playlist("Road Trip")
        second = Playlist("Study")

        first.add_song(Song("Open Road", "Mira Blue", "Pop"))

        self.assertEqual(second.songs, [])

    def test_blank_playlist_name_is_rejected(self) -> None:
        """Whitespace alone is not a playlist name."""
        with self.assertRaisesRegex(ValueError, "Playlist name"):
            Playlist("  ")


class TestSong(unittest.TestCase):
    """Check validation of the three required song fields."""

    def test_blank_song_field_is_rejected(self) -> None:
        """Each song field is required independently of the other two."""
        valid_fields = {"title": "Open Road", "singer": "Mira Blue", "genre": "Pop"}
        for field_name in valid_fields:
            with self.subTest(field=field_name):
                fields = {**valid_fields, field_name: " "}
                with self.assertRaisesRegex(ValueError, field_name.capitalize()):
                    Song(**fields)
