"""
交易执行模块
负责通过easytrader接口执行交易
"""

import time
import logging
from typing import Dict, List, Optional
from datetime import datetime
from loguru import logger

try:
    import easytrader
    HAS_EASYTRADER = True
except ImportError:
    HAS_EASYTRADER = False
    logger.warning("easytrader未安装，交易功能不可用")


class TradeExecutor:
    """交易执行器"""
    
    def __init__(self, config: Dict):
        """
        初始化交易执行器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.account_config = config.get('account', {})
        self.broker = self.account_config.get('broker', 'htzq')  # 华泰证券
        self.client_path = self.account_config.get('client_path', '')
        
        self.user = None
        self.test_mode = config.get('system', {}).get('test_mode', False)
        self.dry_run = config.get('system', {}).get('dry_run', False)
        
        # 交易记录
        self.trade_history = []
        
        logger.info(f"交易执行器初始化完成, 券商: {self.broker}, 测试模式: {self.test_mode}")
    
    def connect(self) -> bool:
        """
        连接券商客户端
        
        Returns:
            是否连接成功
        """
        if self.dry_run:
            logger.info("模拟运行模式，跳过连接券商")
            return True
        
        if not HAS_EASYTRADER:
            logger.error("easytrader未安装，无法连接券商")
            return False
        
        try:
            # 创建easytrader实例
            self.user = easytrader.use(self.broker)
            
            # 连接客户端
            if self.client_path:
                self.user.connect(self.client_path)
            else:
                logger.warning("未指定客户端路径，请手动登录")
            
            logger.info("券商客户端连接成功")
            return True
            
        except Exception as e:
            logger.error(f"连接券商客户端失败: {e}")
            return False
    
    def get_balance(self) -> Optional[Dict]:
        """
        获取账户资金
        
        Returns:
            资金信息字典
        """
        if self.dry_run:
            return {
                'available': 10000,  # 模拟数据
                'total': 10000,
                'market_value': 0
            }
        
        if not self.user:
            logger.error("未连接券商客户端")
            return None
        
        try:
            balance = self.user.balance
            logger.info(f"获取账户资金: {balance}")
            return balance
            
        except Exception as e:
            logger.error(f"获取账户资金失败: {e}")
            return None
    
    def get_position(self) -> Optional[List[Dict]]:
        """
        获取持仓信息
        
        Returns:
            持仓列表
        """
        if self.dry_run:
            return []  # 模拟数据
        
        if not self.user:
            logger.error("未连接券商客户端")
            return None
        
        try:
            position = self.user.position
            logger.info(f"获取持仓: {len(position)}只股票")
            return position
            
        except Exception as e:
            logger.error(f"获取持仓失败: {e}")
            return None
    
    def buy(self, stock_code: str, price: float, amount: int, 
            strategy: str = "limit") -> Optional[Dict]:
        """
        买入股票
        
        Args:
            stock_code: 股票代码
            price: 价格
            amount: 数量（股数）
            strategy: 策略（limit=限价, market=市价）
            
        Returns:
            交易结果
        """
        logger.info(f"买入: {stock_code}, 价格: {price}, 数量: {amount}")
        
        if self.test_mode:
            logger.warning("测试模式，不执行真实交易")
            return {
                'success': True,
                'test_mode': True,
                'stock_code': stock_code,
                'price': price,
                'amount': amount
            }
        
        if self.dry_run:
            logger.info("模拟运行，跳过买入")
            return {
                'success': True,
                'dry_run': True,
                'stock_code': stock_code,
                'price': price,
                'amount': amount
            }
        
        if not self.user:
            logger.error("未连接券商客户端")
            return None
        
        try:
            # 执行买入
            if strategy == "market":
                # 市价买入（使用涨停价）
                result = self.user.market_buy(stock_code, amount)
            else:
                # 限价买入
                result = self.user.buy(stock_code, price=price, amount=amount)
            
            # 记录交易
            trade_record = {
                'action': 'buy',
                'stock_code': stock_code,
                'price': price,
                'amount': amount,
                'strategy': strategy,
                'result': result,
                'timestamp': datetime.now().isoformat()
            }
            self.trade_history.append(trade_record)
            
            logger.info(f"买入成功: {result}")
            return {
                'success': True,
                'result': result,
                'trade': trade_record
            }
            
        except Exception as e:
            logger.error(f"买入失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def sell(self, stock_code: str, price: float, amount: int,
             strategy: str = "limit") -> Optional[Dict]:
        """
        卖出股票
        
        Args:
            stock_code: 股票代码
            price: 价格
            amount: 数量（股数）
            strategy: 策略（limit=限价, market=市价）
            
        Returns:
            交易结果
        """
        logger.info(f"卖出: {stock_code}, 价格: {price}, 数量: {amount}")
        
        if self.test_mode:
            logger.warning("测试模式，不执行真实交易")
            return {
                'success': True,
                'test_mode': True,
                'stock_code': stock_code,
                'price': price,
                'amount': amount
            }
        
        if self.dry_run:
            logger.info("模拟运行，跳过卖出")
            return {
                'success': True,
                'dry_run': True,
                'stock_code': stock_code,
                'price': price,
                'amount': amount
            }
        
        if not self.user:
            logger.error("未连接券商客户端")
            return None
        
        try:
            # 执行卖出
            if strategy == "market":
                # 市价卖出（使用跌停价）
                result = self.user.market_sell(stock_code, amount)
            else:
                # 限价卖出
                result = self.user.sell(stock_code, price=price, amount=amount)
            
            # 记录交易
            trade_record = {
                'action': 'sell',
                'stock_code': stock_code,
                'price': price,
                'amount': amount,
                'strategy': strategy,
                'result': result,
                'timestamp': datetime.now().isoformat()
            }
            self.trade_history.append(trade_record)
            
            logger.info(f"卖出成功: {result}")
            return {
                'success': True,
                'result': result,
                'trade': trade_record
            }
            
        except Exception as e:
            logger.error(f"卖出失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def cancel_order(self, order_id: str) -> bool:
        """
        撤单
        
        Args:
            order_id: 订单ID
            
        Returns:
            是否成功
        """
        if self.dry_run or self.test_mode:
            logger.info("模拟运行，跳过撤单")
            return True
        
        if not self.user:
            logger.error("未连接券商客户端")
            return False
        
        try:
            self.user.cancel_entrust(order_id)
            logger.info(f"撤单成功: {order_id}")
            return True
            
        except Exception as e:
            logger.error(f"撤单失败: {e}")
            return False
    
    def get_today_trades(self) -> List[Dict]:
        """
        获取今日成交记录
        
        Returns:
            成交记录列表
        """
        if self.dry_run:
            return self.trade_history
        
        if not self.user:
            logger.error("未连接券商客户端")
            return []
        
        try:
            trades = self.user.today_trades
            logger.info(f"今日成交: {len(trades)}笔")
            return trades
            
        except Exception as e:
            logger.error(f"获取今日成交失败: {e}")
            return []


if __name__ == "__main__":
    # 测试代码
    config = {
        'account': {
            'broker': 'htzq',
            'client_path': ''
        },
        'system': {
            'test_mode': True,
            'dry_run': True
        }
    }
    
    executor = TradeExecutor(config)
    executor.connect()
    
    # 测试买入
    print("测试买入:")
    result = executor.buy("600519", 1800.0, 100)
    print(result)
