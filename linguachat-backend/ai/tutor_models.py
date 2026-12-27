"""Server-only model bindings. A shadow estimate cannot select a transport."""
import os
from types import MappingProxyType

REFERENCE = "gpt-5.5"
TERRA = "gpt-6.1-terra"
SOL = "gpt-6.2-sol"
ASTRA = "gpt-6.3-astra"
CANDIDATES = MappingProxyType({"basic": TERRA, "tutor": SOL, "advanced": ASTRA})


def shadow_model(role: str) -> str | None:
    """No live mode. Disable recommendations with off, compare two or three candidates."""
    mode = os.getenv("LINGUACHAT_TUTOR_ROUTING", "shadow").strip().lower()
    if mode == "shadow-pair" and role == "advanced":
        return SOL
    if mode in ("shadow", "shadow-pair"):
        return CANDIDATES.get(role)
    return None
