from lrcstudio.core.lyrics import (
    ensure_lrc_extension,
    filename_for_title,
    safe_filename_base,
    split_lyrics,
    title_for_tag,
)


class TestSplitLyrics:
    def test_handles_lf_crlf_and_lone_cr(self):
        text = "Linha 1\r\nLinha 2\rLinha 3\nLinha 4"
        assert split_lyrics(text) == ["Linha 1", "Linha 2", "Linha 3", "Linha 4"]

    def test_skips_blank_and_whitespace_only_lines(self):
        text = "\n  Primeira  \n   \n\t\nSegunda\n\n"
        assert split_lyrics(text) == ["Primeira", "Segunda"]

    def test_trims_each_line_but_keeps_inner_spacing(self):
        assert split_lyrics("  um   dois  ") == ["um   dois"]

    def test_ignores_utf8_bom(self):
        assert split_lyrics("\ufeff[ti:Algo]\nLetra") == ["[ti:Algo]", "Letra"]

    def test_empty_input(self):
        assert split_lyrics("") == []
        assert split_lyrics(" \r\n \t ") == []

    def test_keeps_unicode_and_punctuation(self):
        text = "Coração — ação, não ilusão!\n¿Qué pasó? 🎵"
        assert split_lyrics(text) == ["Coração — ação, não ilusão!", "¿Qué pasó? 🎵"]


class TestTitleForTag:
    def test_collapses_whitespace(self):
        assert title_for_tag("  Minha   música \n favorita ") == "Minha música favorita"

    def test_replaces_closing_bracket(self):
        assert title_for_tag("Título ] estranho") == "Título ) estranho"

    def test_empty(self):
        assert title_for_tag("   ") == ""


class TestSafeFilename:
    def test_keeps_accents_and_spaces(self):
        assert filename_for_title("Evidências") == "Evidências.lrc"
        assert filename_for_title("Coração de Papel") == "Coração de Papel.lrc"

    def test_replaces_windows_forbidden_characters(self):
        raw = '  A/B:C?D*E"F<G>H|I  '
        assert safe_filename_base(raw) == "A B C D E F G H I"

    def test_removes_trailing_dots_and_spaces(self):
        assert safe_filename_base("Música...   ") == "Música"
        assert safe_filename_base("  ..  ") == "sem-titulo"

    def test_empty_uses_fallback(self):
        assert safe_filename_base("") == "sem-titulo"
        assert filename_for_title("   ") == "sem-titulo.lrc"
        assert safe_filename_base("///", fallback="track") == "track"

    def test_reserved_device_names_get_prefix(self):
        assert safe_filename_base("CON") == "_CON"
        assert safe_filename_base("con") == "_con"
        assert safe_filename_base("PRN.txt") == "_PRN.txt"
        assert safe_filename_base("COM1") == "_COM1"
        assert safe_filename_base("LPT9") == "_LPT9"
        assert safe_filename_base("CONSOLE") == "CONSOLE"

    def test_long_titles_are_truncated(self):
        title = "A" * 150
        result = safe_filename_base(title)
        assert len(result) == 100
        assert result == "A" * 100

    def test_truncation_does_not_leave_trailing_dot(self):
        title = "B" * 99 + ". resto"
        result = safe_filename_base(title)
        assert result == "B" * 99
        assert not result.endswith(" ")

    def test_reserved_check_happens_after_truncation(self):
        # "CON" followed by enough dots would become a reserved name if trailing dots remained.
        assert safe_filename_base("CON.   .") == "_CON"

    def test_lone_dot_is_treated_as_empty(self):
        assert safe_filename_base(".") == "sem-titulo"
        assert safe_filename_base("...") == "sem-titulo"


class TestEnsureExtension:
    def test_appends_when_missing(self):
        assert ensure_lrc_extension(r"C:\Music\Evidências") == r"C:\Music\Evidências.lrc"

    def test_keeps_existing_extension_case_insensitively(self):
        assert ensure_lrc_extension("song.lrc") == "song.lrc"
        assert ensure_lrc_extension("song.LRC") == "song.LRC"

    def test_other_extension_gets_lrc_appended(self):
        assert ensure_lrc_extension("song.txt") == "song.txt.lrc"

    def test_path_with_dots_in_folder(self):
        assert ensure_lrc_extension(r"C:\pasta.com\song") == r"C:\pasta.com\song.lrc"
