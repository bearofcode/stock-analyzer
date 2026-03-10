#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股投资计划 - 飞书推送版
每天开盘前自动推送投资计划到飞书
"""

import json
import urllib.request
import urllib.error
from datetime import datetime
import re
import sys
import os

# ============ 配置区 ============

# 飞书 Webhook URL (需要在飞书群中创建自定义机器人获取)
# 设置环境变量: export FEISHU_WEBHOOK_URL="https://open.feishu.cn/open-apis/bot/v2/hook/xxx"
FEISHU_WEBHOOK_URL = os.environ.get('FEISHU_WEBHOOK_URL', '')

# 关注的股票列表 (代码, 名称)
WATCH_LIST = [
    ("600519", "贵州茅台"),
    ("000001", "平安银行"),
    ("300750", "宁德时代"),
    ("002594", "比亚迪"),
    ("600036", "招商银行"),
    ("601318", "中国平安"),
    ("000858", "五粮液"),
    ("002415", "海康威视"),
]

# 大盘指数
INDEX_LIST = [
    ("sh000001", "上证指数"),
    ("sz399001", "深证成指"),
    ("sz399006", "创业板指"),
]

def get_sina_stock_data(codes):
    """从新浪财经获取股票数据"""
    if not codes:
        return {}
    
    url = f"http://hq.sinajs.cn/list={','.join(codes)}"
    
    headers = {
        "Referer": "http://finance.sina.com.cn",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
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
    """解析新浪返回的数据"""
    result = {}
    lines = content.strip().split('\n')
    
    for line in lines:
        if not line or 'hq_str_' not in line:
            continue
        
        match = re.match(r'var hq_str_(\w+)="(.*)";', line)
        if match:
            code = match.group(1)
            data = match.group(2)
            
            if not data:
                continue
            
            parts = data.split(',')
            if len(parts) >= 32:
                try:
                    result[code] = {
                        'name': parts[0],
                        'open': float(parts[1]),
                        'last_close': float(parts[2]),
                        'price': float(parts[3]),
                        'high': float(parts[4]),
                        'low': float(parts[5]),
                        'volume': int(parts[8]),
                        'amount': float(parts[9]),
                        'date': parts[30],
                        'time': parts[31],
                    }
                    if result[code]['last_close'] > 0:
                        change = result[code]['price'] - result[code]['last_close']
                        result[code]['change_pct'] = (change / result[code]['last_close']) * 100
                    else:
                        result[code]['change_pct'] = 0
                except (ValueError, IndexError):
                    continue
    
    return result

def analyze_trend(data):
    """简单趋势分析"""
    if not data or data.get('price', 0) == 0:
        return "数据异常"
    
    change_pct = data.get('change_pct', 0)
    
    if change_pct > 5:
        return "强势上涨 📈"
    elif change_pct > 2:
        return "上涨 📈"
    elif change_pct > 0:
        return "微涨 📊"
    elif change_pct > -2:
        return "微跌 📉"
    elif change_pct > -5:
        return "下跌 📉"
    else:
        return "大幅下跌 ⚠️"

def generate_investment_plan():
    """生成投资计划"""
    now = datetime.now()
    date_str = now.strftime("%Y年%m月%d日")
    weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.weekday()]
    
    # 获取大盘数据
    index_codes = [code for code, _ in INDEX_LIST]
    index_data = get_sina_stock_data(index_codes)
    
    # 获取个股数据
    stock_codes = []
    for code, _ in WATCH_LIST:
        if code.startswith('6'):
            stock_codes.append(f"sh{code}")
        else:
            stock_codes.append(f"sz{code}")
    stock_data = get_sina_stock_data(stock_codes)
    
    # 生成飞书卡片格式
    content = []
    
    # 标题
    content.append({
        "tag": "div",
        "text": {
            "tag": "lark_md",
            "content": f"**📊 每日A股投资计划**\n📅 {date_str} {weekday}"
        }
    })
    
    content.append({"tag": "hr"})
    
    # 大盘概况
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
    
    # 个股分析
    stock_text = "**📋 关注股票分析**\n\n"
    gains = []
    losses = []
    
    for code, name in WATCH_LIST:
        key = f"sh{code}" if code.startswith('6') else f"sz{code}"
        if key in stock_data:
            d = stock_data[key]
            trend = analyze_trend(d)
            emoji = "🟢" if d['change_pct'] >= 0 else "🔴"
            
            stock_text += f"**{name}** ({code})\n"
            stock_text += f"├ 现价: {d['price']:.2f} | {emoji} {d['change_pct']:+.2f}%\n"
            stock_text += f"└ 趋势: {trend}\n\n"
            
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
        advice = "🟢 **市场情绪偏乐观**\n✅ 建议：可适当加仓，关注强势板块\n⚠️ 注意：设置好止盈位"
    elif loss_count > gain_count * 1.5:
        advice = "🔴 **市场情绪偏谨慎**\n⚠️ 建议：控制仓位，观望为主\n💡 策略：逢低布局优质标的"
    else:
        advice = "🟡 **市场震荡分化**\n📊 建议：精选个股，波段操作\n⚠️ 注意：避免追高"
    
    content.append({
        "tag": "div",
        "text": {"tag": "lark_md", "content": f"**💡 今日投资建议**\n{advice}"}
    })
    
    # 涨跌榜
    if gains:
        gains.sort(key=lambda x: x[1], reverse=True)
        rank_text = "**📈 涨幅榜:** " + " | ".join([f"{n} +{p:.2f}%" for n, p in gains[:3]])
        content.append({
            "tag": "div",
            "text": {"tag": "lark_md", "content": rank_text}
        })
    
    if losses:
        losses.sort(key=lambda x: x[1])
        rank_text = "**📉 跌幅榜:** " + " | ".join([f"{n} {p:.2f}%" for n, p in losses[:3]])
        content.append({
            "tag": "div",
            "text": {"tag": "lark_md", "content": rank_text}
        })
    
    content.append({"tag": "hr"})
    
    # 风险提示
    content.append({
        "tag": "note",
        "elements": [
            {"tag": "plain_text", "content": "⚠️ 本报告仅供参考，不构成投资建议。股市有风险，投资需谨慎。"}
        ]
    })
    
    # 构建飞书消息
    message = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "elements": content
        }
    }
    
    return message

def send_to_feishu(message):
    """发送到飞书"""
    if not FEISHU_WEBHOOK_URL:
        print("❌ 未配置 FEISHU_WEBHOOK_URL")
        print("请在飞书群中添加自定义机器人，获取 Webhook URL")
        print("然后设置环境变量: export FEISHU_WEBHOOK_URL='https://open.feishu.cn/open-apis/bot/v2/hook/xxx'")
        return False
    
    data = json.dumps(message).encode('utf-8')
    
    req = urllib.request.Request(
        FEISHU_WEBHOOK_URL,
        data=data,
        headers={'Content-Type': 'application/json'}
    )
    
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            result = json.loads(response.read().decode())
            if result.get('StatusCode') == 0:
                print("✅ 推送成功!")
                return True
            else:
                print(f"❌ 推送失败: {result}")
                return False
    except Exception as e:
        print(f"❌ 推送异常: {e}")
        return False

def main():
    """主函数"""
    print("🚀 生成投资计划...")
    message = generate_investment_plan()
    
    # 打印预览
    print("\n" + "="*50)
    print("📱 飞书卡片预览:")
    print("="*50)
    
    for element in message['card']['elements']:
        if element.get('tag') == 'div' and 'text' in element:
            print(element['text']['content'])
        elif element.get('tag') == 'hr':
            print("-" * 40)
    
    print("\n" + "="*50)
    
    # 发送到飞书
    if len(sys.argv) > 1 and sys.argv[1] == '--send':
        send_to_feishu(message)
    else:
        print("\n💡 提示: 添加 --send 参数推送到飞书")
    
    return message

if __name__ == "__main__":
    main()
