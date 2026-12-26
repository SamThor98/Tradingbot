"""TradingBot OS: one catalog, run folders, a keep/purge bar, and a research loop.

Research only. Nothing in this package places orders or promotes a plugin.
"""

from __future__ import annotations

from core.trading_os.bar import load_bar, score_run
from core.trading_os.paths import strategies_root

__all__ = ["load_bar", "score_run", "strategies_root"]
