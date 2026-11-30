from abc import ABC, abstractmethod
from typing import Any


class BaseCollector(ABC):
    """Contrato comum para coletores. Coletores devem ser somente leitura."""

    name: str

    @abstractmethod
    def check_access(self) -> dict[str, Any]:
        """Retorna disponibilidade e detalhes seguros da verificação."""

    @abstractmethod
    def collect(self, context: dict[str, Any]) -> dict[str, Any]:
        """Retorna dados normalizados; não executa operações de alteração."""
