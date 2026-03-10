#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股每日投资计划生成器
使用东方财富/新浪免费API获取数据
"""

import json
import urllib.request
import urllib.error
from datetime import datetime
import re

# ============ 配置区 ============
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
    
    # 新浪财经 API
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
            
            if not data:  # 空数据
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
                    # 计算涨跌幅
                    if result[code]['last_close'] > 0:
                        change = result[code]['price'] - result[code]['last_close']
                        result[code]['change_pct'] = (change / result[code]['last_close']) * 100
                    else:
                        result[code]['change_pct'] = 0
                except (ValueError, IndexError):
                    continue
    
    return result

def get_eastmoney_data(codes):
    """从东方财富获取数据 (备用)"""
    results = {}
    for code, name in codes:
        # 判断市场
        market = 'sh' if code.startswith('6') else 'sz'
        secid = f"{market}.{code}"
        
        url = f"http://push2.eastmoney.com/api/qt/stock/get?secid={secid}&fields=f43,f44,f45,f46,f47,f48,f50,f51,f52,f58,f169,f170,f171"
        
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode())
                if data and 'data' in data and data['data']:
                    d = data['data']
                    results[code] = {
                        'name': name,
                        'price': d.get('f43', 0) / 100 if d.get('f43') else 0,
                        'high': d.get('f44', 0) / 100 if d.get('f44') else 0,
                        'low': d.get('f45', 0) / 100 if d.get('f45') else 0,
                        'open': d.get('f46', 0) / 100 if d.get('f46') else 0,
                        'last_close': d.get('f60', 0) / 100 if d.get('f60') else 0,
                        'volume': d.get('f47', 0),
                        'change_pct': d.get('f170', 0) / 100 if d.get('f170') else 0,
                    }
        except Exception as e:
            print(f"获取 {code} 数据失败: {e}")
    
    return results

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
    
    # 获取个股数据 (新浪格式需要市场前缀)
    stock_codes = []
    for code, _ in WATCH_LIST:
        if code.startswith('6'):
            stock_codes.append(f"sh{code}")
        else:
            stock_codes.append(f"sz{code}")
    stock_data = get_sina_stock_data(stock_codes)
    
    # 如果新浪失败，尝试东方财富
    if not stock_data:
        stock_data = get_eastmoney_data(WATCH_LIST)
    
    # 生成报告
    report = f"""📊 **每日A股投资计划**
📅 {date_str} {weekday}

━━━━━━━━━━━━━━━━━━━━━━

## 🌏 大盘概况

"""
    
    # 大盘数据
    for code, name in INDEX_LIST:
        if code in index_data:
            d = index_data[code]
            change_emoji = "🟢" if d['change_pct'] >= 0 else "🔴"
            report += f"**{name}**: {d['price']:.2f} {change_emoji} {d['change_pct']:+.2f}%\n"
        else:
            report += f"**{name}**: 数据获取中...\n"
    
    report += """
━━━━━━━━━━━━━━━━━━━━━━

## 📋 关注股票分析

"""
    
    # 个股分析
    gains = []
    losses = []
    
    for code, name in WATCH_LIST:
        # 匹配带市场前缀的key
        key = f"sh{code}" if code.startswith('6') else f"sz{code}"
        if key in stock_data:
            d = stock_data[key]
            trend = analyze_trend(d)
            change_emoji = "🟢" if d['change_pct'] >= 0 else "🔴"
            
            report += f"""**{name}** ({code})
├ 现价: {d['price']:.2f}
├ 涨跌: {change_emoji} {d['change_pct']:+.2f}%
├ 最高: {d['high']:.2f} | 最低: {d['low']:.2f}
└ 趋势: {trend}

"""
            
            if d['change_pct'] >= 0:
                gains.append((name, d['change_pct']))
            else:
                losses.append((name, d['change_pct']))
        else:
            report += f"**{name}** ({code}): 数据获取中...\n\n"
    
    report += """━━━━━━━━━━━━━━━━━━━━━━

## 💡 今日投资建议

"""
    
    # 生成建议
    total_monitored = len(WATCH_LIST)
    gain_count = len(gains)
    loss_count = len(losses)
    
    if gain_count > loss_count * 1.5:
        report += """🟢 **市场情绪偏乐观**

✅ 建议：可适当加仓，关注强势板块
⚠️ 注意：设置好止盈位，控制仓位

"""
    elif loss_count > gain_count * 1.5:
        report += """🔴 **市场情绪偏谨慎**

⚠️ 建议：控制仓位，观望为主
💡 策略：逢低布局优质标的，分批建仓

"""
    else:
        report += """🟡 **市场震荡分化**

📊 建议：精选个股，波段操作
⚠️ 注意：避免追高，关注基本面

"""
    
    # 涨幅前3
    if gains:
        gains.sort(key=lambda x: x[1], reverse=True)
        report += "**📈 涨幅榜:**\n"
        for name, pct in gains[:3]:
            report += f"  • {name}: +{pct:.2f}%\n"
    
    # 跌幅前3
    if losses:
        losses.sort(key=lambda x: x[1])
        report += "\n**📉 跌幅榜:**\n"
        for name, pct in losses[:3]:
            report += f"  • {name}: {pct:.2f}%\n"
    
    report += """
━━━━━━━━━━━━━━━━━━━━━━

## ⚠️ 风险提示

• 本报告仅供参考，不构成投资建议
• 股市有风险，投资需谨慎
• 请根据自身风险承受能力决策

━━━━━━━━━━━━━━━━━━━━━━

📅 生成时间: """ + now.strftime("%Y-%m-%d %H:%M:%S")
    
    return report

def main():
    """主函数"""
    plan = generate_investment_plan()
    print(plan)
    return plan

if __name__ == "__main__":
    main()
