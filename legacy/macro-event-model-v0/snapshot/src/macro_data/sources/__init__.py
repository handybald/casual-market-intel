"""Replaceable external data-source adapters."""

from .bls import BlsSource
from .fred import FredSource
from .market import MassiveMarketSource
from .trading_economics import TradingEconomicsSource

__all__ = ["BlsSource", "FredSource", "MassiveMarketSource", "TradingEconomicsSource"]

