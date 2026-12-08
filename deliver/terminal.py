"""Terminal deliverer: print to stdout."""
import logging

from deliver import register_deliverer


logger = logging.getLogger(__name__)


class TerminalDeliverer:
    """Print briefing to stdout."""
    name = "terminal"
    
    def deliver(self, briefing_md: str, date: str, cfg: dict) -> None:
        """Print to stdout."""
        try:
            print("\n" + "=" * 80)
            print(f"BRIEFING — {date}")
            print("=" * 80)
            print(briefing_md)
            print("=" * 80 + "\n")
        except Exception as e:
            logger.error(f"Terminal delivery failed: {e}")


# Register the deliverer
terminal = TerminalDeliverer()
register_deliverer(terminal)
