# A股短线连板策略量化研究系统

基于事件驱动架构的A股短线连板策略量化研究项目，实现可回测、可复盘、可选股的量化系统。

## 🎯 项目目标

实现一个专业的A股2连板+竞价高开量化交易策略系统：

## 📈 策略详解

### 🛒 买入逻辑

#### 1. 大环境要求
- **市场情绪良好**：指数处于上升趋势，MACD金叉，多头排列
- **技术指标**：主要指数5日均线向上，成交额放大
- **涨跌停比**：上涨家数明显多于下跌家数

#### 2. 个股权重筛选
- **2连板要求**：连续两个交易日涨停
- **市值适中**：流通市值100亿-500亿元之间
- **封板强度**：前一日封单金额占比≥20%，换手率≥10%
- **涨停板质量**：排除一字板，优选"好板"

#### 3. 题材热度
- **主流概念**：属于当前最热门的板块
- **资金流入**：板块资金流入明显
- **新闻刺激**：近3日有相关新闻或公告

#### 4. 竞价高开条件
- **根据前板质量确定高开阈值**：
  - 烂板：开盘价 ≥ 前收盘价×1.02
  - 好板：开盘价 ≥ 前收盘价×1.04
- **集合竞价**：开盘价必须高于集合竞价尾价

### 💰 卖出逻辑

#### 1. 买入当日未涨停 → 次日开盘卖出
- 如果第三天买入后当天未能封板涨停
- 次日开盘时直接卖出（获利或止损）

#### 2. 买入当日涨停 → 10:30前未封板卖出
- 如果买入后当天涨停，但次日10:30前未能再次封板
- 按当时市价卖出止损

#### 3. 止损保护
- **-2%止损**：价格跌破买入价的98%时无条件卖出

#### 4. 9%条件单止盈
- **触发条件**：连续3板以上时设置
- **止盈价格**：买入价的109%
- **执行方式**：股价达到目标价自动卖出

### 📊 仓位管理

#### 情绪调整
- **市场乐观**：仓位放大1.5倍
- **市场谨慎**：保持基础仓位
- **市场悲观**：仓位减半

#### 板块分配（3:2:1比例）
- **最热板块**：50%仓位
- **次热板块**：35%仓位
- **第三板块**：15%仓位

#### 风险控制
- **单股票上限**：30%总资金
- **总仓位上限**：80%总资金
- **单日亏损限**：-5%

## 🏗️ 技术架构

### 核心技术栈
- **Python 3.10+** - 现代Python语法
- **事件驱动架构** - 自研事件引擎，模拟真实交易环境
- **模块化设计** - 高内聚、低耦合，便于扩展和维护

### 目录结构
```
quant_trading/
├── main.py                 # 主入口和CLI接口
├── requirements.txt        # 项目依赖
├── test_system.py          # 系统测试脚本
├── README.md              # 项目文档
├── config/                # 配置文件
│   ├── strategy.yaml      # 策略参数配置
│   └── tushare.yaml       # 数据源配置
├── core/                  # 核心模块
│   ├── context.py         # 全局上下文管理
│   ├── event.py           # 事件驱动系统
│   ├── portfolio.py       # 投资组合管理
│   └── engine.py          # 事件引擎（预留）
├── data_sources/          # 数据源抽象层
│   ├── base.py            # 数据源基类
│   ├── mock_source.py     # Mock数据源（测试用）
│   ├── tushare_source.py  # Tushare数据源
│   └── akshare_source.py  # AkShare数据源
├── indicators/            # 技术指标计算
│   ├── market_sentiment.py    # 市场情绪指标
│   └── limit_up.py            # 涨停板分析
├── strategies/            # 策略实现
│   └── limit_up_breakout.py   # 连板突破策略
├── backtest/              # 回测系统
│   ├── backtester.py      # 回测引擎
│   └── metrics.py         # 绩效指标计算
└── utils/                 # 工具模块
    ├── logger.py          # 日志工具
    └── trading_calendar.py # 交易日历
```

## 🚀 快速开始

### 环境准备

