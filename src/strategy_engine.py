"""
策略引擎模块
实现选股逻辑、大盘过滤、打分排序
"""
import pandas as pd
import numpy as np
import logging
from typing import List, Dict, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


class StrategyEngine:
    """策略引擎"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.selection_config = config.get('selection', {})
        self.market_config = config.get('market_filter', {})
        self.scoring_config = config.get('scoring', {})
    
    def check_market_condition(self, index_df: pd.DataFrame) -> Tuple[str, float]:
        """检查大盘环境"""
        if index_df is None or len(index_df) < 25:
            return "unknown", 0.0
        
        index_df = index_df.copy()
        index_df['ma20'] = index_df['close'].rolling(window=20).mean()
        
        latest = index_df.iloc[-1]
        ma20_5d_ago = index_df.iloc[-6]['ma20'] if len(index_df) >= 6 else latest['ma20']
        
        slope = (latest['ma20'] - ma20_5d_ago) / 5 / latest['ma20'] * 100
        
        if slope > 0.1:
            regime = "bull"
        elif slope < -0.1:
            regime = "bear"
        else:
            regime = "normal"
        
        logger.info(f"大盘状态: {regime}, 斜率: {slope:.3f}%")
        return regime, slope
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算技术指标"""
        df = df.copy()
        
        df['ma5'] = df['close'].rolling(window=5).mean()
        df['ma10'] = df['close'].rolling(window=10).mean()
        df['ma20'] = df['close'].rolling(window=20).mean()
        
        df['vol_ma5'] = df['volume'].rolling(window=5).mean()
        df['vol_ma20'] = df['volume'].rolling(window=20).mean()
        df['volume_ratio'] = df['vol_ma5'] / df['vol_ma20']
        
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        exp1 = df['close'].ewm(span=12, adjust=False).mean()
        exp2 = df['close'].ewm(span=26, adjust=False).mean()
        df['macd_dif'] = exp1 - exp2
        df['macd_dea'] = df['macd_dif'].ewm(span=9, adjust=False).mean()
        
        df['price_change'] = df['close'].pct_change() * 100
        
        df['high_20d'] = df['high'].rolling(window=20).max()
        df['distance_from_high'] = (df['high_20d'] - df['close']) / df['close'] * 100
        
        return df
    
    def check_selection_criteria(self, row: pd.Series) -> bool:
        """检查选股条件"""
        price_change_min = self.selection_config.get('price_change', {}).get('min', 3.0)
        price_change_max = self.selection_config.get('price_change', {}).get('max', 6.0)
        if not (price_change_min <= row['price_change'] <= price_change_max):
            return False
        
        if not (row['ma5'] > row['ma10']):
            return False
        
        volume_ratio_min = self.selection_config.get('volume_ratio', {}).get('min', 1.3)
        if row['volume_ratio'] < volume_ratio_min:
            return False
        
        rsi_min = self.selection_config.get('rsi', {}).get('min', 30)
        rsi_max = self.selection_config.get('rsi', {}).get('max', 70)
        if not (rsi_min <= row['rsi'] <= rsi_max):
            return False
        
        if not (row['macd_dif'] > row['macd_dea']):
            return False
        
        max_distance = self.selection_config.get('position', {}).get('max_distance_from_high', 10.0)
        if row['distance_from_high'] > max_distance:
            return False
        
        return True
    
    def calculate_score(self, row: pd.Series) -> float:
        """计算综合得分"""
        weights = self.scoring_config.get('weights', {})
        
        price_change_score = (row['price_change'] - 3) * 10
        volume_ratio_score = (row['volume_ratio'] - 1) * 20
        ma_score = (row['ma5'] - row['ma10']) / row['ma10'] * 100 * 5
        rsi_score = 50 - abs(row['rsi'] - 50)
        
        total_score = (
            price_change_score * weights.get('price_change', 0.3) +
            volume_ratio_score * weights.get('volume_ratio', 0.3) +
            ma_score * weights.get('ma', 0.2) +
            rsi_score * weights.get('rsi', 0.2)
        )
        
        return total_score
    
    def generate_signals(self, stock_data: Dict[str, pd.DataFrame], 
                        index_df: pd.DataFrame, 
                        date: str) -> List[Dict]:
        """生成交易信号"""
        regime, slope = self.check_market_condition(index_df)
        
        if regime == "bear":
            logger.info("大盘处于熊市，不生成信号")
            return []
        
        position_multiplier = 0.8 if regime == "bull" else 0.4
        
        signals = []
        
        for code, df in stock_data.items():
            if df is None or len(df) < 30:
                continue
            
            df = self.calculate_indicators(df)
            latest = df.iloc[-1]
            
            if not self.check_selection_criteria(latest):
                continue
            
            score = self.calculate_score(latest)
            
            signal = {
                'code': code,
                'date': date,
                'price': latest['close'],
                'price_change': latest['price_change'],
                'volume_ratio': latest['volume_ratio'],
                'rsi': latest['rsi'],
                'ma5': latest['ma5'],
                'ma10': latest['ma10'],
                'macd_dif': latest['macd_dif'],
                'macd_dea': latest['macd_dea'],
                'distance_from_high': latest['distance_from_high'],
                'score': score,
                'market_regime': regime,
                'position_multiplier': position_multiplier
            }
            
            signals.append(signal)
        
        signals.sort(key=lambda x: x['score'], reverse=True)
        
        logger.info(f"生成信号: {len(signals)}个")
        return signals
