"""Delivery interface and registry."""
from typing import Protocol


class Deliverer(Protocol):
    """Delivery channel interface."""
    name: str
    
    def deliver(self, briefing_md: str, date: str, cfg: dict) -> str | None:
        """Deliver briefing. Returns path/id if applicable, None otherwise."""
        ...


# Deliverer registry (populated by imports)
DELIVERERS: dict[str, Deliverer] = {}


def register_deliverer(deliverer: Deliverer) -> Deliverer:
    """Register a deliverer by name."""
    DELIVERERS[deliverer.name] = deliverer
    return deliverer
