"""
主程序
整合所有模块，提供命令行接口
"""
import sys
import os
import yaml
import logging
import argparse
from datetime import datetime
from typing import List, Dict

# 添加src目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_fetcher import DataFetcher
from strategy_engine import StrategyEngine
from backtest_engine import BacktestEngine
from risk_manager import RiskManager

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/strategy.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


def load_config(config_path: str = 'config/strategy.yaml') -> Dict:
    """加载配置文件"""
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    logger.info(f"配置加载成功: {config_path}")
    return config


def run_signal_generation(config: Dict):
    """生成今日交易信号"""
    logger.info("=" * 60)
    logger.info("开始生成今日交易信号")
    logger.info("=" * 60)
    
    # 初始化模块
    fetcher = DataFetcher()
    engine = StrategyEngine(config)
    
    # 获取指数数据
    logger.info("获取指数数据...")
    index_df = fetcher.fetch_index_data("sh000001", days=100)
    if index_df is None:
        logger.error("获取指数数据失败")
        return
    
    # 获取股票数据（这里简化为几只股票）
    stock_codes = ["600519", "000858", "601318", "600036", "300750"]
    stock_data = {}
    
    for code in stock_codes:
        logger.info(f"获取股票数据: {code}")
        df = fetcher.fetch_stock_data(code, days=100)
        if df is not None:
            stock_data[code] = df
    
    # 生成信号
    today = datetime.now().strftime('%Y-%m-%d')
    signals = engine.generate_signals(stock_data, index_df, today)
    
    # 输出信号
    logger.info("=" * 60)
    logger.info(f"今日信号: {len(signals)}个")
    logger.info("=" * 60)
    
    for i, signal in enumerate(signals[:10], 1):
        logger.info(f"\n信号 {i}:")
        logger.info(f"  代码: {signal['code']}")
        logger.info(f"  价格: {signal['price']:.2f}")
        logger.info(f"  涨幅: {signal['price_change']:.2f}%")
        logger.info(f"  量比: {signal['volume_ratio']:.2f}")
        logger.info(f"  RSI: {signal['rsi']:.2f}")
        logger.info(f"  得分: {signal['score']:.2f}")
        logger.info(f"  市场状态: {signal['market_regime']}")
    
    if not signals:
        logger.info("今日无交易信号")


def run_backtest(config: Dict):
    """运行回测"""
    logger.info("=" * 60)
    logger.info("开始运行回测")
    logger.info("=" * 60)
    
    # 初始化模块
    fetcher = DataFetcher()
    engine = StrategyEngine(config)
    backtest = BacktestEngine(config)
    
    # 获取指数数据
    logger.info("获取指数数据...")
    index_df = fetcher.fetch_index_data("sh000001", days=1000)
    if index_df is None:
        logger.error("获取指数数据失败")
        return
    
    # 获取股票数据
    stock_codes = ["600519", "000858", "601318", "600036", "300750"]
    stock_data = {}
    
    for code in stock_codes:
        logger.info(f"获取股票数据: {code}")
        df = fetcher.fetch_stock_data(code, days=1000)
        if df is not None:
            stock_data[code] = df
    
    # 生成历史信号（简化版：每月生成一次信号）
    all_signals = []
    
    # 这里简化处理，实际应该遍历每个交易日
    for code, df in stock_data.items():
        for idx in range(30, len(df), 20):  # 每20天检查一次
            row = df.iloc[idx]
            date = row['date'].strftime('%Y-%m-%d') if hasattr(row['date'], 'strftime') else str(row['date'])
            
            # 计算指标
            df_subset = df.iloc[:idx+1].copy()
            df_subset = engine.calculate_indicators(df_subset)
            latest = df_subset.iloc[-1]
            
            # 检查条件
            if engine.check_selection_criteria(latest):
                score = engine.calculate_score(latest)
                signal = {
                    'code': code,
                    'date': date,
                    'price': latest['close'],
                    'score': score
                }
                all_signals.append(signal)
    
    logger.info(f"生成历史信号: {len(all_signals)}个")
    
    # 运行回测
    results = backtest.run_backtest(all_signals, stock_data)
    
    # 输出结果
    logger.info("=" * 60)
    logger.info("回测结果")
    logger.info("=" * 60)
    logger.info(f"总交易次数: {results['total_trades']}")
    logger.info(f"胜率: {results['win_rate']:.2f}%")
    logger.info(f"平均收益: {results['avg_return']:.2f}%")
    logger.info(f"盈亏比: {results['profit_loss_ratio']:.2f}")
    logger.info(f"年化收益: {results['annual_return']:.2f}%")
    logger.info(f"最大回撤: {results['max_drawdown']:.2f}%")
    logger.info(f"夏普比率: {results['sharpe_ratio']:.2f}")
    
    # 检查评估标准
    passed, issues = backtest.check_evaluation(results)
    
    logger.info("=" * 60)
    if passed:
        logger.info("✓ 策略通过评估标准")
    else:
        logger.info("✗ 策略未通过评估标准")
        for issue in issues:
            logger.info(f"  - {issue}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='A股T+1策略系统')
    parser.add_argument('command', choices=['signal', 'backtest'],
                       help='执行命令: signal(生成信号) 或 backtest(运行回测)')
    parser.add_argument('--config', default='config/strategy.yaml',
                       help='配置文件路径')
    
    args = parser.parse_args()
    
    # 加载配置
    config = load_config(args.config)
    
    # 执行命令
    if args.command == 'signal':
        run_signal_generation(config)
    elif args.command == 'backtest':
        run_backtest(config)


if __name__ == '__main__':
    main()