1. **克隆项目**
```bash
git clone <repository-url>
cd quant-trading
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **配置参数**
   - 编辑 `config/strategy.yaml` 配置策略参数
   - 编辑 `config/tushare.yaml` 配置数据源（可选）

### 运行回测

#### 使用Mock数据（推荐）
```bash
python main.py run_backtest --data-source mock
```

#### 指定回测时间范围
```bash
python main.py run_backtest --start-date 2023-01-01 --end-date 2023-12-31
```

#### 智能时间检测（推荐）
```bash
# 自动检测当前时间并确定回测范围（默认行为）
python main.py run_backtest

# 强制启用智能时间检测
python main.py run_backtest --auto-time
```

**智能时间检测逻辑：**
- **集合竞价时间 (9:15-9:30)**: ⚡ 获取实时集合竞价数据
- **收盘后**: 📊 自动回测最近一个交易日的数据
- **非交易日**: 🔄 自动选择最近的交易日
- **其他时间**: 📈 默认回测最近5个交易日

#### 使用真实数据源
```bash
# 使用Tushare（需要API Token，数据质量最好）
python main.py run_backtest --data-source tushare

# 使用AkShare（免费，数据来源广）
python main.py run_backtest --data-source akshare

# 使用Baostock（完全免费，无需注册）
python main.py run_backtest --data-source baostock
```

#### 保存结果
```bash
python main.py run_backtest --output results.json
```

### 查看配置
```bash
python main.py show_config
```

### 查看市场状态
```bash
python main.py market_status
```

**显示信息：**
- 当前时间和交易状态
- 是否为交易日
- 建议的回测策略
- 实时数据可用性

### 系统测试
```bash
python test_system.py
```

## ⚙️ 配置说明

### 策略配置 (config/strategy.yaml)

```yaml
# 市场情绪参数
market_sentiment:
  good_threshold: 0.7          # 市场情绪良好阈值
  limit_up_count_weight: 0.4   # 涨停家数权重
  seal_rate_weight: 0.4        # 封板率权重
  profit_effect_weight: 0.2    # 赚钱效应权重

# 连板判断参数
limit_up:
  consecutive_days: 2          # 连续涨停天数
  exclude_one_word_limit: true # 排除一字板

# 买入条件参数
entry:
  third_day:
    high_open_threshold: 0.02        # 高开幅度阈值
    open_vs_call_threshold: 0.01     # 开盘价相对集合竞价阈值

# 回测参数
backtest:
  initial_capital: 1000000     # 初始资金
  position_size: 0.1           # 单次买入金额比例
  transaction_fee: 0.003       # 交易费用
```

## 📊 数据源配置指南

### 多数据源支持

项目支持四种数据源，按推荐顺序：

| 数据源 | 适用场景 | 配置复杂度 | 数据质量 | 成本 | Token要求 |
|--------|----------|------------|----------|------|----------|
| **Tushare Pro** | 生产环境 | 中等 | ⭐⭐⭐⭐⭐ | 积分制 | ✅ 需要 |
| **Baostock** | 学习研究 | 简单 | ⭐⭐⭐⭐ | 免费 | ❌ 无需 |
| **AkShare** | 辅助验证 | 简单 | ⭐⭐⭐⭐ | 免费 | ❌ 无需 |
| **Mock** | 快速测试 | 无需配置 | ⭐⭐⭐⭐ | 免费 | ❌ 无需 |

## 🔑 API Token获取指南

### 1. **Tushare Pro Token** (推荐)

**📝 获取步骤：**
1. 访问官网：[https://tushare.pro/](https://tushare.pro/)
2. 注册账号（使用邮箱）
3. 完成实名认证（上传身份证照片）
4. 进入"个人中心" → "API Token"
5. 复制生成的Token字符串

**⚙️ 配置方法：**
编辑 `config/tushare.yaml`：
```yaml
api_token: "你的实际token字符串"
```

**💰 积分消耗估算：**
- 日线数据：~500积分/股票/年
- 涨停数据：~100积分/日
- 财务数据：~2000积分/股票
- 新闻公告：~500积分/股票/年

### 2. **Baostock** (完全免费)

**📦 安装：**
```bash
pip install baostock
```

**✅ 无需Token，直接可用：**
```bash
python main.py run_backtest --data-source baostock
```

### 3. **AkShare** (开源免费)

**📦 安装：**
```bash
pip install akshare
```

**✅ 无需Token：**
```bash
python main.py run_backtest --data-source akshare
```

### 4. **Mock数据源** (推荐新手)

**✅ 无需安装和配置：**
```bash
python main.py run_backtest --data-source mock
```

## 🎯 推荐使用方案

### 🚀 **新手快速开始**
```bash
# 1. 安装基础依赖
pip install pyyaml pandas numpy

