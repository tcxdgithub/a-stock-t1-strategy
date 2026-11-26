"""
风险管理模块
止损止盈、仓位管理
"""
import logging
from typing import Dict, List
from datetime import datetime

logger = logging.getLogger(__name__)


class RiskManager:
    """风险管理器"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.risk_config = config.get('risk', {})
    
    def check_stop_loss(self, entry_price: float, current_price: float) -> bool:
        """
        检查是否触发止损
        
        Args:
            entry_price: 买入价格
            current_price: 当前价格
        
        Returns:
            是否触发止损
        """
        stop_loss_pct = self.risk_config.get('stop_loss', {}).get('percent', -0.03)
        change_pct = (current_price - entry_price) / entry_price
        
        if change_pct <= stop_loss_pct:
            logger.warning(f"触发止损: 买入价{entry_price}, 当前价{current_price}, 跌幅{change_pct*100:.2f}%")
            return True
        
        return False
    
    def check_take_profit(self, entry_price: float, current_price: float) -> bool:
        """
        检查是否触发止盈
        
        Args:
            entry_price: 买入价格
            current_price: 当前价格
        
        Returns:
            是否触发止盈
        """
        take_profit_pct = self.risk_config.get('take_profit', {}).get('percent', 0.05)
        change_pct = (current_price - entry_price) / entry_price
        
        if change_pct >= take_profit_pct:
            logger.info(f"触发止盈: 买入价{entry_price}, 当前价{current_price}, 涨幅{change_pct*100:.2f}%")
            return True
        
        return False
    
    def calculate_position_size(self, capital: float, price: float, 
                               market_regime: str) -> int:
        """
        计算仓位大小
        
        Args:
            capital: 总资金
            price: 股票价格
            market_regime: 市场状态
        
        Returns:
            买入股数
        """
        position_config = self.risk_config.get('position', {})
        
        # 根据市场状态调整仓位
        if market_regime == "bull":
            max_position_pct = 0.80
        elif market_regime == "normal":
            max_position_pct = 0.40
        else:  # bear
            max_position_pct = 0.0
        
        # 单只股票最大仓位
        single_max_pct = position_config.get('single_max', 0.16)
        
        # 计算可用资金
        available_capital = capital * min(max_position_pct, single_max_pct)
        
        # 计算股数（A股最小单位100股）
        shares = int(available_capital / price / 100) * 100
        
        logger.info(f"计算仓位: 资金{capital}, 价格{price}, 市场{market_regime}, 买入{shares}股")
        
        return shares
    
    def check_daily_loss(self, trades_today: List[Dict], capital: float) -> bool:
        """
        检查单日最大亏损
        
        Args:
            trades_today: 今日交易列表
            capital: 总资金
        
        Returns:
            是否超过单日最大亏损
        """
        max_daily_loss_pct = self.risk_config.get('max_daily_loss', 0.02)
        
        if not trades_today:
            return False
        
        total_loss = sum(t.get('net_profit', 0) for t in trades_today)
        loss_pct = abs(total_loss) / capital
        
        if loss_pct >= max_daily_loss_pct:
            logger.warning(f"触发单日最大亏损: 亏损{total_loss:.2f}, 占比{loss_pct*100:.2f}%")
            return True
        
        return False
    
    def get_sell_timing(self, entry_price: float, current_price: float, 
                       current_time: str) -> str:
        """
        决定卖出时机
        
        Args:
            entry_price: 买入价格
            current_price: 当前价格
            current_time: 当前时间（HH:MM格式）
        
        Returns:
            卖出建议："sell_now", "hold", "sell_at_10"
        """
        timing_config = self.risk_config.get('timing', {})
        sell_start = timing_config.get('sell_start', '09:45')
        force_sell_time = timing_config.get('force_sell_time', '10:00')
        
        change_pct = (current_price - entry_price) / entry_price
        
        # 10:00必须卖出
        if current_time >= force_sell_time:
            return "sell_now"
        
        # 低开超过2%，立即卖出
        if change_pct < -0.02:
            return "sell_now"
        
        # 高开超过2%，可以持有到10:00
        if change_pct > 0.02:
            return "sell_at_10"
        
        # 其他情况，09:45卖出
        if current_time >= sell_start:
            return "sell_now"
        
        return "hold"
