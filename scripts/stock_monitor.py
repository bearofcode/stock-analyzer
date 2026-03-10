#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股持仓监控 & 波动预警
- 交易时间每小时检查持仓
- 波动超过2%自动推送预警
"""

import json
import urllib.request
import re
from datetime import datetime
from pathlib import Path

# ============ 配置 ============

BASE_DIR = Path("/Users/xsky/.openclaw/workspace")
DATA_DIR = BASE_DIR / "data"
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"
ALERT_LOG_FILE = DATA_DIR / "alert_log.json"
FEISHU_WEBHOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/e1b08c36-1c97-47bd-b0c1-bd27d52f0525"

# 波动阈值 (百分比)
ALERT_THRESHOLD = 2.0  # 2%

# ============ 数据获取 ============

def get_stock_data(codes):
    if not codes:
        return {}
    url = f"http://hq.sinajs.cn/list={','.join(codes)}"
    headers = {"Referer": "http://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read().decode('gbk')
            return parse_sina(content)
    except:
        return {}

def parse_sina(content):
    result = {}
    for line in content.strip().split('\n'):
        match = re.match(r'var hq_str_(\w+)="(.*)";', line)
        if match:
            code, data = match.groups()
            if not data:
                continue
            parts = data.split(',')
            if len(parts) >= 32:
                try:
                    price = float(parts[3])
                    last_close = float(parts[2])
                    high = float(parts[4])
                    low = float(parts[5])
                    if price <= 0 or last_close <= 0:
                        continue
                    change_pct = (price - last_close) / last_close * 100
                    result[code] = {
                        'name': parts[0],
                        'price': price,
                        'high': high,
                        'low': low,
                        'last_close': last_close,
                        'change_pct': change_pct
                    }
                except:
                    continue
    return result

# ============ 持仓 & 日志 ============

def load_portfolio():
    if PORTFOLIO_FILE.exists():
        with open(PORTFOLIO_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"capital": 100000, "available": 100000, "positions": [], "history": []}

def load_alert_log():
    if ALERT_LOG_FILE.exists():
        with open(ALERT_LOG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"alerts": [], "last_prices": {}}

def save_alert_log(data):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(ALERT_LOG_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# ============ 监控逻辑 ============

def check_positions():
    """检查持仓波动"""
    portfolio = load_portfolio()
    if not portfolio['positions']:
        return None, "无持仓"
    
    alert_log = load_alert_log()
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    
    # 获取实时价格
    codes = [f"sh{p['code']}" if p['code'].startswith('6') else f"sz{p['code']}" 
             for p in portfolio['positions']]
    prices = get_stock_data(codes)
    
    alerts = []
    
    for pos in portfolio['positions']:
        key = f"sh{pos['code']}" if pos['code'].startswith('6') else f"sz{pos['code']}"
        if key not in prices:
            continue
        
        current = prices[key]
        current_price = current['price']
        change_pct = current['change_pct']
        
        # 检查日内波动
        log_key = f"{today}_{pos['code']}"
        last_price = alert_log['last_prices'].get(log_key, {}).get('price')
        
        # 计算相对上次检查的波动
        hourly_change = 0
        if last_price and last_price > 0:
            hourly_change = (current_price - last_price) / last_price * 100
        
        # 更新记录
        alert_log['last_prices'][log_key] = {
            'price': current_price,
            'time': now.strftime("%H:%M")
        }
        
        # 判断是否需要预警
        need_alert = False
        alert_reason = ""
        
        # 1. 日内涨跌幅超过阈值
        if abs(change_pct) >= ALERT_THRESHOLD:
            need_alert = True
            alert_reason = f"日内{'上涨' if change_pct > 0 else '下跌'} {abs(change_pct):.2f}%"
        
        # 2. 小时波动超过阈值
        if abs(hourly_change) >= ALERT_THRESHOLD:
            need_alert = True
            alert_reason = f"近1小时{'上涨' if hourly_change > 0 else '下跌'} {abs(hourly_change):.2f}%"
        
        if need_alert:
            # 计算盈亏
            profit = (current_price - pos['cost_price']) * pos['shares']
            profit_pct = (current_price - pos['cost_price']) / pos['cost_price'] * 100
            
            alerts.append({
                'code': pos['code'],
                'name': pos['name'],
                'price': current_price,
                'change_pct': change_pct,
                'hourly_change': hourly_change,
                'profit': profit,
                'profit_pct': profit_pct,
                'shares': pos['shares'],
                'cost_price': pos['cost_price'],
                'reason': alert_reason,
                'time': now.strftime("%H:%M")
            })
    
    save_alert_log(alert_log)
    return alerts, None

def generate_advice(alert):
    """生成操作建议"""
    change = alert['change_pct']
    profit_pct = alert['profit_pct']
    
    advice = []
    
    # 基于涨跌方向
    if change > 5:
        advice.append("📈 强势上涨，注意止盈")
        if profit_pct > 10:
            advice.append("💡 建议减仓50%锁定利润")
        elif profit_pct > 5:
            advice.append("💡 可考虑部分止盈")
    elif change > 2:
        advice.append("📈 上涨趋势，持有观察")
    elif change < -5:
        advice.append("📉 大幅下跌，注意风险")
        if profit_pct < -5:
            advice.append("⚠️ 建议止损或减仓")
    elif change < -2:
        advice.append("📉 下跌，关注支撑位")
        if profit_pct < -3:
            advice.append("💡 考虑是否止损")
    else:
        advice.append("📊 波动正常，继续持有")
    
    return "\n".join(advice)

def send_alert(alerts):
    """发送预警消息"""
    if not alerts:
        return True
    
    now = datetime.now()
    time_str = now.strftime("%H:%M")
    
    content = []
    
    # 标题
    content.append({
        "tag": "div",
        "text": {
            "tag": "lark_md",
            "content": f"**⚠️ 持仓波动预警**\n⏰ {time_str}"
        }
    })
    content.append({"tag": "hr"})
    
    # 预警详情
    for a in alerts:
        emoji = "🔴" if a['change_pct'] < 0 else "🟢"
        profit_emoji = "🔴" if a['profit'] < 0 else "🟢"
        advice = generate_advice(a)
        
        alert_text = f"""**{a['name']}** ({a['code']})

