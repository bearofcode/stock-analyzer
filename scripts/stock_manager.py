#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股智能仓位调整系统 - 完整版
结合前4版专业功能 + 当前版简洁调仓
"""

import json
import urllib.request
import urllib.error
import re
from datetime import datetime, timedelta
from pathlib import Path

# ============ 配置 ============
BASE_DIR = Path("/Users/xsky/.openclaw/workspace")
DATA_DIR = BASE_DIR / "data"
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"
FEISHU_WEBHOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/e1b08c36-1c97-47bd-b0c1-bd27d52f0525"

INDEX_LIST = [("sh000001", "上证指数"), ("sz399001", "深证成指")]
EXCLUDE_PREFIX = ['300', '688', '900', '200']
EXCLUDE_SUFFIX = ['ST', '退']

# ============ 数据获取 ============

def get_stock_data(codes):
    """获取股票实时数据"""
    if not codes:
        return {}
    url = f"http://hq.sinajs.cn/list={','.join(codes)}"
    headers = {"Referer": "http://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as resp:
            content = resp.read().decode('gbk')
            result = {}
            for line in content.strip().split('\n'):
                match = re.match(r'var hq_str_(\w+)="(.*)";', line)
                if match and match.group(2):
                    parts = match.group(2).split(',')
                    if len(parts) >= 32:
                        try:
                            name = parts[0]
                            if any(s in name for s in EXCLUDE_SUFFIX):
                                continue
                            price = float(parts[3])
                            last_close = float(parts[2])
                            result[match.group(1)] = {
                                'name': name,
                                'price': price,
                                'high': float(parts[4]),
                                'low': float(parts[5]),
                                'last_close': last_close,
                                'volume': int(parts[8]),
                                'amount': float(parts[9]),
                                'change_pct': (price - last_close) / last_close * 100 if last_close > 0 else 0
                            }
                        except:
                            continue
            return result
    except:
        return {}

def get_top_stocks():
    """动态获取涨幅榜股票"""
    url = "http://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=100&po=1&np=1&ut=bd1d9ddb04089700cf9c27f6f7426281&fltt=2&invt=2&fid=f3&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23&fields=f12,f14,f2,f3,f4,f5,f6,f7,f15,f16,f17,f18"
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "http://quote.eastmoney.com/"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15) as resp:
            data = json.loads(resp.read().decode())
            if not data or 'data' not in data or not data['data']:
                return get_fallback_stocks()
            
            stocks = []
            for item in data['data'].get('diff', []):
                code = item.get('f12', '')
                name = item.get('f14', '')
                
                if any(code.startswith(p) for p in EXCLUDE_PREFIX):
                    continue
                if any(s in name for s in EXCLUDE_SUFFIX):
                    continue
                
                stocks.append({
                    'code': code,
                    'name': name,
                    'price': item.get('f2', 0) / 100 if item.get('f2') else 0,
                    'change_pct': item.get('f3', 0) / 100 if item.get('f3') else 0,
                    'high': item.get('f15', 0) / 100 if item.get('f15') else 0,
                    'low': item.get('f16', 0) / 100 if item.get('f16') else 0,
                    'volume': item.get('f5', 0),
                    'amount': item.get('f6', 0),
                })
            
            if len(stocks) >= 20:
                return stocks
    except Exception as e:
        print(f"获取涨幅榜失败: {e}")
    
    return get_fallback_stocks()

def get_fallback_stocks():
    """备用股票池"""
    fallback = [
        ("600519", "贵州茅台"), ("000001", "平安银行"), ("600036", "招商银行"),
        ("601318", "中国平安"), ("000858", "五粮液"), ("002415", "海康威视"),
        ("601398", "工商银行"), ("600276", "恒瑞医药"), ("000333", "美的集团"),
        ("600000", "浦发银行"), ("601166", "兴业银行"), ("600030", "中信证券"),
        ("000002", "万科A"), ("002594", "比亚迪"), ("601888", "中国中免"),
        ("600887", "伊利股份"), ("000568", "泸州老窖"), ("002304", "洋河股份"),
        ("601012", "隆基绿能"), ("600309", "万华化学"), ("000063", "中兴通讯"),
        ("002475", "立讯精密"), ("600900", "长江电力"), ("601899", "紫金矿业"),
        ("600585", "海螺水泥"), ("000725", "京东方A"), ("002352", "顺丰控股"),
        ("603259", "药明康德"), ("600048", "保利发展"), ("601288", "农业银行"),
        ("600702", "舍得酒业"),
    ]
    codes = [f"sh{c}" if c.startswith('6') else f"sz{c}" for c, _ in fallback]
    prices = get_stock_data(codes)
    stocks = []
    for code, name in fallback:
        key = f"sh{code}" if code.startswith('6') else f"sz{code}"
        if key in prices:
            d = prices[key]
            stocks.append({
                'code': code, 'name': name, 'price': d['price'],
                'change_pct': d['change_pct'], 'high': d['high'], 'low': d['low'],
                'volume': d.get('volume', 0), 'amount': d.get('amount', 0),
                'last_close': d.get('last_close', d['price'])
            })
    return stocks

def get_news():
    """获取市场新闻"""
    try:
        url = "http://newsapi.eastmoney.com/kuaixun/v1/getlist_102_ajaxResult_50_1_.html"
        headers = {"User-Agent": "Mozilla/5.0", "Referer": "http://www.eastmoney.com/"}
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as resp:
            data = json.loads(resp.read().decode())
            return [item.get('title', '') for item in data.get('data', [])[:5]]
    except:
        return []

def analyze_news(news_list):
    """分析新闻对板块的影响"""
    sectors = {
        '白酒': ['白酒', '茅台', '五粮液', '舍得', '酒'],
        '银行': ['银行', '金融', '利率', 'LPR'],
        '新能源': ['新能源', '光伏', '风电', '储能', '锂电', '比亚迪'],
        '医药': ['医药', '医疗', '药', '疫苗', '医保'],
        '科技': ['科技', '芯片', '半导体', 'AI', '人工智能', '5G'],
        '消费': ['消费', '零售', '电商', '旅游'],
    }
    positive = ['利好', '上涨', '增长', '突破', '支持', '提振', '复苏']
    negative = ['利空', '下跌', '风险', '下滑', '亏损', '调控', '收紧']
    
    impact = {}
    for news in news_list:
        for sector, keywords in sectors.items():
            if any(kw in news for kw in keywords):
                if sector not in impact:
                    impact[sector] = {'sentiment': 0, 'news': []}
                impact[sector]['news'].append(news)
                
                if any(kw in news for kw in positive):
                    impact[sector]['sentiment'] += 1
                elif any(kw in news for kw in negative):
                    impact[sector]['sentiment'] -= 1
    
    return impact

# ============ 专业概率模型 ============

def calc_profit_probability(stock, news_impact=None, position=None):
    """
    专业盈利概率计算模型
    基于技术分析指标：
    1. 趋势强度 (30分)
    2. KDJ动量 (25分)
    3. 价格位置 (20分)
    4. 量价关系 (15分)
    5. 持仓成本 (10分)
    """
    prob = 50
    
    # 1. 趋势强度 (30分)
    change = stock.get('change_pct', 0)
    if change > 7:
        prob += 8
    elif change > 5:
        prob += 20
    elif change > 3:
        prob += 15
    elif change > 1.5:
        prob += 10
    elif change > 0:
        prob += 4
    elif change > -1.5:
        prob -= 3
    elif change > -3:
        prob -= 10
    elif change > -5:
        prob -= 8
    else:
        prob += 5
    
    # 2. KDJ动量 (25分)
    high = stock.get('high', 0)
    low = stock.get('low', 0)
    price = stock.get('price', 0)
    
    if high > low and price > 0:
        rsv = (price - low) / (high - low) * 100
        if rsv < 20:
            prob += 18
        elif rsv > 80:
            prob -= 12
        elif rsv < 40:
            prob += 8
        elif rsv > 60:
            prob -= 4
    
    # 3. 价格位置 (20分)
    last_close = stock.get('last_close', price)
    if high > low and last_close > 0:
        volatility = (high - low) / last_close * 100
        if 2 < volatility < 5:
            prob += 8
        elif volatility > 8:
            prob -= 5
        
        position_in_range = (price - low) / (high - low)
        if position_in_range < 0.25:
            prob += 10
        elif position_in_range < 0.4:
            prob += 5
        elif position_in_range > 0.85:
            prob -= 8
        elif position_in_range > 0.75:
            prob -= 4
    
    # 4. 量价关系 (15分)
    volume = stock.get('volume', 0)
    if change > 0 and volume > 1000000:
        prob += 10
    elif change > 0 and volume > 500000:
        prob += 5
    elif change < 0 and volume > 1000000:
        prob += 3
    elif change < 0 and volume < 200000:
        prob += 5
    
    # 5. 新闻影响
    if news_impact:
        name = stock.get('name', '')
        for sector, data in news_impact.items():
            if sector in name or any(kw in name for kw in ['酒', '银', '行', '电', '药', '能']):
                prob += data['sentiment'] * 3
                break
    
    # 6. 持仓成本
    if position and position.get('cost_price'):
        cost = position['cost_price']
        profit_pct = (price - cost) / cost * 100
        if profit_pct < -10:
            prob -= 5
        elif profit_pct < -5:
            prob -= 2
        elif profit_pct > 15:
            prob -= 8
        elif profit_pct > 10:
            prob -= 4
        elif profit_pct > 5:
            prob -= 2
    
    return max(15, min(85, int(prob)))

def calc_buy_plan(stock, available_capital, prob):
    """计算买入计划"""
    price = stock.get('price', 0)
    high = stock.get('high', price)
    low = stock.get('low', price)
    
    if price <= 0:
        return None
    
    # 建议买入价
    if prob >= 70:
        buy_price = price
        buy_timing = "可现价买入"
    elif prob >= 60:
        buy_price = round(low + (price - low) * 0.3, 2)
        buy_timing = "回调至支撑位买入"
    elif prob >= 50:
        buy_price = round(low * 1.01, 2)
        buy_timing = "观望，逢低轻仓"
    else:
        return None
    
    # 资金分配
    if prob >= 70:
        position_pct = 0.20
    elif prob >= 60:
        position_pct = 0.15
    else:
        position_pct = 0.10
    
    buy_amount = int(available_capital * position_pct)
    shares = int(buy_amount / buy_price / 100) * 100 if buy_price > 0 else 0
    actual_amount = shares * buy_price
    
    # 止损止盈
    if high > low and low > 0:
        volatility = (high - low) / low
        if volatility > 0.05:
            stop_loss_pct = 0.05
        elif volatility > 0.03:
            stop_loss_pct = 0.04
        else:
            stop_loss_pct = 0.03
    else:
        stop_loss_pct = 0.04
    
    stop_price = round(buy_price * (1 - stop_loss_pct), 2)
    
    if prob >= 70:
        take_profit_pct = 0.10
    elif prob >= 60:
        take_profit_pct = 0.08
    else:
        take_profit_pct = 0.05
    
    take_profit_price = round(buy_price * (1 + take_profit_pct), 2)
    
    return {
        'buy_price': buy_price,
        'shares': shares,
        'amount': actual_amount,
        'stop_price': stop_price,
        'take_profit_price': take_profit_price,
        'timing': buy_timing,
        'risk_reward': f"1:{take_profit_pct/stop_loss_pct:.1f}"
    }

# ============ 持仓管理 ============

def load_portfolio():
    if PORTFOLIO_FILE.exists():
        with open(PORTFOLIO_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"capital": 100000, "available": 100000, "positions": [], "history": []}

def save_portfolio(data):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(PORTFOLIO_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def record_buy(code, name, shares, price, date=None):
    portfolio = load_portfolio()
    cost = shares * price
    if cost > portfolio['available']:
        return False, f"资金不足! 可用: {portfolio['available']:,.0f}"
    
    existing = next((p for p in portfolio['positions'] if p['code'] == code), None)
    if existing:
        total_shares = existing['shares'] + shares
        total_cost = existing['shares'] * existing['cost_price'] + cost
        existing['cost_price'] = total_cost / total_shares
        existing['shares'] = total_shares
    else:
        portfolio['positions'].append({
            'code': code, 'name': name, 'shares': shares, 'cost_price': price,
            'buy_date': date or datetime.now().strftime("%Y-%m-%d")
        })
    
    portfolio['available'] -= cost
    portfolio['history'].append({
        'type': 'buy', 'code': code, 'name': name, 'shares': shares, 'price': price,
        'date': date or datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    save_portfolio(portfolio)
    return True, f"买入成功: {name} {shares}股 @ {price:.2f}"

def record_sell(code, name, shares, price, date=None):
    portfolio = load_portfolio()
    existing = next((p for p in portfolio['positions'] if p['code'] == code), None)
    if not existing:
        return False, f"未持有 {name}"
    if shares > existing['shares']:
        return False, f"持仓不足! 当前: {existing['shares']}股"
    
    profit = (price - existing['cost_price']) * shares
    profit_pct = (price - existing['cost_price']) / existing['cost_price'] * 100
    
    existing['shares'] -= shares
    if existing['shares'] == 0:
        portfolio['positions'].remove(existing)
    
    portfolio['available'] += shares * price
    portfolio['history'].append({
        'type': 'sell', 'code': code, 'name': name, 'shares': shares, 'price': price,
        'profit': profit, 'profit_pct': profit_pct,
        'date': date or datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    save_portfolio(portfolio)
    return True, f"卖出成功: {name} {shares}股 @ {price:.2f}, 盈亏: {profit:+,.0f} ({profit_pct:+.2f}%)"

def get_position_summary(news_impact=None):
    portfolio = load_portfolio()
    if not portfolio['positions']:
        return {'capital': portfolio['capital'], 'available': portfolio['available'],
                'total_value': portfolio['available'], 'total_profit': 0, 'positions': []}
    
    codes = [f"sh{p['code']}" if p['code'].startswith('6') else f"sz{p['code']}" for p in portfolio['positions']]
    prices = get_stock_data(codes)
    
    summary = []
    total_value = portfolio['available']
    total_profit = 0
    
    for pos in portfolio['positions']:
        key = f"sh{pos['code']}" if pos['code'].startswith('6') else f"sz{pos['code']}"
        current = prices.get(key, {})
        current_price = current.get('price', pos['cost_price'])
        
        market_value = pos['shares'] * current_price
        profit = market_value - pos['shares'] * pos['cost_price']
        profit_pct = (current_price - pos['cost_price']) / pos['cost_price'] * 100
        
        prob = calc_profit_probability(current or {'price': current_price, 'change_pct': 0}, news_impact, pos)
        
        total_value += market_value
        total_profit += profit
        
        summary.append({
            **pos, 'current_price': current_price, 'market_value': market_value,
            'profit': profit, 'profit_pct': profit_pct, 'profit_prob': prob,
            'change_pct': current.get('change_pct', 0)
        })
    
    return {
        'capital': portfolio['capital'],
        'available': portfolio['available'],
        'total_value': total_value,
        'total_profit': total_profit,
        'positions': summary
    }

# ============ 生成计划 ============

def generate_plan():
    """生成计划 - 只推送一次"""
    
    # 日期
    today = datetime.now()
    days_ahead = (7 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 1
    next_trade = today + timedelta(days=days_ahead)
    date_str = next_trade.strftime("%Y年%m月%d日")
    
    # 获取数据
    news_items = get_news()
    news_impact = analyze_news(news_items)
    index_data = get_stock_data([c for c, _ in INDEX_LIST])
    position_summary = get_position_summary(news_impact)
    
    # 获取推荐股票
    top_stocks = get_top_stocks()
    for s in top_stocks:
        s['prob'] = calc_profit_probability(s, news_impact)
        # 新闻影响调整
        name = s.get('name', '')
        for sector, data in news_impact.items():
            if sector in name or any(kw in name for kw in ['酒', '银', '药', '电', '能', '医', '科']):
                s['prob'] = min(85, max(15, s['prob'] + data['sentiment'] * 3))
                break
    
    top_stocks.sort(key=lambda x: x['prob'], reverse=True)
    selected_stocks = [s for s in top_stocks if s['prob'] >= 60][:10]
    
    min_prob = 55
    while len(selected_stocks) < 10 and min_prob >= 30:
        selected_stocks = [s for s in top_stocks if s['prob'] >= min_prob][:10]
        min_prob -= 5
    
    # 分析持仓
    held_codes = {p['code'] for p in position_summary['positions']}
    available = position_summary['available']
    total_capital = position_summary['total_value']
    
    adjustments = []
    sell_actions = []
    
    for pos in position_summary['positions']:
        prob = pos['profit_prob']
        profit_pct = pos['profit_pct']
        
        # 生成简洁理由
        reasons = []
        if prob < 45:
            reasons.append(f"概率{prob}%低")
        elif prob >= 65:
            reasons.append(f"概率{prob}%高")
        
        if profit_pct > 10:
            reasons.append(f"盈利{profit_pct:.0f}%")
        elif profit_pct < -5:
            reasons.append(f"亏损{profit_pct:.0f}%")
        
        # 新闻影响
        name = pos['name']
        for sector, data in news_impact.items():
            if sector in name:
                if data['sentiment'] > 0:
                    reasons.append(f"{sector}利好")
                elif data['sentiment'] < 0:
                    reasons.append(f"{sector}利空")
                break
        
        # 决策
        if profit_pct > 10 or profit_pct < -5 or prob < 45:
            sell_pct = 50
            action = "卖出50%"
            sell_actions.append(f"{name}{action}")
        elif prob < 50:
            sell_pct = 30
            action = "卖出30%"
            sell_actions.append(f"{name}{action}")
        else:
            sell_pct = 0
            action = "持有"
        
        adjustments.append({
            **pos, 'action': action, 'sell_pct': sell_pct,
            'reason': "，".join(reasons) if reasons else "技术面正常"
        })
    
    # 计算资金
    sell_amount = sum(a['market_value'] * a['sell_pct'] / 100 for a in adjustments if a['sell_pct'] > 0)
    deploy_capital = available + sell_amount
    
    # 买入建议
    buy_list = []
    for s in selected_stocks:
        if s['code'] in held_codes:
            continue
        if deploy_capital - sum(b['amount'] for b in buy_list) >= 10000:
            buy_plan = calc_buy_plan(s, deploy_capital - sum(b['amount'] for b in buy_list), s['prob'])
            if buy_plan and buy_plan['shares'] > 0:
                buy_list.append({
                    'name': s['name'], 'code': s['code'], 'price': s['price'],
                    'shares': buy_plan['shares'], 'amount': buy_plan['amount'],
                    'prob': s['prob'], 'buy_plan': buy_plan
                })
        if len(buy_list) >= 3:
            break
    
    # ========== 构建消息 ==========
    content = []
    
    # 标题
    content.append({
        "tag": "div",
        "text": {"tag": "lark_md", "content": f"**📊 A股仓位调整计划** | {date_str}\n💰 总资产: **{total_capital:,.0f}** 元"}
    })
    content.append({"tag": "hr"})
    
    # 一句话调仓建议（当前版本）
    parts = []
    if sell_actions:
        parts.append("、".join(sell_actions))
    if buy_list:
        parts.append("买入" + "、".join([b['name'] for b in buy_list]))
    
    summary = "**📌 调仓建议:** " + (" → ".join(parts) if parts else "持仓保持不变")
    
    # 添加简洁原因
    if adjustments:
        reasons_list = []
        for a in adjustments:
            if a['sell_pct'] > 0:
                reasons_list.append(f"{a['name']}({a['reason']})")
        if reasons_list:
            summary += f"\n_原因: {'; '.join(reasons_list[:2])}_"
    
    content.append({"tag": "div", "text": {"tag": "lark_md", "content": summary}})
    content.append({"tag": "hr"})
    
    # 大盘概况（前4版）
    if index_data:
        index_text = "**🌏 大盘概况**\n"
        for code, name in INDEX_LIST:
            if code in index_data:
                d = index_data[code]
                emoji = "🟢" if d['change_pct'] >= 0 else "🔴"
                index_text += f"{name}: {d['price']:.2f} {emoji} {d['change_pct']:+.2f}%\n"
        content.append({"tag": "div", "text": {"tag": "lark_md", "content": index_text.strip()}})
        content.append({"tag": "hr"})
    
    # 市场资讯（前4版）
    if news_items:
        news_text = "**📰 市场资讯**\n"
        for i, news in enumerate(news_items[:3], 1):
            news_text += f"{i}. {news}\n"
        
        if news_impact:
            hot_sectors = []
            for sector, data in news_impact.items():
                if data['sentiment'] != 0:
                    emoji = "🔥" if data['sentiment'] > 0 else "⚠️"
                    hot_sectors.append(f"{sector}{emoji}")
            if hot_sectors:
                news_text += f"\n**板块影响:** {' '.join(hot_sectors[:3])}"
        
        content.append({"tag": "div", "text": {"tag": "lark_md", "content": news_text.strip()}})
        content.append({"tag": "hr"})
    
    # 当前持仓分析（前4版）
    if adjustments:
        pos_text = "**📦 当前持仓分析**\n\n"
        for a in adjustments:
            emoji = "🟢" if a['profit'] >= 0 else "🔴"
            prob_emoji = "🟢🟢🟢" if a['profit_prob'] >= 70 else "🟢🟢" if a['profit_prob'] >= 55 else "🟢" if a['profit_prob'] >= 45 else "🟡"
            
            pos_text += f"**{a['name']}** ({a['code']})\n"
            pos_text += f"├ 持仓: {a['shares']}股 @ {a['cost_price']:.2f}\n"
            pos_text += f"├ 市值: {a['market_value']:,.0f}元 ({a['market_value']/total_capital*100:.1f}%)\n"
            pos_text += f"├ 盈亏: {emoji} {a['profit']:+,.0f} ({a['profit_pct']:+.2f}%)\n"
            pos_text += f"├ 盈利概率: {prob_emoji} {a['profit_prob']}%\n"
            
            if a['sell_pct'] > 0:
                pos_text += f"└ 📤 **{a['action']}** - {a['reason']}\n\n"
            else:
                pos_text += f"└ ✅ **继续持有**\n\n"
        
        content.append({"tag": "div", "text": {"tag": "lark_md", "content": pos_text.strip()}})
        content.append({"tag": "hr"})
    
    # 新仓位配置计划（前4版）
    config_text = "**🎯 新仓位配置计划**\n\n"
    config_text += f"_可调配资金: {deploy_capital:,.0f}元_\n\n"
    
    for i, b in enumerate(buy_list, 1):
        bp = b['buy_plan']
        emoji = "🟢" if b['prob'] >= 60 else "🟡"
        prob_emoji = "🟢🟢🟢" if b['prob'] >= 70 else "🟢🟢" if b['prob'] >= 60 else "🟢"
        
        config_text += f"**{i}. {b['name']}** ({b['code']})\n"
        config_text += f"├ 现价: {b['price']:.2f} | 盈利概率: {prob_emoji} **{b['prob']}%**\n"
        config_text += f"│\n"
        config_text += f"├ **📥 买入计划:**\n"
        config_text += f"│  目标仓位: {bp['amount']:,.0f}元 ({bp['amount']/total_capital*100:.0f}%)\n"
        config_text += f"│  买入股数: {bp['shares']}股\n"
        config_text += f"│  建议买入价: {bp['buy_price']:.2f}\n"
        config_text += f"│  止损价: {bp['stop_price']:.2f}\n"
        config_text += f"│  止盈价: {bp['take_profit_price']:.2f}\n"
        config_text += f"└ 盈亏比: {bp['risk_reward']}\n\n"
    
    content.append({"tag": "div", "text": {"tag": "lark_md", "content": config_text.strip()}})
    content.append({"tag": "hr"})
    
    # 仓位调整汇总（当前版本）
    after_sell = available + sell_amount
    after_buy = after_sell - sum(b['amount'] for b in buy_list)
    
    summary_text = f"""**📊 仓位调整汇总**

