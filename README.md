# A 股连板策略研究

一个 Python 量化研究原型，用于拆解 A 股短线连板策略。项目把行情、候选筛选、模拟成交和投资组合分成独立模块，便于沿一次研究请求定位每个环节。策略研究围绕连板、封板质量、板块热度和竞价高开展开。

![A 股连板研究原型的事件驱动设计、策略参数与本地交易日历](docs/images/showcase.png)

## 快速查看

下面的命令已在 Python 3.12 下验证，无需配置行情账号即可查看项目的命令入口、已加载参数和本地市场状态。

```bash
git clone https://github.com/aniwar1/quant-trading.git
cd quant-trading
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --help
python main.py show_config
python main.py market_status
```

## 研究链路

```text
行情适配器 ──▶ 市场过滤与候选筛选 ──▶ 策略信号
                                      │
                                      ▼
绩效与交易记录 ◀── 投资组合 ◀── 模拟订单与成交事件
```

| 模块 | 重点 | 源码入口 |
| --- | --- | --- |
| 数据源 | 统一股票资料、日线、涨停、新闻和板块数据接口，包含 Mock、Tushare、AkShare 和 BaoStock 适配器。各源的字段覆盖与可用性不同。 | [数据源接口](data_sources/base.py)、[行情适配器](data_sources/) |
| 策略 | 评估市场环境，筛选连板候选，结合板块与竞价条件组织信号。参数入口包括市场情绪、竞价和退出条件。 | [连板策略](strategies/limit_up_breakout.py)、[策略参数](config/strategy.yaml) |
| 回测 | 按交易日推进，使用事件队列串接市场开收盘、信号、订单和成交。组合模块维护现金、持仓和交易记录。 | [回测入口](backtest/backtester.py)、[事件模型](core/event.py)、[投资组合](core/portfolio.py) |
| 竞价研究 | 竞价处理模块包含供应商接口与降级取数。当输出来自开盘价代理或模拟数据时，适用于流程调试。 | [竞价数据处理](core/live_data_handler.py) |

## 当前可复现范围

配置和市场状态命令可运行。回测入口在固定的 Mock 日期区间已复测，当前版本存在两处阻塞。策略读取分组配置时遇到 `StrategyConfig` 缺字段，随后无成交的组合也无法汇总 `max_drawdown`，所以该次执行未生成回测报告。

```bash
python main.py run_backtest --data-source mock \
  --start-date 2023-01-03 --end-date 2023-01-20 --output results.json
```

Mock 日线生成范围始于 2023 年 1 月。模拟成交、数据近似和真实行情验证属于不同环节，当前仓库展示事件驱动的研究实现，不提供已验证的策略收益或券商执行能力。

同作者项目 [Qice Derivatives Lab · 期策](https://github.com/aniwar1/qice-derivatives-lab) 展示商品衍生品研究中的 Agent 编排、证据校验和本地持久化。