**触发原因:** {a['reason']}

├ 现价: {a['price']:.2f} | {emoji} {a['change_pct']:+.2f}%
├ 持仓: {a['shares']}股 @ {a['cost_price']:.2f}
├ 盈亏: {profit_emoji} {a['profit']:+,.0f} ({a['profit_pct']:+.2f}%)

**操作建议:**
{advice}"""
        
        content.append({
            "tag": "div",
            "text": {"tag": "lark_md", "content": alert_text}
        })
        content.append({"tag": "hr"})
    
    # 汇总
    total_profit = sum(a['profit'] for a in alerts)
    summary_emoji = "🔴" if total_profit < 0 else "🟢"
    
    content.append({
        "tag": "div",
        "text": {"tag": "lark_md", "content": f"**预警股票总盈亏:** {summary_emoji} {total_profit:+,.0f} 元"}
    })
    
    content.append({
        "tag": "note",
        "elements": [{"tag": "plain_text", "content": "⚠️ 预警仅供参考，请根据自身风险承受能力决策。"}]
    })
    
    message = {
        "msg_type": "interactive",
        "card": {"config": {"wide_screen_mode": True}, "elements": content}
    }
    
    # 发送
    data = json.dumps(message).encode('utf-8')
    req = urllib.request.Request(FEISHU_WEBHOOK, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode())
            return result.get('StatusCode') == 0
    except Exception as e:
        print(f"推送失败: {e}")
        return False

def send_heartbeat():
    """发送心跳消息（可选，确认监控在运行）"""
    now = datetime.now()
    content = [{
        "tag": "div",
        "text": {"tag": "lark_md", "content": f"💓 持仓监控运行中\n⏰ {now.strftime('%H:%M')}\n📊 监控间隔: 每小时"}
    }]
    
    message = {
        "msg_type": "interactive",
        "card": {"config": {"wide_screen_mode": True}, "elements": content}
    }
    
    data = json.dumps(message).encode('utf-8')
    req = urllib.request.Request(FEISHU_WEBHOOK, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode())
            return result.get('StatusCode') == 0
    except:
        return False

# ============ 主函数 ============

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "heartbeat":
        # 心跳模式
        send_heartbeat()
        print("💓 心跳已发送")
    else:
        # 监控模式
        print(f"🔍 检查持仓波动... ({datetime.now().strftime('%H:%M')})")
        alerts, error = check_positions()
        
        if error:
            print(f"ℹ️ {error}")
        elif alerts:
            print(f"⚠️ 发现 {len(alerts)} 个预警")
            if send_alert(alerts):
                print("✅ 预警已推送")
            else:
                print("❌ 推送失败")
        else:
            print("✅ 持仓波动正常")
