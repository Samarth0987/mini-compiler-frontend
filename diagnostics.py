from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional


@dataclass(frozen=True)
class Diagnostic:
    phase: str
    severity: str
    message: str
    line: Optional[int] = None
    column: Optional[int] = None

    def format(self) -> str:
        label = "Warning" if self.severity == "warning" else "Error"
        if self.line is None:
            return f"{label}: {self.message}"

        if self.column is None:
            return f"{label} on line {self.line}: {self.message}"

        return f"{label} on line {self.line}, column {self.column}: {self.message}"


class DiagnosticBag:
    def __init__(self) -> None:
        self._diagnostics: list[Diagnostic] = []
        self._seen: set[tuple[str, str, str, Optional[int], Optional[int]]] = set()

    def report(
        self,
        message: str,
        *,
        phase: str,
        severity: str = "error",
        line: Optional[int] = None,
        column: Optional[int] = None,
    ) -> None:
        key = (phase, severity, message, line, column)
        if key in self._seen:
            return

        self._seen.add(key)
        self._diagnostics.append(
            Diagnostic(
                phase=phase,
                severity=severity,
                message=message,
                line=line,
                column=column,
            )
        )

    def extend(self, diagnostics: Iterable[Diagnostic]) -> None:
        for diagnostic in diagnostics:
            self.report(
                diagnostic.message,
                phase=diagnostic.phase,
                severity=diagnostic.severity,
                line=diagnostic.line,
                column=diagnostic.column,
            )

    def has_errors(self, phase: Optional[str] = None) -> bool:
        return any(
            diagnostic.severity == "error"
            and (phase is None or diagnostic.phase == phase)
            for diagnostic in self._diagnostics
        )

    def to_messages(self) -> list[str]:
        return [diagnostic.format() for diagnostic in self._diagnostics]

    @property
    def diagnostics(self) -> list[Diagnostic]:
        return list(self._diagnostics)
