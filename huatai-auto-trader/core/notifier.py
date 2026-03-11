"""
通知推送模块
负责通过飞书推送交易消息、告警、报告
"""

import json
import logging
from typing import Dict, List, Optional
from datetime import datetime
import requests
from loguru import logger


class Notifier:
    """通知推送器"""
    
    def __init__(self, config: Dict):
        """
        初始化通知推送器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.feishu_config = config.get('feishu', {})
        self.webhook = self.feishu_config.get('webhook', '')
        self.secret = self.feishu_config.get('secret', '')
        
        logger.info("通知推送器初始化完成")
    
    def send_feishu_message(self, content: Dict, msg_type: str = "text") -> bool:
        """
        发送飞书消息
        
        Args:
            content: 消息内容
            msg_type: 消息类型
            
        Returns:
            是否成功
        """
        if not self.webhook:
            logger.warning("飞书webhook未配置，跳过发送")
            return False
        
        try:
            payload = {
                "msg_type": msg_type,
                "content": json.dumps(content) if isinstance(content, dict) else content
            }
            
            response = requests.post(
                self.webhook,
                json=payload,
                timeout=10
            )
            
            result = response.json()
            
            if result.get('StatusCode') == 0:
                logger.info(f"飞书消息发送成功: {msg_type}")
                return True
            else:
                logger.error(f"飞书消息发送失败: {result}")
                return False
                
        except Exception as e:
            logger.error(f"发送飞书消息异常: {e}")
            return False
    
    def send_text(self, text: str) -> bool:
        """
        发送文本消息
        
        Args:
            text: 文本内容
            
        Returns:
            是否成功
        """
        return self.send_feishu_message({"text": text}, "text")
    
    def send_trade_notification(self, trade_info: Dict) -> bool:
        """
        发送交易通知
        
        Args:
            trade_info: 交易信息
            
        Returns:
            是否成功
        """
        action = trade_info.get('action', '')
        stock_code = trade_info.get('stock_code', '')
        stock_name = trade_info.get('stock_name', '')
        price = trade_info.get('price', 0)
        amount = trade_info.get('amount', 0)
        total = price * amount
        
        emoji = "📈" if action == "buy" else "📉"
        action_text = "买入" if action == "buy" else "卖出"
        
        text = f"""{emoji} **交易执行通知**

股票: {stock_name} ({stock_code})
操作: {action_text}
价格: ¥{price:.2f}
数量: {amount}股
金额: ¥{total:.2f}

时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        
        return self.send_text(text)
    
    def send_alert(self, level: str, message: str, details: Optional[Dict] = None) -> bool:
        """
        发送告警
        
        Args:
            level: 告警级别（info/warning/error/critical）
            message: 告警消息
            details: 详细信息
            
        Returns:
            是否成功
        """
        emoji_map = {
            'info': 'ℹ️',
            'warning': '⚠️',
            'error': '❌',
            'critical': '🔥'
        }
        
        emoji = emoji_map.get(level, '📢')
        
        text = f"""{emoji} **系统告警 [{level.upper()}]**

{message}
"""
        
        if details:
            text += "\n详细信息:\n"
            for key, value in details.items():
                text += f"- {key}: {value}\n"
        
        text += f"\n时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        
        return self.send_text(text)
    
    def send_daily_report(self, portfolio: Dict, trades: List[Dict]) -> bool:
        """
        发送每日报告
        
        Args:
            portfolio: 投资组合
            trades: 今日交易
            
        Returns:
            是否成功
        """
        total_value = portfolio.get('total_value', 0)
        available = portfolio.get('available', 0)
        positions = portfolio.get('positions', [])
        
        # 计算持仓市值
        position_value = sum([p.get('current_price', 0) * p.get('shares', 0) for p in positions])
        
        # 计算总盈亏
        total_profit = sum([(p.get('current_price', 0) - p.get('cost_price', 0)) * p.get('shares', 0) 
                          for p in positions])
        
        text = f"""📊 **每日交易报告**

💰 **资金概况**
- 总资产: ¥{total_value:,.2f}
- 持仓市值: ¥{position_value:,.2f}
- 可用资金: ¥{available:,.2f}
- 总盈亏: ¥{total_profit:,.2f}

📈 **持仓明细** ({len(positions)}只)
"""
        
        for pos in positions:
            code = pos.get('code', '')
            name = pos.get('name', '')
            shares = pos.get('shares', 0)
            cost = pos.get('cost_price', 0)
            current = pos.get('current_price', 0)
            profit_pct = (current - cost) / cost * 100 if cost > 0 else 0
            profit_emoji = "🔴" if profit_pct < 0 else "🟢"
            
            text += f"{profit_emoji} {name}({code}): {shares}股, 盈亏 {profit_pct:+.2f}%\n"
        
        text += f"""
📝 **今日交易** ({len(trades)}笔)
"""
        
        if trades:
            for trade in trades:
                action = "买入" if trade.get('action') == 'buy' else "卖出"
                text += f"- {trade.get('stock_name', '')} {action} {trade.get('amount')}股 @ ¥{trade.get('price')}\n"
        else:
            text += "无交易\n"
        
        text += f"\n⏰ 报告时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        
        return self.send_text(text)
    
    def send_signal_alert(self, signal: Dict) -> bool:
        """
        发送交易信号告警
        
        Args:
            signal: 交易信号
            
        Returns:
            是否成功
        """
        stock_code = signal.get('stock_code', '')
        signal_type = signal.get('type', '')  # buy/sell
        score = signal.get('score', 0)
        reasons = signal.get('reasons', [])
        
        emoji = "🟢" if signal_type == "buy" else "🔴"
        signal_text = "买入信号" if signal_type == "buy" else "卖出信号"
        
        text = f"""{emoji} **{signal_text}**

股票: {stock_code}
得分: {score:.1f}分

原因:
"""
        
        for reason in reasons:
            text += f"- {reason}\n"
        
        text += f"\n时间: {datetime.now().strftime('%H:%M:%S')}"
        
        return self.send_text(text)


if __name__ == "__main__":
    # 测试代码
    config = {
        'feishu': {
            'webhook': '',  # 填入实际webhook
            'secret': ''
        }
    }
    
    notifier = Notifier(config)
    
    # 测试发送文本
    print("测试发送文本:")
    # notifier.send_text("这是一条测试消息")
    
    # 测试交易通知
    print("\n测试交易通知:")
    trade_info = {
        'action': 'buy',
        'stock_code': '600519',
        'stock_name': '贵州茅台',
        'price': 1800.0,
        'amount': 100
    }
    # notifier.send_trade_notification(trade_info)
