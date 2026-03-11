# 华泰证券自动化交易系统

## 🎯 项目目标

基于华泰证券专业版II的全自动量化交易系统，结合世界时事动态选股，实现无需人工干预的智能投资。

## ✨ 核心特性

- 🤖 **全自动交易** - 无需人工干预，24小时运行
- 📰 **时事驱动** - 结合全球新闻事件智能选股
- 📊 **多策略融合** - 稳健+激进混合策略
- 🛡️ **严格风控** - 自动止损止盈
- 📱 **实时推送** - 飞书消息通知
- 📈 **完整回测** - 历史数据验证策略

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────┐
│              华泰自动化交易系统                    │
└─────────────────────────────────────────────────┘
         │
         ├── 📊 行情监控模块 (Market Monitor)
         │    ├── 实时行情获取
         │    ├── K线数据采集
         │    └── 成交量监控
         │
         ├── 📰 新闻分析模块 (News Analyzer)
         │    ├── 全球新闻抓取
         │    ├── 情感分析
         │    └── 板块影响评估
         │
         ├── 🧠 策略引擎 (Strategy Engine)
         │    ├── 技术指标分析
         │    ├── 买卖信号生成
         │    └── 仓位管理
         │
         ├── 💰 交易执行模块 (Trade Executor)
         │    ├── easytrader接口
         │    ├── 自动下单
         │    └── 订单跟踪
         │
         ├── 🛡️ 风控模块 (Risk Manager)
         │    ├── 止损止盈
         │    ├── 仓位控制
         │    └── 异常告警
         │
         └── 📱 通知推送模块 (Notification)
              ├── 飞书消息
              ├── 交易报告
              └── 异常告警
```

## 📋 项目结构

```
huatai-auto-trader/
├── README.md                 # 项目说明
├── requirements.txt          # Python依赖
├── config/                   # 配置文件
│   ├── config.yaml          # 主配置
│   ├── strategy.yaml        # 策略参数
│   └── risk.yaml            # 风控参数
├── core/                     # 核心模块
│   ├── __init__.py
│   ├── market_monitor.py    # 行情监控
│   ├── news_analyzer.py     # 新闻分析
│   ├── strategy_engine.py   # 策略引擎
│   ├── trade_executor.py    # 交易执行
│   ├── risk_manager.py      # 风控管理
│   └── notifier.py          # 通知推送
├── data/                     # 数据存储
│   ├── portfolio.json       # 持仓数据
│   ├── trades.json          # 交易记录
│   └── news_cache.json      # 新闻缓存
├── scripts/                  # 运行脚本
│   ├── main.py              # 主程序入口
│   ├── backtest.py          # 回测脚本
│   └── init_account.py      # 账户初始化
├── tests/                    # 测试代码
│   ├── test_strategy.py
│   └── test_risk.py
└── docs/                     # 文档
    ├── DEPLOYMENT.md        # 部署文档
    ├── STRATEGY.md          # 策略说明
    ├── API.md               # API文档
    └── USAGE.md             # 使用手册
```

## 🚀 快速开始

### 1. 环境准备

```bash
# 克隆项目
cd ~/.openclaw/workspace/huatai-auto-trader

# 安装依赖
pip install -r requirements.txt

# 安装easytrader
pip install easytrader
```

### 2. 配置账户

```bash
# 复制配置模板
cp config/config.yaml.example config/config.yaml

# 编辑配置
vim config/config.yaml
```

### 3. 初始化账户

```bash
python scripts/init_account.py
```

### 4. 启动系统

```bash
# 前台运行（测试）
python scripts/main.py

# 后台运行（生产）
nohup python scripts/main.py > logs/auto_trader.log 2>&1 &
```

## 📊 策略说明

### 策略类型
- **稳健策略（70%仓位）**: 技术指标+均线系统
- **激进策略（30%仓位）**: 时事驱动+热点追踪

### 买入条件
1. 技术面：KDJ金叉 + MACD红柱 + 成交量放大
2. 消息面：利好新闻 + 板块热度
3. 位置面：回调至支撑位

### 卖出条件
1. 止盈：涨幅达到目标
2. 止损：跌幅触及止损线
3. 信号：技术指标转坏
4. 消息：重大利空

详见 [策略文档](docs/STRATEGY.md)

## 🛡️ 风控机制

- **单只股票仓位**: ≤30%
- **单日最大亏损**: ≤3%
- **止损线**: -5%（短线）/ -8%（波段）
- **止盈线**: +8%（短线）/ +15%（波段）
- **最大持仓数**: 5只

详见 [风控文档](docs/RISK.md)

## 📱 通知功能

系统会通过飞书推送以下消息：
- ✅ 每日开盘提醒
- ✅ 交易执行通知
- ✅ 持仓盈亏报告
- ✅ 异常情况告警
- ✅ 每日收盘总结

## 📈 回测

```bash
# 回测最近30天
python scripts/backtest.py --days 30

# 回测指定时间段
python scripts/backtest.py --start 2026-01-01 --end 2026-03-11
```

## ⚙️ 配置说明

### 主配置 (config/config.yaml)
```yaml
account:
  broker: "htzq"  # 华泰证券
  client_path: "/Applications/华泰证券专业版II.app"
  
feishu:
  webhook: "your_webhook_url"
  
monitor:
  interval: 60  # 监控间隔（秒）
  trading_hours:
    start: "09:30"
    end: "15:00"
```

### 策略配置 (config/strategy.yaml)
```yaml
strategy:
  stable_ratio: 0.7  # 稳健策略仓位比例
  aggressive_ratio: 0.3  # 激进策略仓位比例
  
indicators:
  kdj:
    n: 9
    m1: 3
    m2: 3
  macd:
    fast: 12
    slow: 26
    signal: 9
```

### 风控配置 (config/risk.yaml)
```yaml
risk:
  max_position_pct: 0.3  # 单只股票最大仓位
  max_daily_loss: 0.03  # 单日最大亏损
  stop_loss_short: 0.05  # 短线止损
  stop_loss_mid: 0.08  # 波段止损
  take_profit_short: 0.08  # 短线止盈
  take_profit_mid: 0.15  # 波段止盈
  max_holdings: 5  # 最大持仓数
```

## 🧪 测试

```bash
# 运行所有测试
pytest tests/

# 运行单个测试
pytest tests/test_strategy.py -v
```

## 📝 开发计划

- [x] 项目架构设计
- [ ] 核心模块开发
  - [ ] 行情监控
  - [ ] 新闻分析
  - [ ] 策略引擎
  - [ ] 交易执行
  - [ ] 风控管理
  - [ ] 通知推送
- [ ] 文档完善
- [ ] 单元测试
- [ ] 回测系统
- [ ] 实盘测试

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request

## 📞 联系方式

- 飞书群：oc_30f81487b9b02799fbead0039d03bd64
- GitHub: https://github.com/bearofcode/stock-analyzer
