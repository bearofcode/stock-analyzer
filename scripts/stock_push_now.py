#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股投资计划 - 一次性推送
"""

import json
import urllib.request
from datetime import datetime, timedelta
import re

# ============ 配置区 ============

FEISHU_WEBHOOK_URL = "https://open.feishu.cn/open-apis/bot/v2/hook/e1b08c36-1c97-47bd-b0c1-bd27d52f0525"

# 总资金
TOTAL_CAPITAL = 100000  # 10万

# 关注的股票列表 (排除创业板 300xxx)
WATCH_LIST = [
    ("600519", "贵州茅台"),
    ("000001", "平安银行"),
    ("002594", "比亚迪"),
    ("600036", "招商银行"),
    ("601318", "中国平安"),
    ("000858", "五粮液"),
    ("002415", "海康威视"),
    ("601398", "工商银行"),
]

# 大盘指数 (排除创业板指)
INDEX_LIST = [
    ("sh000001", "上证指数"),
    ("sz399001", "深证成指"),
]

def get_sina_stock_data(codes):
    if not codes:
        return {}
    url = f"http://hq.sinajs.cn/list={','.join(codes)}"
    headers = {
        "Referer": "http://finance.sina.com.cn",
        "User-Agent": "Mozilla/5.0"
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            content = response.read().decode('gbk')
            return parse_sina_data(content)
    except Exception as e:
        print(f"获取数据失败: {e}")
        return {}

def parse_sina_data(content):
    result = {}
    for line in content.strip().split('\n'):
        if not line or 'hq_str_' not in line:
            continue
        match = re.match(r'var hq_str_(\w+)="(.*)";', line)
        if match:
            code, data = match.groups()
            if not data:
                continue
            parts = data.split(',')
            if len(parts) >= 32:
                try:
                    result[code] = {
                        'name': parts[0],
                        'price': float(parts[3]),
                        'high': float(parts[4]),
                        'low': float(parts[5]),
                        'last_close': float(parts[2]),
                    }
                    if result[code]['last_close'] > 0:
                        change = result[code]['price'] - result[code]['last_close']
                        result[code]['change_pct'] = (change / result[code]['last_close']) * 100
                    else:
                        result[code]['change_pct'] = 0
                except:
                    continue
    return result

def generate_plan():
    # 下周一日期
    today = datetime.now()
    days_until_monday = (7 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)
    date_str = next_monday.strftime("%Y年%m月%d日 周一")
    
    # 获取数据
    index_data = get_sina_stock_data([c for c, _ in INDEX_LIST])
    stock_codes = [f"sh{c}" if c.startswith('6') else f"sz{c}" for c, _ in WATCH_LIST]
    stock_data = get_sina_stock_data(stock_codes)
    
    content = []
    
    # 标题
    content.append({
        "tag": "div",
        "text": {
            "tag": "lark_md",
            "content": f"**📊 下周一A股投资计划**\n📅 {date_str}\n💰 可用资金: **{TOTAL_CAPITAL:,.0f}** 元"
        }
    })
    content.append({"tag": "hr"})
    
    # 大盘
    index_text = "**🌏 大盘概况**\n"
    for code, name in INDEX_LIST:
        if code in index_data:
            d = index_data[code]
            emoji = "🟢" if d['change_pct'] >= 0 else "🔴"
            index_text += f"{name}: {d['price']:.2f} {emoji} {d['change_pct']:+.2f}%\n"
    content.append({
        "tag": "div",
        "text": {"tag": "lark_md", "content": index_text.strip()}
    })
    content.append({"tag": "hr"})
    
    # 个股 + 建议仓位
    stock_text = "**📋 关注股票 & 建议仓位**\n\n"
    gains, losses = [], []
    
    for code, name in WATCH_LIST:
        key = f"sh{code}" if code.startswith('6') else f"sz{code}"
        if key in stock_data:
            d = stock_data[key]
            emoji = "🟢" if d['change_pct'] >= 0 else "🔴"
            
            # 建议仓位 (基于趋势)
            if d['change_pct'] > 2:
                pos_pct = 20
                advice = "可加仓"
            elif d['change_pct'] > 0:
                pos_pct = 15
                advice = "持有"
            elif d['change_pct'] > -2:
                pos_pct = 10
                advice = "观望"
            else:
                pos_pct = 5
                advice = "减仓"
            
            pos_amount = int(TOTAL_CAPITAL * pos_pct / 100)
            shares = int(pos_amount / d['price'] / 100) * 100  # 整手
            
            stock_text += f"**{name}** ({code})\n"
            stock_text += f"├ 现价: {d['price']:.2f} | {emoji} {d['change_pct']:+.2f}%\n"
            stock_text += f"├ 建议仓位: {pos_pct}% (~{shares}手, {shares*d['price']:,.0f}元)\n"
            stock_text += f"└ 操作: {advice}\n\n"
            
            if d['change_pct'] >= 0:
                gains.append((name, d['change_pct']))
            else:
                losses.append((name, d['change_pct']))
    
    content.append({
        "tag": "div",
        "text": {"tag": "lark_md", "content": stock_text.strip()}
    })
    content.append({"tag": "hr"})
    
    # 投资建议
    gain_count = len(gains)
    loss_count = len(losses)
    
    if gain_count > loss_count * 1.5:
        market = "🟢 市场偏强"
        strategy = "可适当加仓，关注强势股回调机会"
    elif loss_count > gain_count * 1.5:
        market = "🔴 市场偏弱"
        strategy = "控制仓位，等待企稳信号"
    else:
        market = "🟡 市场震荡"
        strategy = "精选个股，分批建仓"
    
    advice_text = f"""**💡 下周一策略**

{market}

**资金分配建议:**
• 总仓位: 60-70% (6-7万)
• 保留现金: 30-40% (3-4万)

**操作策略:**
{strategy}

**止损纪律:**
• 个股止损位: -5%
• 总仓位止损: -3%"""
    
    content.append({
        "tag": "div",
        "text": {"tag": "lark_md", "content": advice_text}
    })
    content.append({"tag": "hr"})
    
    # 涨跌榜
    if gains:
        gains.sort(key=lambda x: x[1], reverse=True)
        content.append({
            "tag": "div",
            "text": {"tag": "lark_md", "content": "**📈 涨幅榜:** " + " | ".join([f"{n} +{p:.2f}%" for n, p in gains[:3]])}
        })
    if losses:
        losses.sort(key=lambda x: x[1])
        content.append({
            "tag": "div",
            "text": {"tag": "lark_md", "content": "**📉 跌幅榜:** " + " | ".join([f"{n} {p:.2f}%" for n, p in losses[:3]])}
        })
    
    content.append({"tag": "hr"})
    content.append({
        "tag": "note",
        "elements": [{"tag": "plain_text", "content": "⚠️ 仅供参考，不构成投资建议。股市有风险，投资需谨慎。"}]
    })
    
    return {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "elements": content
        }
    }

def send(message):
    data = json.dumps(message).encode('utf-8')
    req = urllib.request.Request(FEISHU_WEBHOOK_URL, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode())
            if result.get('StatusCode') == 0:
                print("✅ 推送成功!")
                return True
            else:
                print(f"❌ 推送失败: {result}")
                return False
    except Exception as e:
        print(f"❌ 异常: {e}")
        return False

if __name__ == "__main__":
    print("📊 生成下周一投资计划...")
    msg = generate_plan()
    send(msg)
