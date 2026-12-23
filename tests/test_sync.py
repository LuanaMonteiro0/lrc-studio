import pytest

from lrcstudio.core.sync import InvalidTimeOrderError, SyncError, SyncSession


LINES = ["Primeira", "Segunda", "Terceira"]


class TestInitialState:
    def test_starts_empty(self):
        session = SyncSession(LINES)
        assert session.lines == tuple(LINES)
        assert session.times == ()
        assert session.marked_count == 0
        assert session.remaining == 3
        assert session.next_index == 0
        assert not session.is_complete
        assert session.marks_for_export() == [None, None, None]

    def test_empty_lines_is_never_complete(self):
        session = SyncSession([])
        assert session.remaining == 0
        assert not session.is_complete
        assert "letra" in session.block_reason(0)

    def test_marks_cannot_be_made_without_lines(self):
        session = SyncSession([])
        with pytest.raises(SyncError):
            session.mark(0)


class TestMarking:
    def test_marks_in_order_and_returns_index(self):
        session = SyncSession(LINES)
        assert session.mark(1000) == 0
        assert session.mark(2500) == 1
        assert session.times == (1000, 2500)
        assert session.next_index == 2
        assert session.marked_count == 2
        assert session.remaining == 1
        assert session.marks_for_export() == [1000, 2500, None]

    def test_equal_times_are_allowed(self):
        session = SyncSession(LINES)
        session.mark(1000)
        assert session.can_mark(1000)
        assert session.mark(1000) == 1
        assert session.times == (1000, 1000)

    def test_completing(self):
        session = SyncSession(LINES)
        for ms in (0, 1000, 2000):
            session.mark(ms)
        assert session.is_complete
        assert session.remaining == 0
        assert session.next_index == 3
        assert session.marks_for_export() == [0, 1000, 2000]
        assert "já foram marcados" in session.block_reason(3000)

    def test_marking_after_complete_fails(self):
        session = SyncSession(["a"])
        session.mark(0)
        assert not session.can_mark(1000)
        with pytest.raises(SyncError, match="já foram marcados"):
            session.mark(1000)

    def test_negative_time_fails(self):
        session = SyncSession(["a"])
        assert not session.can_mark(-1)
        with pytest.raises(SyncError, match="negativo"):
            session.mark(-1)

    def test_backwards_time_fails_with_details(self):
        session = SyncSession(LINES)
        session.mark(2000)
        assert not session.can_mark(1999)
        reason = session.block_reason(1999)
        assert reason is not None
        assert "00:01.99" in reason and "00:02.00" in reason
        with pytest.raises(InvalidTimeOrderError) as info:
            session.mark(1999)
        assert info.value.current_ms == 1999
        assert info.value.last_ms == 2000
        assert session.times == (2000,)

    def test_can_mark_at_same_or_later_time(self):
        session = SyncSession(LINES)
        session.mark(2000)
        assert session.can_mark(2000)
        assert session.can_mark(2001)


class TestExistingMarks:
    def test_loads_existing_marks_and_can_undo_last(self):
        session = SyncSession(LINES, times=[1000, 2000, 3000])
        assert session.times == (1000, 2000, 3000)
        assert session.marked_count == 3
        assert session.is_complete is True
        with pytest.raises(SyncError):
            session.mark(4000)
        assert session.undo() == 2
        assert session.times == (1000, 2000)
        assert session.next_index == 2

    def test_rejects_invalid_loaded_times(self):
        with pytest.raises(SyncError):
            SyncSession(LINES, times=[1000, 2000, 3000, 4000])
        with pytest.raises(SyncError):
            SyncSession(LINES, times=[-1])
        with pytest.raises(SyncError):
            SyncSession(LINES, times=[2000, 1000])

    def test_set_time_updates_only_selected_and_respects_neighbours(self):
        session = SyncSession(LINES, times=[1000, 2000, 3000])
        session.set_time(1, 2500)
        assert session.times == (1000, 2500, 3000)

        # Equal timestamps are allowed, and bounds are inclusive.
        session.set_time(1, 3000)
        session.set_time(1, 1000)
        assert session.times == (1000, 1000, 3000)

        before = session.update_block_reason(1, 999)
        assert before is not None and "anterior ao verso anterior" in before
        after = session.update_block_reason(1, 3001)
        assert after is not None and "posterior ao próximo verso" in after
        with pytest.raises(SyncError):
            session.set_time(1, 3001)
        assert session.times == (1000, 1000, 3000)

        # First and last verses only have one neighbour to respect.
        session.set_time(0, 0)
        session.set_time(2, 9000)
        assert session.times == (0, 1000, 9000)

    def test_set_time_requires_marked_verse(self):
        session = SyncSession(LINES, times=[1000])
        assert session.update_block_reason(1, 2000) is not None
        with pytest.raises(SyncError):
            session.set_time(1, 2000)
        with pytest.raises(SyncError):
            session.set_time(3, 2000)
        with pytest.raises(SyncError):
            session.set_time(-1, 2000)

    def test_clear_from_keeps_prefix(self):
        session = SyncSession(LINES, times=[1000, 2000, 3000])
        assert session.clear_from(1) == 2
        assert session.times == (1000,)
        assert session.next_index == 1
        assert session.marks_for_export() == [1000, None, None]
        assert session.clear_from(2) == 0
        assert session.clear_from(1) == 0
        with pytest.raises(SyncError):
            session.clear_from(-1)


class TestUndoAndReset:
    def test_undo_removes_only_the_last_mark(self):
        session = SyncSession(LINES)
        session.mark(1000)
        session.mark(2000)
        assert session.undo() == 1
        assert session.times == (1000,)
        assert session.next_index == 1
        assert not session.is_complete

    def test_undo_returns_none_when_empty(self):
        assert SyncSession(LINES).undo() is None

    def test_undo_then_mark_at_earlier_time_than_removed_is_allowed(self):
        session = SyncSession(LINES)
        session.mark(1000)
        session.mark(5000)
        session.undo()
        assert session.mark(3000) == 1
        assert session.times == (1000, 3000)

    def test_reset_keeps_lines_and_clears_marks(self):
        session = SyncSession(LINES)
        session.mark(1000)
        session.mark(2000)
        session.reset()
        assert session.lines == tuple(LINES)
        assert session.times == ()
        assert session.next_index == 0
        assert session.marks_for_export() == [None, None, None]

    def test_undo_after_complete_makes_it_incomplete(self):
        session = SyncSession(["a", "b"])
        session.mark(0)
        session.mark(1000)
        assert session.is_complete
        assert session.undo() == 1
        assert not session.is_complete
        assert session.block_reason(5000) is None
        assert session.mark(5000) == 1
        assert session.is_complete
