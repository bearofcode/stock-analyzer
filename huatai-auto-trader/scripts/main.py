#!/usr/bin/env python3
"""
华泰证券自动化交易系统主程序
"""

import sys
import os
import time
import signal
from datetime import datetime, time as dt_time
from typing import Dict, List
import yaml
from loguru import logger

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.market_monitor import MarketMonitor
from core.news_analyzer import NewsAnalyzer
from core.strategy_engine import StrategyEngine
from core.trade_executor import TradeExecutor
from core.risk_manager import RiskManager
from core.notifier import Notifier


class AutoTrader:
    """自动化交易系统"""
    
    def __init__(self, config_path: str = "config/config.yaml"):
        """
        初始化交易系统
        
        Args:
            config_path: 配置文件路径
        """
        # 加载配置
        self.config = self.load_config(config_path)
        
        # 初始化各模块
        self.market_monitor = MarketMonitor(self.config)
        self.news_analyzer = NewsAnalyzer(self.config)
        self.strategy_engine = StrategyEngine(self.config)
        self.trade_executor = TradeExecutor(self.config)
        self.risk_manager = RiskManager(self.config)
        self.notifier = Notifier(self.config)
        
        # 系统状态
        self.running = False
        self.portfolio = {
            'total_value': 0,
            'available': 0,
            'positions': []
        }
        
        # 加载持仓数据
        self.load_portfolio()
        
        logger.info("自动化交易系统初始化完成")
    
    def load_config(self, config_path: str) -> Dict:
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            logger.info(f"配置加载成功: {config_path}")
            return config
        except Exception as e:
            logger.error(f"配置加载失败: {e}")
            return {}
    
    def load_portfolio(self):
        """加载持仓数据"""
        try:
            import json
            data_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'portfolio.json')
            
            if os.path.exists(data_path):
                with open(data_path, 'r', encoding='utf-8') as f:
                    self.portfolio = json.load(f)
                logger.info(f"持仓数据加载成功")
        except Exception as e:
            logger.error(f"持仓数据加载失败: {e}")
    
    def save_portfolio(self):
        """保存持仓数据"""
        try:
            import json
            data_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'portfolio.json')
            
            with open(data_path, 'w', encoding='utf-8') as f:
                json.dump(self.portfolio, f, ensure_ascii=False, indent=2)
            
            logger.info("持仓数据保存成功")
        except Exception as e:
            logger.error(f"持仓数据保存失败: {e}")
    
    def connect_broker(self) -> bool:
        """连接券商"""
        logger.info("正在连接券商...")
        
        if not self.trade_executor.connect():
            self.notifier.send_alert('error', '券商连接失败')
            return False
        
        # 获取账户信息
        balance = self.trade_executor.get_balance()
        if balance:
            self.portfolio['available'] = balance.get('available', 0)
            self.portfolio['total_value'] = balance.get('total', 0)
        
        logger.info("券商连接成功")
        return True
    
    def monitor_loop(self):
        """监控循环"""
        logger.info("开始监控循环")
        
        interval = self.config.get('monitor', {}).get('interval', 60)
        
        while self.running:
            try:
                # 检查是否在交易时间
                if not self.market_monitor.is_trading_time():
                    logger.debug("非交易时间，等待...")
                    time.sleep(interval)
                    continue
                
                # 1. 更新持仓价格
                self.update_positions()
                
                # 2. 检查持仓卖出信号
                self.check_sell_signals()
                
                # 3. 检查买入机会
                self.check_buy_opportunities()
                
                # 4. 风控检查
                self.check_risks()
                
                # 5. 保存数据
                self.save_portfolio()
                
                # 等待下一次循环
                time.sleep(interval)
                
            except Exception as e:
                logger.error(f"监控循环异常: {e}")
                self.notifier.send_alert('error', '监控循环异常', {'error': str(e)})
                time.sleep(10)
    
    def update_positions(self):
        """更新持仓价格"""
        for position in self.portfolio.get('positions', []):
            code = position.get('code')
            
            # 获取实时价格
            price_info = self.market_monitor.get_realtime_price(code)
            if price_info:
                position['current_price'] = price_info['price']
                position['change_pct'] = price_info['change_pct']
    
    def check_sell_signals(self):
        """检查卖出信号"""
        for position in self.portfolio.get('positions', []):
            code = position.get('code')
            
            # 获取K线数据
            df = self.market_monitor.get_kline_data(code, period='d', count=60)
            if df is None:
                continue
            
            # 生成卖出信号
            signal = self.strategy_engine.generate_sell_signal(code, df, position)
            
            if signal.get('should_sell'):
                logger.info(f"触发卖出信号: {code}, 原因: {signal.get('sell_reasons')}")
                
                # 执行卖出
                self.execute_sell(position, signal)
    
    def check_buy_opportunities(self):
        """检查买入机会"""
        # 获取热门板块
        hot_sectors = self.news_analyzer.get_hot_sectors(top_n=3)
        
        # 根据板块选择股票（简化实现）
        # 实际应该有更复杂的选股逻辑
        
        # 检查资金是否充足
        available = self.portfolio.get('available', 0)
        if available < 1000:  # 最小买入金额
            return
        
        logger.debug(f"可用资金: {available}, 检查买入机会...")
    
    def check_risks(self):
        """检查风险"""
        alerts = self.risk_manager.check_risk_alerts(self.portfolio)
        
        for alert in alerts:
            self.notifier.send_alert(
                alert.get('level', 'warning'),
                alert.get('message', ''),
                alert
            )
    
    def execute_buy(self, stock_code: str, price: float, amount: int, reasons: List[str]):
        """执行买入"""
        # 风控检查
        permission = self.risk_manager.check_buy_permission(
            stock_code, price, amount, self.portfolio
        )
        
        if not permission.get('allowed'):
            logger.warning(f"买入被拒绝: {permission.get('reasons')}")
            return False
        
        # 执行买入
        result = self.trade_executor.buy(stock_code, price, amount)
        
        if result and result.get('success'):
            # 更新持仓
            # TODO: 更新portfolio
            
            # 发送通知
            self.notifier.send_trade_notification({
                'action': 'buy',
                'stock_code': stock_code,
                'price': price,
                'amount': amount
            })
            
            # 增加交易计数
            self.risk_manager.increment_trade_count()
            
            return True
        
        return False
    
    def execute_sell(self, position: Dict, signal: Dict):
        """执行卖出"""
        code = position.get('code')
        shares = position.get('shares', 0)
        price = position.get('current_price', 0)
        
        # 风控检查
        permission = self.risk_manager.check_sell_permission(
            code, price, shares, position
        )
        
        if not permission.get('allowed'):
            logger.warning(f"卖出被拒绝: {permission.get('reasons')}")
            return False
        
        # 执行卖出
        result = self.trade_executor.sell(code, price, shares)
        
        if result and result.get('success'):
            # 更新持仓
            # TODO: 从portfolio移除
            
            # 发送通知
            self.notifier.send_trade_notification({
                'action': 'sell',
                'stock_code': code,
                'price': price,
                'amount': shares
            })
            
            # 增加交易计数
            self.risk_manager.increment_trade_count()
            
            return True
        
        return False
    
    def start(self):
        """启动系统"""
        logger.info("="*50)
        logger.info("华泰证券自动化交易系统启动")
        logger.info("="*50)
        
        # 连接券商
        if not self.connect_broker():
            logger.error("启动失败: 无法连接券商")
            return
        
        # 发送启动通知
        self.notifier.send_alert('info', '自动化交易系统已启动')
        
        # 设置运行标志
        self.running = True
        
        # 启动监控循环
        self.monitor_loop()
    
    def stop(self):
        """停止系统"""
        logger.info("正在停止系统...")
        
        self.running = False
        
        # 发送停止通知
        self.notifier.send_alert('info', '自动化交易系统已停止')
        
        logger.info("系统已停止")


def signal_handler(signum, frame):
    """信号处理器"""
    global trader
    logger.info(f"收到信号 {signum}, 正在停止...")
    if trader:
        trader.stop()
    sys.exit(0)


def main():
    """主函数"""
    global trader
    
    # 配置日志
    logger.add(
        "logs/auto_trader_{time}.log",
        rotation="10 MB",
        retention="30 days",
        level="INFO"
    )
    
    # 注册信号处理器
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 创建交易系统实例
    config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'config.yaml')
    trader = AutoTrader(config_path)
    
    # 启动系统
    trader.start()


if __name__ == "__main__":
    main()
