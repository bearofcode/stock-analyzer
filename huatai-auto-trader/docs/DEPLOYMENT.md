# 部署文档

## 🚀 部署步骤

### 1. 环境准备

#### 系统要求
- Python 3.8+
- Windows / macOS / Linux
- 华泰证券专业版II客户端

#### 安装Python依赖

```bash
cd huatai-auto-trader
pip install -r requirements.txt
```

#### 安装TA-Lib（技术指标库）

**macOS:**
```bash
brew install ta-lib
pip install TA-Lib
```

**Windows:**
```bash
# 下载预编译包
# https://www.lfd.uci.edu/~gohlke/pythonlibs/#ta-lib
pip install TA_Lib‑0.4.28‑cp312‑cp312‑win_amd64.whl
```

**Linux:**
```bash
sudo apt-get install -y build-essential wget
wget http://prdownloads.sourceforge.net/ta-lib/ta-lib-0.4.0-src.tar.gz
tar -xzf ta-lib-0.4.0-src.tar.gz
cd ta-lib/
./configure --prefix=/usr
make
sudo make install
pip install TA-Lib
```

---

### 2. 券商准备

#### 2.1 开通华泰证券账户

1. 下载"涨乐财富通"APP
2. 完成开户流程（10分钟）
3. 绑定银行卡

#### 2.2 开通专业版II

1. 登录涨乐财富通
2. 我的 → 业务办理 → 专业版II
3. 申请开通（部分功能免费，完整版约100元/年）

#### 2.3 下载专业版II客户端

下载地址：https://www.htsc.com.cn/soft/

**Windows:** 下载 `专业版II（Windows）`

**macOS:** 下载 `专业版II（Mac）`

---

### 3. 配置系统

#### 3.1 复制配置模板

```bash
cd config
cp config.yaml config.yaml.local
```

#### 3.2 编辑配置文件

**config/config.yaml**
```yaml
account:
  broker: "htzq"
  client_path: "/Applications/华泰证券专业版II.app"  # Mac
  # client_path: "C:\\华泰证券\\xiadan.exe"  # Windows

feishu:
  webhook: "https://open.feishu.cn/open-apis/bot/v2/hook/xxx"  # 你的webhook
  
monitor:
  interval: 60  # 监控间隔
```

#### 3.3 配置策略参数

编辑 `config/strategy.yaml` 调整策略参数

#### 3.4 配置风控参数

编辑 `config/risk.yaml` 调整风控参数

---

### 4. 初始化系统

#### 4.1 初始化账户

```bash
python scripts/init_account.py
```

按提示输入账户信息。

#### 4.2 测试连接

```bash
python -c "from core.trade_executor import TradeExecutor; import yaml; config = yaml.safe_load(open('config/config.yaml')); executor = TradeExecutor(config); print(executor.connect())"
```

---

### 5. 启动系统

#### 5.1 前台运行（测试）

```bash
python scripts/main.py
```

#### 5.2 后台运行（生产）

**使用 nohup:**
```bash
nohup python scripts/main.py > logs/trader.log 2>&1 &
```

**使用 systemd (Linux):**
```bash
# 创建服务文件
sudo vim /etc/systemd/system/huatai-trader.service

# 内容：
[Unit]
Description=Huatai Auto Trader
After=network.target

[Service]
Type=simple
User=your_user
WorkingDirectory=/path/to/huatai-auto-trader
ExecStart=/usr/bin/python3 scripts/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target

# 启动服务
sudo systemctl daemon-reload
sudo systemctl start huatai-trader
sudo systemctl enable huatai-trader  # 开机自启
```

**使用 launchd (macOS):**
```bash
# 创建 plist 文件
vim ~/Library/LaunchAgents/com.huatai.trader.plist

# 内容：
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.huatai.trader</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/python3</string>
        <string>/path/to/huatai-auto-trader/scripts/main.py</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/path/to/huatai-auto-trader/logs/trader.log</string>
    <key>StandardErrorPath</key>
    <string>/path/to/huatai-auto-trader/logs/trader.log</string>
</dict>
</plist>

# 加载服务
launchctl load ~/Library/LaunchAgents/com.huatai.trader.plist
```

---

### 6. 监控与维护

#### 6.1 查看日志

```bash
tail -f logs/auto_trader_*.log
```

#### 6.2 检查系统状态

```bash
# 查看进程
ps aux | grep main.py

# 查看端口（如果有）
netstat -an | grep LISTEN
```

#### 6.3 停止系统

```bash
# 前台运行: Ctrl+C

# 后台运行:
kill $(ps aux | grep 'main.py' | grep -v grep | awk '{print $2}')

# systemd:
sudo systemctl stop huatai-trader

# launchd:
launchctl unload ~/Library/LaunchAgents/com.huatai.trader.plist
```

---

## ⚠️ 注意事项

### 安全建议

1. **不要将配置文件提交到Git**
   ```bash
   # 已在 .gitignore 中添加
   config/config.yaml.local
   data/portfolio.json
   logs/
   ```

2. **定期更换密码**
   - 券商账户密码
   - 飞书webhook

3. **限制资金权限**
   - 测试阶段建议使用小资金（1万元）
   - 设置单日最大亏损限制

### 运维建议

1. **定期检查日志**
   - 每天查看一次日志
   - 关注异常和错误信息

2. **定期备份数据**
   ```bash
   # 备份数据目录
   tar -czf backup_$(date +%Y%m%d).tar.gz data/
   ```

3. **定期更新代码**
   ```bash
   git pull origin main
   pip install -r requirements.txt
   ```

---

## 🔧 故障排查

### 问题1: 无法连接券商

**解决方案:**
1. 确认专业版II客户端已安装
2. 确认客户端路径配置正确
3. 尝试手动登录客户端一次
4. 检查easytrader版本

### 问题2: 飞书消息发送失败

**解决方案:**
1. 检查webhook地址是否正确
2. 检查网络连接
3. 确认机器人未被禁用

### 问题3: 行情数据获取失败

**解决方案:**
1. 检查网络连接
2. 确认在交易时间内
3. 尝试更换数据源

---

## 📞 技术支持

- GitHub Issues: https://github.com/bearofcode/stock-analyzer/issues
- 飞书群: oc_30f81487b9b02799fbead0039d03bd64
