"""Interfaz común de los conductores (API y pantalla)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from core.models import Decision, MazeState


class DriverError(RuntimeError):
    """Fallo del conductor que el motor debe poder mostrar."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class Driver(ABC):
    name = "base"
    can_start = False

    @abstractmethod
    def get_state(self) -> MazeState | None:
        """Lee el estado actual. None si no hay corrida ni se pudo leer."""

    def start(self, area: int) -> MazeState | None:
        raise DriverError(f"el conductor {self.name} no puede iniciar una corrida")

    @abstractmethod
    def act(self, decision: Decision) -> MazeState | None:
        """Ejecuta la decisión. Devuelve el estado nuevo si el conductor lo lee."""

    def describe(self) -> str:
        return self.name
