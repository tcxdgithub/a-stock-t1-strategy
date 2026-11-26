"""
回测引擎模块
模拟历史交易，计算回测指标
"""
import pandas as pd
import numpy as np
import logging
from typing import List, Dict, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


class BacktestEngine:
    """回测引擎"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.risk_config = config.get('risk', {})
        self.cost_config = config.get('cost', {})
        self.evaluation_config = config.get('evaluation', {})
    
    def simulate_trade(self, entry_price: float, exit_price: float, 
                      shares: int = 100) -> Dict:
        """
        模拟单笔交易
        
        Args:
            entry_price: 买入价格
            exit_price: 卖出价格
            shares: 交易股数
        
        Returns:
            交易结果字典
        """
        # 计算成本
        entry_cost = entry_price * shares
        exit_cost = exit_price * shares
        
        # 交易费用
        commission = max(entry_cost * self.cost_config.get('commission', 0.00025), 5)
        commission += max(exit_cost * self.cost_config.get('commission', 0.00025), 5)
        stamp_tax = exit_cost * self.cost_config.get('stamp_tax', 0.0005)
        slippage = (entry_cost + exit_cost) * self.cost_config.get('slippage', 0.001)
        
        total_cost = commission + stamp_tax + slippage
        
        # 计算收益
        gross_profit = exit_cost - entry_cost
        net_profit = gross_profit - total_cost
        return_pct = net_profit / entry_cost * 100
        
        return {
            'entry_price': entry_price,
            'exit_price': exit_price,
            'shares': shares,
            'gross_profit': gross_profit,
            'total_cost': total_cost,
            'net_profit': net_profit,
            'return_pct': return_pct
        }
    
    def run_backtest(self, signals: List[Dict], stock_data: Dict[str, pd.DataFrame]) -> Dict:
        """
        运行回测
        
        Args:
            signals: 信号列表
            stock_data: 股票数据
        
        Returns:
            回测结果
        """
        trades = []
        
        for signal in signals:
            code = signal['code']
            signal_date = signal['date']
            entry_price = signal['price']
            
            # 获取该股票数据
            df = stock_data.get(code)
            if df is None:
                continue
            
            # 找到信号日期
            df['date'] = pd.to_datetime(df['date'])
            signal_date_dt = pd.to_datetime(signal_date)
            idx = df[df['date'] == signal_date_dt].index
            
            if len(idx) == 0:
                continue
            
            idx = idx[0]
            
            # 次日卖出
            if idx + 1 >= len(df):
                continue
            
            next_day = df.iloc[idx + 1]
            exit_price = next_day['open']  # 次日开盘价卖出
            
            # 模拟交易
            trade = self.simulate_trade(entry_price, exit_price)
            trade['code'] = code
            trade['entry_date'] = signal_date
            trade['exit_date'] = next_day['date'].strftime('%Y-%m-%d')
            
            trades.append(trade)
        
        # 计算回测指标
        results = self._calculate_metrics(trades)
        results['trades'] = trades
        
        return results
    
    def _calculate_metrics(self, trades: List[Dict]) -> Dict:
        """计算回测指标"""
        if not trades:
            return {
                'total_trades': 0,
                'win_rate': 0,
                'avg_return': 0,
                'profit_loss_ratio': 0,
                'annual_return': 0,
                'max_drawdown': 0,
                'sharpe_ratio': 0
            }
        
        returns = [t['return_pct'] for t in trades]
        profits = [t['net_profit'] for t in trades]
        
        # 胜率
        wins = sum(1 for r in returns if r > 0)
        win_rate = wins / len(returns) * 100
        
        # 平均收益
        avg_return = np.mean(returns)
        
        # 盈亏比
        avg_win = np.mean([r for r in returns if r > 0]) if wins > 0 else 0
        losses = [r for r in returns if r <= 0]
        avg_loss = abs(np.mean(losses)) if losses else 1
        profit_loss_ratio = avg_win / avg_loss if avg_loss > 0 else 0
        
        # 累计收益曲线
        cumulative_returns = np.cumsum(returns)
        
        # 年化收益
        total_return = cumulative_returns[-1]
        days = len(trades)
        annual_return = ((1 + total_return / 100) ** (250 / days) - 1) * 100 if days > 0 else 0
        
        # 最大回撤
        peak = cumulative_returns[0]
        max_drawdown = 0
        for ret in cumulative_returns:
            if ret > peak:
                peak = ret
            drawdown = peak - ret
            if drawdown > max_drawdown:
                max_drawdown = drawdown
        
        # 夏普比率
        risk_free_rate = 2.5  # 无风险利率2.5%
        excess_return = annual_return - risk_free_rate
        volatility = np.std(returns) * np.sqrt(250)
        sharpe_ratio = excess_return / volatility if volatility > 0 else 0
        
        return {
            'total_trades': len(trades),
            'win_rate': win_rate,
            'avg_return': avg_return,
            'profit_loss_ratio': profit_loss_ratio,
            'annual_return': annual_return,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'total_return': total_return
        }
    
    def check_evaluation(self, metrics: Dict) -> Tuple[bool, List[str]]:
        """
        检查是否满足评估标准
        
        Args:
            metrics: 回测指标
        
        Returns:
            (是否通过, 问题列表)
        """
        requirements = self.evaluation_config.get('requirements', {})
        issues = []
        
        # 检查各项指标
        if metrics['avg_return'] <= requirements.get('in_sample_avg_return', 0):
            issues.append(f"平均收益 {metrics['avg_return']:.2f}% <= 0")
        
        if metrics['win_rate'] < requirements.get('in_sample_win_rate', 40):
            issues.append(f"胜率 {metrics['win_rate']:.1f}% < 40%")
        
        if metrics['profit_loss_ratio'] < requirements.get('profit_loss_ratio', 1.2):
            issues.append(f"盈亏比 {metrics['profit_loss_ratio']:.2f} < 1.2")
        
        if metrics['total_trades'] < requirements.get('min_signals', 200):
            issues.append(f"信号数量 {metrics['total_trades']} < 200")
        
        passed = len(issues) == 0
        
        return passed, issues
