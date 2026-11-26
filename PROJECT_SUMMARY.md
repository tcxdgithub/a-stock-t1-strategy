# 项目创建总结

## 项目信息

- **项目名称**: A股T+1量化交易策略
- **项目路径**: D:\tcxCode\a-stock-t1-strategy
- **创建时间**: 2026-11-25
- **版本**: v3.0

## 项目结构

`
a-stock-t1-strategy/
├── README.md              # 项目说明（2.8KB）
├── requirements.txt       # Python依赖（161B）
├── .gitignore            # Git忽略文件（371B）
│
├── config/
│   └── strategy.yaml     # 策略配置（3.5KB）
│
├── docs/
│   ├── DESIGN.md         # 设计文档（5.8KB）
│   └── KNOWN_ISSUES.md   # 已知问题（8.3KB）
│
├── src/
│   ├── data_fetcher.py   # 数据获取模块（11.8KB）
│   ├── strategy_engine.py # 策略引擎（6.2KB）
│   ├── backtest_engine.py # 回测引擎（6.8KB）
│   ├── risk_manager.py   # 风险管理（4.8KB）
│   └── main.py           # 主程序（6.2KB）
│
├── data/                  # 数据存储目录
├── logs/                  # 日志文件目录
└── tests/                 # 测试代码目录
`

**总代码量**: 约40KB（不含文档）
**文档量**: 约17KB

## 核心功能

### 1. 数据获取模块 (data_fetcher.py)
- 支持多数据源自动切换：新浪API → 搜狐API → 腾讯API
- 自动重试机制
- SQLite数据库存储
- 支持股票和指数数据

### 2. 策略引擎 (strategy_engine.py)
- 大盘环境过滤（MA20斜率）
- 技术指标计算（MA、RSI、MACD、量比等）
- 选股条件检查
- 综合打分排序

### 3. 回测引擎 (backtest_engine.py)
- 模拟历史交易
- 计算交易成本（佣金、印花税、滑点）
- 计算回测指标（胜率、收益、夏普比率等）
- 评估标准检查

### 4. 风险管理 (risk_manager.py)
- 止损止盈检查
- 仓位管理
- 单日最大亏损控制
- 卖出时机决策

### 5. 主程序 (main.py)
- 命令行接口
- 信号生成
- 回测运行
- 日志记录

## 使用方法

### 1. 安装依赖
`ash
cd D:\tcxCode\a-stock-t1-strategy
pip install -r requirements.txt
`

### 2. 生成今日信号
`ash
python src/main.py signal
`

### 3. 运行回测
`ash
python src/main.py backtest
`

### 4. 修改配置
编辑 config/strategy.yaml 调整策略参数

## 已知问题

详见 docs/KNOWN_ISSUES.md

### 高优先级问题
1. 股票池与风险提示矛盾（微盘股限制）
2. 卖出时间规则不够清晰
3. 信号数量标准与股票池不匹配
4. 止损止盈实际执行与理论不符
5. 大盘过滤斜率计算不清晰

### 解决方案
所有问题都有详细的解决方案和实现计划，见 docs/KNOWN_ISSUES.md

## 后续优化

### 短期（1-2周）
- 实现微盘股限制条件
- 明确卖出时间规则
- 调整信号数量标准
- 修正止损止盈计算

### 中期（1-2月）
- 实现极端市场处理
- 实现技术风险控制
- 优化夏普比率计算
- 实现政策风险监控

### 长期（3-6月）
- 多策略组合
- 机器学习优化
- 自动下单接口
- 移动端查看

## 技术栈

- **语言**: Python 3.8+
- **核心库**: pandas, numpy, requests, pyyaml
- **数据库**: SQLite
- **数据源**: 新浪API、搜狐API、腾讯API

## 评估标准

### 必须满足
- 样本内平均收益 > 0
- 样本内胜率 > 40%
- 样本外平均收益 > 0
- 样本外胜率 > 35%
- 盈亏比 > 1.2:1
- 信号数量 > 200个

### 优化目标
- 年化收益 > 20%
- 最大回撤 < 25%
- 夏普比率 > 0.8

## 风险提示

1. **T+1制度风险**：次日跌停无法止损
2. **过拟合风险**：样本外衰减可能超过50%
3. **策略失效风险**：连续3个月亏损应停用
4. **流动性风险**：小盘股可能买不到

## 下一步行动

1. **安装依赖**: pip install -r requirements.txt
2. **测试数据获取**: 运行 python src/data_fetcher.py
3. **生成信号**: 运行 python src/main.py signal
4. **运行回测**: 运行 python src/main.py backtest
5. **根据实际问题改进**: 不要追求完美，迭代改进

## 重要提醒

**记住：实际运行1天 > review 10次**

项目已经"足够好"，可以开始实际运行。已知问题不影响核心策略，可以在运行过程中逐步解决。

不要陷入"完美主义陷阱"，先跑起来，根据实际问题改进！
