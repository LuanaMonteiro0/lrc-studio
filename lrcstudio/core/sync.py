"""State machine for marking lyric lines while the audio plays."""

from __future__ import annotations

from collections.abc import Iterable

from .lrc import format_clock


class SyncError(ValueError):
    """Base error for an invalid synchronization action."""


class InvalidTimeOrderError(SyncError):
    """Raised when the new mark is earlier than the previous one."""

    def __init__(self, current_ms: int, last_ms: int) -> None:
        self.current_ms = current_ms
        self.last_ms = last_ms
        super().__init__(
            f"O tempo atual ({format_clock(current_ms)}) é anterior ao último verso "
            f"marcado ({format_clock(last_ms)}). Avance a música ou desfaça."
        )


class SyncSession:
    """Tracks which lyric lines already have a timestamp.

    Lines are marked in order, always the next unmarked one. Undo removes the
    last mark and makes that line current again. Timestamps must be
    non-decreasing so the generated LRC is always valid.
    """

    def __init__(self, lines: Iterable[str], times: Iterable[int] | None = None) -> None:
        self._lines: tuple[str, ...] = tuple(lines)
        self._times: list[int] = []
        if times is not None:
            loaded = [int(value) for value in times]
            if len(loaded) > len(self._lines):
                raise SyncError("Há mais tempos do que versos na letra.")
            previous = -1
            for value in loaded:
                if value < 0:
                    raise SyncError("Os tempos marcados não podem ser negativos.")
                if value < previous:
                    raise SyncError("Os tempos marcados precisam estar em ordem crescente.")
                previous = value
            self._times = loaded

    @property
    def lines(self) -> tuple[str, ...]:
        return self._lines

    @property
    def times(self) -> tuple[int, ...]:
        return tuple(self._times)

    @property
    def marked_count(self) -> int:
        return len(self._times)

    @property
    def remaining(self) -> int:
        return len(self._lines) - len(self._times)

    @property
    def is_complete(self) -> bool:
        return len(self._lines) > 0 and len(self._times) == len(self._lines)

    @property
    def next_index(self) -> int:
        """Index of the line waiting for a mark, or ``len(lines)`` when complete."""
        return len(self._times)

    def block_reason(self, time_ms: int) -> str | None:
        """Why a mark at ``time_ms`` is not allowed right now, or None if it is."""
        if not self._lines:
            return "Digite a letra para começar."
        if self.is_complete:
            return "Todos os versos já foram marcados."
        time_ms = int(time_ms)
        if time_ms < 0:
            return "O tempo atual não pode ser negativo."
        if self._times and time_ms < self._times[-1]:
            return (
                f"O tempo atual ({format_clock(time_ms)}) é anterior ao último verso "
                f"marcado ({format_clock(self._times[-1])}). Avance a música ou desfaça."
            )
        return None

    def can_mark(self, time_ms: int) -> bool:
        return self.block_reason(time_ms) is None

    def update_block_reason(self, index: int, time_ms: int) -> str | None:
        """Why an already marked line cannot be re-timed, or None if it can.

        The new time must stay between its neighbours so the exported LRC
        remains in non-decreasing order.
        """
        if index < 0 or index >= len(self._lines):
            return "Escolha um verso válido para remarcar."
        if index >= len(self._times):
            return "Marque os versos anteriores antes de remarcar este verso."
        time_ms = int(time_ms)
        if time_ms < 0:
            return "O tempo atual não pode ser negativo."
        if index > 0 and time_ms < self._times[index - 1]:
            return (
                f"O tempo atual ({format_clock(time_ms)}) é anterior ao verso anterior "
                f"({format_clock(self._times[index - 1])}). Avance a música ou use "
                "“Remarcar daqui”."
            )
        if index < len(self._times) - 1 and time_ms > self._times[index + 1]:
            return (
                f"O tempo atual ({format_clock(time_ms)}) é posterior ao próximo verso "
                f"({format_clock(self._times[index + 1])}). Ajuste o próximo verso antes "
                "ou use “Remarcar daqui”."
            )
        return None

    def set_time(self, index: int, time_ms: int) -> None:
        """Replace the timestamp of an already marked line, keeping all others."""
        reason = self.update_block_reason(index, time_ms)
        if reason is not None:
            raise SyncError(reason)
        self._times[index] = int(time_ms)

    def clear_from(self, index: int) -> int:
        """Unmark ``index`` and every line after it, keeping earlier marks.

        Returns how many marks were removed.
        """
        if index < 0:
            raise SyncError("Índice de verso inválido.")
        if index >= len(self._times):
            return 0
        removed = len(self._times) - index
        del self._times[index:]
        return removed

    def mark(self, time_ms: int) -> int:
        """Mark the next line at ``time_ms`` and return its zero-based index."""
        if not self._lines:
            raise SyncError("Digite a letra para começar.")
        if self.is_complete:
            raise SyncError("Todos os versos já foram marcados.")

        ms = int(time_ms)
        if ms < 0:
            raise SyncError("O tempo marcado não pode ser negativo.")
        if self._times and ms < self._times[-1]:
            raise InvalidTimeOrderError(ms, self._times[-1])

        self._times.append(ms)
        return len(self._times) - 1

    def undo(self) -> int | None:
        """Remove the most recent mark and return the line index it belonged to."""
        if not self._times:
            return None
        self._times.pop()
        return len(self._times)

    def reset(self) -> None:
        """Clear every mark, keeping the lines."""
        self._times.clear()

    def marks_for_export(self) -> list[int | None]:
        """One entry per line, None for lines still unmarked."""
        values: list[int | None] = list(self._times)
        values.extend([None] * self.remaining)
        return values
