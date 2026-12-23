import pytest

from lrcstudio.core.lrc import (
    build_synced,
    build_unsynced,
    format_clock,
    format_length,
    format_timestamp,
)


class TestTimeFormatting:
    @pytest.mark.parametrize(
        ("ms", "expected"),
        [
            (0, "00:00.00"),
            (1, "00:00.00"),
            (9, "00:00.00"),
            (10, "00:00.01"),
            (999, "00:00.99"),
            (1000, "00:01.00"),
            (59_999, "00:59.99"),
            (60_000, "01:00.00"),
            (62_345, "01:02.34"),
            (3_599_990, "59:59.99"),
            (3_600_000, "60:00.00"),
            (6_000_000, "100:00.00"),
        ],
    )
    def test_timestamp_truncates_to_centiseconds(self, ms, expected):
        assert format_timestamp(ms) == f"[{expected}]"

    def test_clock_without_centiseconds(self):
        assert format_clock(0, centiseconds=False) == "00:00"
        assert format_clock(999, centiseconds=False) == "00:00"
        assert format_clock(1000, centiseconds=False) == "00:01"
        assert format_clock(61_999, centiseconds=False) == "01:01"
        assert format_clock(3_600_000, centiseconds=False) == "60:00"

    def test_length_uses_seconds(self):
        assert format_length(245_000) == "04:05"
        assert format_length(59_999) == "00:59"

    def test_negative_times_are_rejected(self):
        with pytest.raises(ValueError):
            format_clock(-1)
        with pytest.raises(ValueError):
            format_timestamp(-10)
        with pytest.raises(ValueError):
            format_length(-1)


class TestBuildUnsynced:
    def test_exact_output(self):
        content = build_unsynced(
            "Evidências",
            "Quando eu digo que deixei de te amar\r\n\r\n  É porque eu te amo demais  \n",
        )
        assert content == (
            "[ti:Evidências]\n"
            "Quando eu digo que deixei de te amar\n"
            "É porque eu te amo demais\n"
        )

    def test_output_uses_lf_only_and_ends_with_newline(self):
        content = build_unsynced("Título", "Um\r\nDois")
        assert "\r" not in content
        assert content.endswith("\n")
        assert not content.endswith("\n\n")

    def test_title_is_normalized_in_tag(self):
        content = build_unsynced("  A   Música ] Final  ", "Linha")
        assert content.splitlines()[0] == "[ti:A Música ) Final]"

    def test_requires_title(self):
        with pytest.raises(ValueError, match="título"):
            build_unsynced("   ", "Linha")

    def test_requires_lyrics(self):
        with pytest.raises(ValueError, match="letra"):
            build_unsynced("Título", " \n\t\n")

    def test_bom_is_ignored(self):
        content = build_unsynced("\ufeffTítulo", "\ufeffPrimeira\nSegunda")
        assert content == "[ti:Título]\nPrimeira\nSegunda\n"

    def test_preserves_extra_metadata_but_not_reserved_tags(self):
        content = build_unsynced(
            "Título",
            "Primeira\nSegunda",
            metadata=[
                ("ar", "Artista"),
                ("ti", "Ignorar"),
                ("length", "03:00"),
                ("offset", "+150"),
                ("inválido", "x"),
            ],
        )
        assert content == (
            "[ti:Título]\n"
            "[ar:Artista]\n"
            "[offset:+150]\n"
            "Primeira\n"
            "Segunda\n"
        )


class TestBuildSynced:
    def test_exact_output_with_duration(self):
        content = build_synced(
            "Evidências",
            ["Quando eu digo que deixei de te amar", "É porque eu te amo demais"],
            [1000, 62_345],
            duration_ms=245_000,
        )
        assert content == (
            "[ti:Evidências]\n"
            "[length:04:05]\n"
            "[00:01.00]Quando eu digo que deixei de te amar\n"
            "[01:02.34]É porque eu te amo demais\n"
        )

    def test_duration_optional_or_zero_is_omitted(self):
        no_duration = build_synced("X", ["a"], [0])
        zero_duration = build_synced("X", ["a"], [0], duration_ms=0)
        assert no_duration == zero_duration == "[ti:X]\n[00:00.00]a\n"

    def test_centisecond_rounding_never_produces_100(self):
        content = build_synced("X", ["um", "dois"], [59_999, 60_000])
        assert content.splitlines()[1:] == ["[00:59.99]um", "[01:00.00]dois"]

    def test_equal_timestamps_are_allowed(self):
        content = build_synced("X", ["a", "b"], [1500, 1500])
        assert "[00:01.50]a\n[00:01.50]b\n" in content

    def test_lines_are_trimmed(self):
        content = build_synced("X", ["  a  ", "\tb\t"], [0, 1000])
        assert content.endswith("[00:00.00]a\n[00:01.00]b\n")

    def test_requires_title(self):
        with pytest.raises(ValueError, match="título"):
            build_synced("", ["a"], [0])

    def test_requires_lines(self):
        with pytest.raises(ValueError, match="letra"):
            build_synced("X", [], [])

    def test_rejects_blank_line(self):
        with pytest.raises(ValueError, match="linha vazia"):
            build_synced("X", ["a", "   "], [0, 1000])

    def test_rejects_timestamp_count_mismatch(self):
        with pytest.raises(ValueError, match="exatamente um tempo"):
            build_synced("X", ["a", "b"], [0])
        with pytest.raises(ValueError, match="exatamente um tempo"):
            build_synced("X", ["a"], [0, 1000])

    def test_rejects_missing_timestamp(self):
        with pytest.raises(ValueError, match="marcados"):
            build_synced("X", ["a"], [None])  # type: ignore[list-item]

    def test_rejects_negative_timestamp(self):
        with pytest.raises(ValueError, match="negativos"):
            build_synced("X", ["a"], [-1])

    def test_rejects_backwards_timestamps(self):
        with pytest.raises(ValueError, match="ordem crescente"):
            build_synced("X", ["a", "b"], [2000, 1999])

    def test_rejects_negative_duration(self):
        with pytest.raises(ValueError, match="duração"):
            build_synced("X", ["a"], [0], duration_ms=-1)

    def test_long_track_minutes_can_exceed_59(self):
        content = build_synced("X", ["a"], [3_600_000], duration_ms=3_660_000)
        assert "[length:61:00]" in content
        assert "[60:00.00]a" in content

    def test_unicode_and_special_characters(self):
        content = build_synced("Coração 🎵", ["¿Qué pasó?", "[Refrão]"], [500, 1500])
        assert content == (
            "[ti:Coração 🎵]\n"
            "[00:00.50]¿Qué pasó?\n"
            "[00:01.50][Refrão]\n"
        )

    def test_metadata_is_kept_before_length(self):
        content = build_synced(
            "Título",
            ["a"],
            [1000],
            duration_ms=90_000,
            metadata=[("ar", "Artista"), ("al", "Álbum"), ("length", "00:01")],
        )
        assert content == (
            "[ti:Título]\n"
            "[ar:Artista]\n"
            "[al:Álbum]\n"
            "[length:01:30]\n"
            "[00:01.00]a\n"
        )
