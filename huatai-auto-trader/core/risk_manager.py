"""
风控管理模块
负责风险控制、止损止盈、仓位管理
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from loguru import logger


class RiskManager:
    """风控管理器"""
    
    def __init__(self, config: Dict):
        """
        初始化风控管理器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.risk_config = config.get('risk', {})
        self.position_config = config.get('position', {})
        
        # 风控状态
        self.daily_pnl = 0
        self.weekly_pnl = 0
        self.monthly_pnl = 0
        self.max_drawdown = 0
        self.trade_count_today = 0
        
        # 黑名单
        self.blacklist_stocks = config.get('blacklist', {}).get('stocks', [])
        self.blacklist_sectors = config.get('blacklist', {}).get('sectors', [])
        
        # 止损止盈跟踪
        self.stop_tracking = {}  # {stock_code: {'highest_price': xxx, 'trailing_stop': xxx}}
        
        logger.info("风控管理器初始化完成")
    
    def check_buy_permission(self, stock_code: str, price: float, 
                            amount: int, portfolio: Dict) -> Dict:
        """
        检查买入权限
        
        Args:
            stock_code: 股票代码
            price: 价格
            amount: 数量
            portfolio: 当前持仓
            
        Returns:
            检查结果
        """
        reasons = []
        allowed = True
        
        # 1. 检查黑名单
        if stock_code in self.blacklist_stocks:
            allowed = False
            reasons.append(f"股票在黑名单中: {stock_code}")
        
        # 2. 检查交易次数限制
        max_trades = self.risk_config.get('max_trades_per_day', 10)
        if self.trade_count_today >= max_trades:
            allowed = False
            reasons.append(f"超过每日最大交易次数: {max_trades}")
        
        # 3. 检查仓位限制
        trade_value = price * amount
        total_value = portfolio.get('total_value', 0)
        max_single_pct = self.position_config.get('max_single_stock_pct', 0.30)
        
        if trade_value > total_value * max_single_pct:
            allowed = False
            reasons.append(f"超过单只股票最大仓位: {max_single_pct:.0%}")
        
        # 4. 检查持仓数量限制
        max_holdings = self.position_config.get('max_holdings', 5)
        current_holdings = len(portfolio.get('positions', []))
        
        if current_holdings >= max_holdings:
            allowed = False
            reasons.append(f"超过最大持仓数量: {max_holdings}")
        
        # 5. 检查资金是否充足
        available = portfolio.get('available', 0)
        if trade_value > available:
            allowed = False
            reasons.append(f"资金不足: 需要{trade_value}, 可用{available}")
        
        # 6. 检查日亏损限制
        max_daily_loss = self.risk_config.get('max_daily_loss', 0.03)
        if self.daily_pnl < -max_daily_loss:
            allowed = False
            reasons.append(f"超过日亏损限制: {-max_daily_loss:.0%}")
        
        return {
            'allowed': allowed,
            'reasons': reasons,
            'stock_code': stock_code,
            'trade_value': trade_value
        }
    
    def check_sell_permission(self, stock_code: str, price: float,
                             amount: int, position: Dict) -> Dict:
        """
        检查卖出权限
        
        Args:
            stock_code: 股票代码
            price: 价格
            amount: 数量
            position: 持仓信息
            
        Returns:
            检查结果
        """
        reasons = []
        allowed = True
        
        # 检查是否持有该股票
        holdings = position.get('shares', 0)
        if amount > holdings:
            allowed = False
            reasons.append(f"持仓不足: 需要{amount}, 持有{holdings}")
        
        return {
            'allowed': allowed,
            'reasons': reasons,
            'stock_code': stock_code
        }
    
    def calculate_stop_loss(self, stock_code: str, current_price: float,
                           cost_price: float, holding_days: int) -> Dict:
        """
        计算止损价格
        
        Args:
            stock_code: 股票代码
            current_price: 当前价格
            cost_price: 成本价
            holding_days: 持有天数
            
        Returns:
            止损信息
        """
        # 盈亏比例
        profit_pct = (current_price - cost_price) / cost_price if cost_price > 0 else 0
        
        # 根据持有天数选择止损线
        if holding_days <= 5:  # 短线
            stop_loss_pct = self.risk_config.get('fixed_stop_loss', {}).get('short_term', 0.05)
        else:  # 波段
            stop_loss_pct = self.risk_config.get('fixed_stop_loss', {}).get('mid_term', 0.08)
        
        # 固定止损价
        fixed_stop_price = cost_price * (1 - stop_loss_pct)
        
        # 移动止损
        trailing_config = self.risk_config.get('trailing_stop', {})
        trailing_stop_price = None
        
        if trailing_config.get('enabled', True) and profit_pct >= trailing_config.get('activation_profit', 0.05):
            # 跟踪最高价
            if stock_code not in self.stop_tracking:
                self.stop_tracking[stock_code] = {'highest_price': current_price}
            else:
                self.stop_tracking[stock_code]['highest_price'] = max(
                    self.stop_tracking[stock_code]['highest_price'], current_price)
            
            # 计算移动止损价
            highest_price = self.stop_tracking[stock_code]['highest_price']
            trailing_pct = trailing_config.get('trailing_pct', 0.03)
            trailing_stop_price = highest_price * (1 - trailing_pct)
        
        # 选择更优的止损价（更高的）
        final_stop_price = fixed_stop_price
        if trailing_stop_price and trailing_stop_price > fixed_stop_price:
            final_stop_price = trailing_stop_price
        
        # 判断是否触发止损
        should_stop = current_price <= final_stop_price
        
        return {
            'stock_code': stock_code,
            'current_price': current_price,
            'cost_price': cost_price,
            'profit_pct': profit_pct,
            'fixed_stop_price': fixed_stop_price,
            'trailing_stop_price': trailing_stop_price,
            'final_stop_price': final_stop_price,
            'should_stop': should_stop,
            'stop_type': 'trailing' if trailing_stop_price else 'fixed'
        }
    
    def calculate_take_profit(self, stock_code: str, current_price: float,
                             cost_price: float, holding_days: int) -> Dict:
        """
        计算止盈价格
        
        Args:
            stock_code: 股票代码
            current_price: 当前价格
            cost_price: 成本价
            holding_days: 持有天数
            
        Returns:
            止盈信息
        """
        # 盈亏比例
        profit_pct = (current_price - cost_price) / cost_price if cost_price > 0 else 0
        
        # 根据持有天数选择止盈线
        if holding_days <= 5:  # 短线
            take_profit_pct = self.risk_config.get('fixed_take_profit', {}).get('short_term', 0.08)
        else:  # 波段
            take_profit_pct = self.risk_config.get('fixed_take_profit', {}).get('mid_term', 0.15)
        
        # 止盈价
        take_profit_price = cost_price * (1 + take_profit_pct)
        
        # 判断是否触发止盈
        should_take_profit = current_price >= take_profit_price
        
        return {
            'stock_code': stock_code,
            'current_price': current_price,
            'cost_price': cost_price,
            'profit_pct': profit_pct,
            'take_profit_price': take_profit_price,
            'should_take_profit': should_take_profit
        }
    
    def update_daily_pnl(self, pnl: float):
        """更新每日盈亏"""
        self.daily_pnl += pnl
        logger.info(f"更新日盈亏: {pnl}, 累计: {self.daily_pnl}")
    
    def reset_daily_stats(self):
        """重置每日统计"""
        self.daily_pnl = 0
        self.trade_count_today = 0
        logger.info("重置每日统计数据")
    
    def increment_trade_count(self):
        """增加交易次数"""
        self.trade_count_today += 1
    
    def check_risk_alerts(self, portfolio: Dict) -> List[Dict]:
        """
        检查风险告警
        
        Args:
            portfolio: 投资组合
            
        Returns:
            告警列表
        """
        alerts = []
        
        # 检查日亏损
        max_daily_loss = self.risk_config.get('max_daily_loss', 0.03)
        if self.daily_pnl < -max_daily_loss:
            alerts.append({
                'level': 'error',
                'type': 'daily_loss_exceeded',
                'message': f'日亏损超过限制: {self.daily_pnl:.2%} > {-max_daily_loss:.2%}',
                'action': 'stop_trading'
            })
        
        # 检查持仓盈亏
        for position in portfolio.get('positions', []):
            cost_price = position.get('cost_price', 0)
            current_price = position.get('current_price', 0)
            
            if cost_price > 0:
                profit_pct = (current_price - cost_price) / cost_price
                
                # 检查大额亏损
                if profit_pct < -0.08:
                    alerts.append({
                        'level': 'warning',
                        'type': 'large_loss',
                        'message': f"{position.get('code')} 亏损严重: {profit_pct:.2%}",
                        'action': 'consider_sell'
                    })
                
                # 检查大额盈利
                if profit_pct > 0.10:
                    alerts.append({
                        'level': 'info',
                        'type': 'large_profit',
                        'message': f"{position.get('code')} 盈利可观: {profit_pct:.2%}",
                        'action': 'consider_take_profit'
                    })
        
        return alerts


if __name__ == "__main__":
    # 测试代码
    config = {
        'risk': {
            'max_daily_loss': 0.03,
            'fixed_stop_loss': {'short_term': 0.05, 'mid_term': 0.08},
            'fixed_take_profit': {'short_term': 0.08, 'mid_term': 0.15},
            'trailing_stop': {'enabled': True, 'activation_profit': 0.05, 'trailing_pct': 0.03}
        },
        'position': {
            'max_single_stock_pct': 0.30,
            'max_holdings': 5
        }
    }
    
    risk_mgr = RiskManager(config)
    
    # 测试止损计算
    print("测试止损计算:")
    result = risk_mgr.calculate_stop_loss("600519", 1900, 1800, 3)
    print(result)
    
    # 测试止盈计算
    print("\n测试止盈计算:")
    result = risk_mgr.calculate_take_profit("600519", 1960, 1800, 3)
    print(result)
