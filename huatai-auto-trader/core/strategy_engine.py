"""
策略引擎模块
负责生成买卖信号、技术分析、仓位管理
"""

import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import pandas as pd
import numpy as np
from loguru import logger

try:
    import talib
    HAS_TALIB = True
except ImportError:
    HAS_TALIB = False
    logger.warning("TA-Lib未安装，部分技术指标功能不可用")


class StrategyEngine:
    """策略引擎"""
    
    def __init__(self, config: Dict):
        """
        初始化策略引擎
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.stable_config = config.get('strategy', {}).get('stable_strategy', {})
        self.aggressive_config = config.get('strategy', {}).get('aggressive_strategy', {})
        
        logger.info("策略引擎初始化完成")
    
    def calculate_ma(self, df: pd.DataFrame, periods: List[int] = [5, 20, 60]) -> pd.DataFrame:
        """
        计算移动平均线
        
        Args:
            df: K线数据DataFrame
            periods: 周期列表
            
        Returns:
            添加了MA列的DataFrame
        """
        for period in periods:
            df[f'ma{period}'] = df['close'].rolling(window=period).mean()
        
        return df
    
    def calculate_kdj(self, df: pd.DataFrame, n: int = 9, m1: int = 3, m2: int = 3) -> pd.DataFrame:
        """
        计算KDJ指标
        
        Args:
            df: K线数据DataFrame
            n: N值
            m1: M1值
            m2: M2值
            
        Returns:
            添加了KDJ列的DataFrame
        """
        if HAS_TALIB:
            df['k'], df['d'] = talib.STOCH(df['high'].values, df['low'].values, 
                                           df['close'].values, 
                                           fastk_period=n, slowk_period=m1, slowd_period=m2)
            df['j'] = 3 * df['k'] - 2 * df['d']
        else:
            # 手动计算
            low_min = df['low'].rolling(window=n, min_periods=1).min()
            high_max = df['high'].rolling(window=n, min_periods=1).max()
            rsv = (df['close'] - low_min) / (high_max - low_min) * 100
            
            df['k'] = rsv.ewm(com=m1-1, adjust=False).mean()
            df['d'] = df['k'].ewm(com=m2-1, adjust=False).mean()
            df['j'] = 3 * df['k'] - 2 * df['d']
        
        return df
    
    def calculate_macd(self, df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
        """
        计算MACD指标
        
        Args:
            df: K线数据DataFrame
            fast: 快线周期
            slow: 慢线周期
            signal: 信号线周期
            
        Returns:
            添加了MACD列的DataFrame
        """
        if HAS_TALIB:
            df['macd'], df['macd_signal'], df['macd_hist'] = talib.MACD(
                df['close'].values, fastperiod=fast, slowperiod=slow, signalperiod=signal)
        else:
            ema_fast = df['close'].ewm(span=fast, adjust=False).mean()
            ema_slow = df['close'].ewm(span=slow, adjust=False).mean()
            df['macd'] = ema_fast - ema_slow
            df['macd_signal'] = df['macd'].ewm(span=signal, adjust=False).mean()
            df['macd_hist'] = df['macd'] - df['macd_signal']
        
        return df
    
    def analyze_technical(self, df: pd.DataFrame) -> Dict:
        """
        技术分析
        
        Args:
            df: K线数据DataFrame
            
        Returns:
            技术分析结果
        """
        # 计算指标
        df = self.calculate_ma(df)
        df = self.calculate_kdj(df)
        df = self.calculate_macd(df)
        
        # 获取最新数据
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        signals = {
            'kdj_golden_cross': False,  # KDJ金叉
            'kdj_dead_cross': False,    # KDJ死叉
            'macd_red_bar': False,       # MACD红柱
            'macd_green_bar': False,     # MACD绿柱
            'ma_support': False,         # 均线支撑
            'ma_pressure': False,        # 均线压力
            'volume_surge': False,       # 成交量放大
            'volume_shrink': False       # 成交量萎缩
        }
        
        # KDJ金叉：K线上穿D线
        if prev['k'] < prev['d'] and latest['k'] >= latest['d']:
            signals['kdj_golden_cross'] = True
        
        # KDJ死叉：K线下穿D线
        if prev['k'] > prev['d'] and latest['k'] <= latest['d']:
            signals['kdj_dead_cross'] = True
        
        # MACD红柱
        if latest['macd_hist'] > 0:
            signals['macd_red_bar'] = True
        
        # MACD绿柱
        if latest['macd_hist'] < 0:
            signals['macd_green_bar'] = True
        
        # 均线支撑：价格在均线上方
        if 'ma20' in df.columns and latest['close'] > latest['ma20']:
            signals['ma_support'] = True
        
        # 成交量放大
        if 'volume' in df.columns and len(df) >= 5:
            avg_volume = df['volume'].iloc[-5:].mean()
            if latest['volume'] > avg_volume * 1.5:
                signals['volume_surge'] = True
        
        # 成交量萎缩
        if 'volume' in df.columns and len(df) >= 5:
            avg_volume = df['volume'].iloc[-5:].mean()
            if latest['volume'] < avg_volume * 0.5:
                signals['volume_shrink'] = True
        
        return {
            'signals': signals,
            'kdj': {'k': latest['k'], 'd': latest['d'], 'j': latest['j']},
            'macd': {'macd': latest['macd'], 'signal': latest['macd_signal'], 'hist': latest['macd_hist']},
            'price': latest['close'],
            'volume': latest.get('volume', 0)
        }
    
    def generate_buy_signal(self, stock_code: str, df: pd.DataFrame, 
                           news_analysis: Optional[Dict] = None) -> Dict:
        """
        生成买入信号
        
        Args:
            stock_code: 股票代码
            df: K线数据
            news_analysis: 新闻分析结果
            
        Returns:
            买入信号
        """
        # 技术分析
        tech = self.analyze_technical(df)
        signals = tech['signals']
        
        # 计算技术面得分
        tech_score = 0
        tech_reasons = []
        
        if signals['kdj_golden_cross']:
            tech_score += 30
            tech_reasons.append('KDJ金叉')
        
        if signals['macd_red_bar']:
            tech_score += 20
            tech_reasons.append('MACD红柱')
        
        if signals['ma_support']:
            tech_score += 20
            tech_reasons.append('均线支撑')
        
        if signals['volume_surge']:
            tech_score += 30
            tech_reasons.append('成交量放大')
        
        # 计算消息面得分
        news_score = 0
        news_reasons = []
        
        if news_analysis:
            if news_analysis.get('should_buy'):
                news_score = news_analysis.get('confidence', 0) * 100
                news_reasons.append(news_analysis.get('reason', ''))
        
        # 综合得分（技术面70% + 消息面30%）
        total_score = tech_score * 0.7 + news_score * 0.3
        
        # 买入条件：综合得分 >= 50
        should_buy = total_score >= 50
        
        return {
            'stock_code': stock_code,
            'should_buy': should_buy,
            'total_score': total_score,
            'tech_score': tech_score,
            'news_score': news_score,
            'tech_reasons': tech_reasons,
            'news_reasons': news_reasons,
            'technical': tech,
            'timestamp': datetime.now().isoformat()
        }
    
    def generate_sell_signal(self, stock_code: str, df: pd.DataFrame, 
                            position: Dict, news_analysis: Optional[Dict] = None) -> Dict:
        """
        生成卖出信号
        
        Args:
            stock_code: 股票代码
            df: K线数据
            position: 持仓信息
            news_analysis: 新闻分析结果
            
        Returns:
            卖出信号
        """
        # 技术分析
        tech = self.analyze_technical(df)
        signals = tech['signals']
        latest_price = tech['price']
        
        # 计算盈亏
        cost_price = position.get('cost_price', 0)
        profit_pct = (latest_price - cost_price) / cost_price if cost_price > 0 else 0
        
        sell_reasons = []
        should_sell = False
        
        # 止盈
        if profit_pct >= 0.08:  # 8%止盈
            should_sell = True
            sell_reasons.append(f'达到止盈线({profit_pct:.2%})')
        
        # 止损
        if profit_pct <= -0.05:  # -5%止损
            should_sell = True
            sell_reasons.append(f'触发止损线({profit_pct:.2%})')
        
        # 技术面卖出信号
        if signals['kdj_dead_cross']:
            sell_reasons.append('KDJ死叉')
            if profit_pct < 0:  # 亏损时死叉立即卖出
                should_sell = True
        
        if signals['macd_green_bar'] and signals['volume_shrink']:
            sell_reasons.append('MACD绿柱+缩量')
            if profit_pct > 0.05:  # 盈利5%以上时保护利润
                should_sell = True
        
        # 消息面利空
        if news_analysis and not news_analysis.get('should_buy'):
            sell_reasons.append('消息面利空')
            if profit_pct < 0.03:  # 盈利不足3%时消息面利空就卖
                should_sell = True
        
        return {
            'stock_code': stock_code,
            'should_sell': should_sell,
            'profit_pct': profit_pct,
            'sell_reasons': sell_reasons,
            'technical': tech,
            'timestamp': datetime.now().isoformat()
        }


if __name__ == "__main__":
    # 测试代码
    config = {
        'strategy': {
            'stable_strategy': {
                'kdj': {'n': 9, 'm1': 3, 'm2': 3},
                'macd': {'fast': 12, 'slow': 26, 'signal': 9}
            }
        }
    }
    
    engine = StrategyEngine(config)
    
    # 创建测试数据
    dates = pd.date_range('2026-01-01', periods=60, freq='D')
    test_data = pd.DataFrame({
        'date': dates,
        'open': np.random.uniform(10, 20, 60),
        'close': np.random.uniform(10, 20, 60),
        'high': np.random.uniform(10, 25, 60),
        'low': np.random.uniform(5, 15, 60),
        'volume': np.random.uniform(100000, 1000000, 60)
    })
    
    # 测试技术分析
    print("测试技术分析:")
    result = engine.analyze_technical(test_data)
    print(result)
