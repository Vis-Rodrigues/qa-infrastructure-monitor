from abc import ABC, abstractmethod
from typing import Any


class BaseAnalyzer(ABC):
    """Contrato para analisadores determinísticos."""

    @abstractmethod
    def analyze(self, observations: list[dict[str, Any]], rules: dict[str, Any]) -> list[dict[str, Any]]:
        pass
