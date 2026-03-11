"""
行情监控模块
负责实时获取股票行情、K线数据、成交量等信息
"""

import time
import logging
from typing import Dict, List, Optional
from datetime import datetime, time as dt_time
import efinance as ef
import pandas as pd
from loguru import logger


class MarketMonitor:
    """行情监控器"""
    
    def __init__(self, config: Dict):
        """
        初始化行情监控器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.interval = config.get('monitor', {}).get('interval', 60)
        self.trading_hours = config.get('monitor', {}).get('trading_hours', {})
        
        # 缓存
        self.price_cache = {}
        self.kline_cache = {}
        
        logger.info("行情监控器初始化完成")
    
    def is_trading_time(self) -> bool:
        """
        判断当前是否在交易时间
        
        Returns:
            是否在交易时间
        """
        now = datetime.now()
        current_time = now.time()
        weekday = now.weekday()
        
        # 检查是否是交易日（周一到周五）
        if weekday not in self.trading_hours.get('days', [1, 2, 3, 4, 5]):
            return False
        
        # 检查是否在交易时段
        morning = self.trading_hours.get('morning', {})
        afternoon = self.trading_hours.get('afternoon', {})
        
        morning_start = datetime.strptime(morning.get('start', '09:30'), '%H:%M').time()
        morning_end = datetime.strptime(morning.get('end', '11:30'), '%H:%M').time()
        afternoon_start = datetime.strptime(afternoon.get('start', '13:00'), '%H:%M').time()
        afternoon_end = datetime.strptime(afternoon.get('end', '15:00'), '%H:%M').time()
        
        return (morning_start <= current_time <= morning_end or
                afternoon_start <= current_time <= afternoon_end)
    
    def get_realtime_price(self, stock_code: str) -> Optional[Dict]:
        """
        获取实时价格
        
        Args:
            stock_code: 股票代码
            
        Returns:
            价格信息字典
        """
        try:
            # 使用efinance获取实时行情
            df = ef.stock.get_realtime_quotes([stock_code])
            
            if df.empty:
                logger.warning(f"无法获取股票 {stock_code} 的实时行情")
                return None
            
            quote = df.iloc[0]
            
            price_info = {
                'code': stock_code,
                'name': quote.get('股票名称', ''),
                'price': float(quote.get('最新价', 0)),
                'open': float(quote.get('开盘价', 0)),
                'high': float(quote.get('最高价', 0)),
                'low': float(quote.get('最低价', 0)),
                'volume': float(quote.get('成交量', 0)),
                'amount': float(quote.get('成交额', 0)),
                'change_pct': float(quote.get('涨跌幅', 0)),
                'time': datetime.now().strftime('%H:%M:%S')
            }
            
            # 更新缓存
            self.price_cache[stock_code] = price_info
            
            return price_info
            
        except Exception as e:
            logger.error(f"获取实时价格失败: {stock_code}, 错误: {e}")
            return None
    
    def get_kline_data(self, stock_code: str, period: str = 'd', count: int = 60) -> Optional[pd.DataFrame]:
        """
        获取K线数据
        
        Args:
            stock_code: 股票代码
            period: 周期（d=日线, w=周线, m=月线）
            count: 获取数量
            
        Returns:
            K线数据DataFrame
        """
        try:
            # 使用efinance获取K线
            df = ef.stock.get_quote_history(stock_code, klt=period, count=count)
            
            if df.empty:
                logger.warning(f"无法获取股票 {stock_code} 的K线数据")
                return None
            
            # 标准化列名
            df = df.rename(columns={
                '日期': 'date',
                '开盘': 'open',
                '收盘': 'close',
                '最高': 'high',
                '最低': 'low',
                '成交量': 'volume',
                '成交额': 'amount',
                '涨跌幅': 'change_pct'
            })
            
            # 更新缓存
            cache_key = f"{stock_code}_{period}"
            self.kline_cache[cache_key] = df
            
            return df
            
        except Exception as e:
            logger.error(f"获取K线数据失败: {stock_code}, 错误: {e}")
            return None
    
    def get_volume_info(self, stock_code: str) -> Optional[Dict]:
        """
        获取成交量信息
        
        Args:
            stock_code: 股票代码
            
        Returns:
            成交量信息字典
        """
        try:
            # 获取最近5日的K线数据
            df = self.get_kline_data(stock_code, period='d', count=5)
            
            if df is None or len(df) < 5:
                return None
            
            current_volume = df.iloc[-1]['volume']
            avg_volume = df['volume'].mean()
            
            volume_info = {
                'current_volume': current_volume,
                'avg_volume_5d': avg_volume,
                'volume_ratio': current_volume / avg_volume if avg_volume > 0 else 0,
                'is_surge': current_volume > avg_volume * 1.5,  # 放量1.5倍
                'is_shrink': current_volume < avg_volume * 0.5  # 缩量一半
            }
            
            return volume_info
            
        except Exception as e:
            logger.error(f"获取成交量信息失败: {stock_code}, 错误: {e}")
            return None
    
    def monitor_stock(self, stock_code: str) -> Optional[Dict]:
        """
        监控单只股票
        
        Args:
            stock_code: 股票代码
            
        Returns:
            监控信息字典
        """
        if not self.is_trading_time():
            logger.debug(f"非交易时间，跳过监控: {stock_code}")
            return None
        
        # 获取实时价格
        price_info = self.get_realtime_price(stock_code)
        if not price_info:
            return None
        
        # 获取成交量信息
        volume_info = self.get_volume_info(stock_code)
        
        # 获取K线数据
        kline_df = self.get_kline_data(stock_code, period='d', count=60)
        
        monitor_info = {
            'stock_code': stock_code,
            'timestamp': datetime.now().isoformat(),
            'price': price_info,
            'volume': volume_info,
            'kline': kline_df is not None
        }
        
        logger.info(f"监控股票: {stock_code}, 价格: {price_info['price']}, 涨跌: {price_info['change_pct']}%")
        
        return monitor_info
    
    def monitor_stocks(self, stock_codes: List[str]) -> Dict[str, Dict]:
        """
        批量监控多只股票
        
        Args:
            stock_codes: 股票代码列表
            
        Returns:
            监控信息字典
        """
        results = {}
        
        for code in stock_codes:
            info = self.monitor_stock(code)
            if info:
                results[code] = info
            time.sleep(0.1)  # 避免请求过快
        
        return results


if __name__ == "__main__":
    # 测试代码
    config = {
        'monitor': {
            'interval': 60,
            'trading_hours': {
                'morning': {'start': '09:30', 'end': '11:30'},
                'afternoon': {'start': '13:00', 'end': '15:00'},
                'days': [1, 2, 3, 4, 5]
            }
        }
    }
    
    monitor = MarketMonitor(config)
    
    # 测试获取实时价格
    print("测试获取实时价格:")
    price = monitor.get_realtime_price("600519")  # 茅台
    print(price)
    
    # 测试是否在交易时间
    print(f"\n是否在交易时间: {monitor.is_trading_time()}")