# 2. 使用Mock数据测试（推荐）
python main.py run_backtest --data-source mock

# 3. 查看市场状态
python main.py market_status
```

### 📈 **进阶使用**
```bash
# 1. 安装更多数据源
pip install baostock akshare

# 2. 使用免费数据源
python main.py run_backtest --data-source baostock

# 3. 获取Tushare Token用于生产环境
# 访问 https://tushare.pro/ 申请Token
# 编辑 config/tushare.yaml 配置Token
python main.py run_backtest --data-source tushare
```

### 🔄 **自动选择**
```bash
# 系统自动选择最佳可用数据源
python main.py run_backtest --data-source auto
```

### 数据源选择建议

1. **学习测试阶段**：使用 `baostock` 或 `mock`
2. **策略开发阶段**：使用 `tushare` 或 `akshare`
3. **生产环境**：使用 `tushare`（数据质量最好）
4. **备用方案**：准备多个数据源以防单点故障

## 📊 回测结果

系统会输出完整的绩效指标：

### 收益指标
- **总收益率** - 策略的整体收益表现
- **年化收益率** - 考虑时间因素的年化收益
- **最大回撤** - 策略的最大亏损幅度

### 风险指标
- **夏普比率** - 风险调整后收益
- **索提诺比率** - 下行风险调整收益
- **波动率** - 收益的波动程度
- **VaR(95%)** - 95%置信度的最大亏损

### 交易指标
- **总交易次数** - 完成的交易笔数
- **胜率** - 盈利交易占比
- **平均盈利/亏损** - 单笔交易的平均收益
- **盈利因子** - 总盈利与总亏损之比
- **平均持有期** - 平均持股时间

## 🔧 扩展开发

### 添加新策略

1. 在 `strategies/` 目录创建新策略类
2. 继承基础策略接口
3. 实现信号生成逻辑
4. 在主入口中注册新策略

### 添加新指标

1. 在 `indicators/` 目录创建指标计算类
2. 实现指标计算方法
3. 在策略中调用新指标

### 添加新数据源

1. 在 `data_sources/` 目录创建数据源类
2. 继承 `DataSource` 基类
3. 实现数据获取接口
4. 在配置中添加新数据源选项

### 自定义事件

1. 在 `core/event.py` 中定义新事件类型
2. 在事件处理器中添加处理逻辑
3. 在回测引擎中触发新事件

## 📈 策略优化方向

### 参数优化
- 市场情绪阈值调优
- 连板天数参数调整
- 仓位管理优化

### 风险控制
- 止损机制实现
- 仓位控制优化
- 黑名单机制

### 策略增强
- 多因子融合
- 板块轮动逻辑
- 资金流向分析

### 技术改进
- 高频数据接入
- 实时信号生成
- 自动化交易接口

## ⚠️ 重要声明

- **仅用于研究和学习** - 本系统仅用于量化策略研究和历史回测
- **不构成投资建议** - 所有结果仅供参考，不作为实际投资决策依据
- **风险自负** - 股票投资有风险，投资者应独立判断，谨慎决策
- **合规使用** - 请遵守相关法律法规和交易所规则

## 📝 更新日志

### v1.0.0 (2024-01-XX)
- ✅ 完成基础架构搭建
- ✅ 实现事件驱动回测引擎
- ✅ 支持多数据源（Mock/Tushare/AkShare）
- ✅ 实现连板策略核心逻辑
- ✅ 完善绩效指标计算
- ✅ 提供CLI命令行接口

## 🤝 贡献指南

欢迎提交Issue和Pull Request来改进这个项目！

1. Fork本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建Pull Request

## 📄 许可证

本项目采用MIT许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

## 🙏 致谢

感谢以下开源项目和数据的支持：
- [Tushare](https://tushare.pro/) - 金融数据接口
- [AkShare](https://akshare.xyz/) - 量化数据接口
- [pandas](https://pandas.pydata.org/) - 数据分析库
- [numpy](https://numpy.org/) - 数值计算库

---

**项目状态**: 🏗️ 开发中 | 📊 可用于研究 | ⚠️ 请谨慎使用