**当前状态:**
• 持仓市值: {total_capital - available:,.0f}元 ({(total_capital - available)/total_capital*100:.1f}%)
• 可用资金: {available:,.0f}元 ({available/total_capital*100:.1f}%)

**今日调仓:**
• 卖出: {sell_amount:,.0f}元
• 买入: {sum(b['amount'] for b in buy_list):,.0f}元
• 净调仓: {sum(b['amount'] for b in buy_list) - sell_amount:+,.0f}元

**调整后预计:**
• 可用资金: {after_buy:,.0f}元 ({after_buy/total_capital*100:.1f}%)"""
    
    content.append({"tag": "div", "text": {"tag": "lark_md", "content": summary_text}})
    
    return {"msg_type": "interactive", "card": {"config": {"wide_screen_mode": True}, "elements": content}}

def send_to_feishu(message):
    data = json.dumps(message).encode('utf-8')
    req = urllib.request.Request(FEISHU_WEBHOOK, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode()).get('StatusCode') == 0
    except:
        return False

# ============ 命令行 ============

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python3 stock_manager.py [plan|status|buy|sell]")
        sys.exit(0)
    
    cmd = sys.argv[1]
    
    if cmd == "plan":
        print("📊 生成仓位调整计划...")
        msg = generate_plan()
        if send_to_feishu(msg):
            print("✅ 推送成功")
        else:
            print("❌ 推送失败")
    
    elif cmd == "status":
        s = get_position_summary()
        print(f"\n💰 总资产: {s['total_value']:,.0f}")
        print(f"💵 可用: {s['available']:,.0f}")
        print(f"📈 盈亏: {s['total_profit']:+,.0f}\n")
        for p in s['positions']:
            e = "🟢" if p['profit'] >= 0 else "🔴"
            print(f"• {p['name']}: {p['shares']}股 {e}{p['profit_pct']:+.1f}%")
    
    elif cmd == "buy" and len(sys.argv) >= 5:
        code, shares, price = sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
        name = sys.argv[5] if len(sys.argv) > 5 else code
        ok, msg = record_buy(code, name, shares, price)
        print(msg)
    
    elif cmd == "sell" and len(sys.argv) >= 5:
        code, shares, price = sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
        name = sys.argv[5] if len(sys.argv) > 5 else code
        ok, msg = record_sell(code, name, shares, price)
        print(msg)
