"""
华泰证券自动化交易系统核心模块
"""

__version__ = "0.1.0"
__author__ = "OpenClaw"
__description__ = "华泰证券自动化交易系统"

from .market_monitor import MarketMonitor
from .news_analyzer import NewsAnalyzer
from .strategy_engine import StrategyEngine
from .trade_executor import TradeExecutor
from .risk_manager import RiskManager
from .notifier import Notifier

__all__ = [
    "MarketMonitor",
    "NewsAnalyzer", 
    "StrategyEngine",
    "TradeExecutor",
    "RiskManager",
    "Notifier",
]
