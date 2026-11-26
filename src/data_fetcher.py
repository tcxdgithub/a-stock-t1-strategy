"""
数据获取模块
支持多数据源自动切换：新浪API（主）→ 搜狐API（备）→ 腾讯API（备）
"""
import requests
import json
import time
import logging
import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import pandas as pd

logger = logging.getLogger(__name__)


class DataFetcher:
    """数据获取器"""
    
    def __init__(self, db_path: str = "data/stock_data.db"):
        self.db_path = db_path
        self._init_db()
        
    def _init_db(self):
        """初始化数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建股票日线表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stock_daily (
                code TEXT,
                date TEXT,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume REAL,
                amount REAL,
                PRIMARY KEY (code, date)
            )
        ''')
        
        # 创建指数日线表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS index_daily (
                code TEXT,
                date TEXT,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume REAL,
                PRIMARY KEY (code, date)
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info(f"数据库初始化完成: {self.db_path}")
    
    def fetch_stock_data(self, code: str, days: int = 1000) -> Optional[pd.DataFrame]:
        """
        获取股票历史数据
        
        Args:
            code: 股票代码，如 "600519"
            days: 获取天数
        
        Returns:
            DataFrame with columns: date, open, high, low, close, volume
        """
        # 尝试新浪API
        data = self._fetch_from_sina(code, days)
        if data is not None:
            return data
        
        # 尝试搜狐API
        data = self._fetch_from_sohu(code, days)
        if data is not None:
            return data
        
        # 尝试腾讯API
        data = self._fetch_from_tencent(code, days)
        if data is not None:
            return data
        
        logger.error(f"所有数据源都失败: {code}")
        return None
    
    def _fetch_from_sina(self, code: str, days: int) -> Optional[pd.DataFrame]:
        """从新浪API获取数据"""
        try:
            # 确定市场前缀
            if code.startswith('6'):
                symbol = f"sh{code}"
            else:
                symbol = f"sz{code}"
            
            url = f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
            params = {
                "symbol": symbol,
                "scale": 240,  # 日线
                "ma": "no",
                "datalen": days
            }
            
            headers = {
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://finance.sina.com.cn/"
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            data = json.loads(response.text)
            
            if not data:
                return None
            
            df = pd.DataFrame(data)
            df = df.rename(columns={
                'day': 'date',
                'open': 'open',
                'high': 'high',
                'low': 'low',
                'close': 'close',
                'volume': 'volume'
            })
            
            # 转换数据类型
            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date')
            
            logger.info(f"新浪API获取成功: {code}, {len(df)}条数据")
            return df
            
        except Exception as e:
            logger.warning(f"新浪API失败: {code}, {e}")
            return None
    
    def _fetch_from_sohu(self, code: str, days: int) -> Optional[pd.DataFrame]:
        """从搜狐API获取数据"""
        try:
            # 搜狐API格式
            sohu_code = f"cn_{code}"
            end_date = datetime.now().strftime("%Y-%m-%d")
            start_date = (datetime.now() - timedelta(days=int(days * 1.5))).strftime("%Y-%m-%d")
            
            url = f"https://q.stock.sohu.com/hisHq"
            params = {
                "code": sohu_code,
                "start": start_date.replace('-', ''),
                "end": end_date.replace('-', '')
            }
            
            headers = {"User-Agent": "Mozilla/5.0"}
            response = requests.get(url, params=params, headers=headers, timeout=10)
            data = json.loads(response.text)
            
            if not data or 'hq' not in data[0]:
                return None
            
            hq_data = data[0]['hq']
            records = []
            for item in hq_data:
                records.append({
                    'date': item[0],
                    'open': float(item[1]),
                    'close': float(item[2]),
                    'high': float(item[6]),
                    'low': float(item[5]),
                    'volume': float(item[7]) if len(item) > 7 else 0
                })
            
            df = pd.DataFrame(records)
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date')
            
            logger.info(f"搜狐API获取成功: {code}, {len(df)}条数据")
            return df
            
        except Exception as e:
            logger.warning(f"搜狐API失败: {code}, {e}")
            return None
    
    def _fetch_from_tencent(self, code: str, days: int) -> Optional[pd.DataFrame]:
        """从腾讯API获取数据"""
        try:
            # 腾讯API格式
            if code.startswith('6'):
                symbol = f"sh{code}"
            else:
                symbol = f"sz{code}"
            
            url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
            params = {
                "param": f"{symbol},day,,,{days},qfq"
            }
            
            headers = {"User-Agent": "Mozilla/5.0"}
            response = requests.get(url, params=params, headers=headers, timeout=10)
            data = json.loads(response.text)
            
            if 'data' not in data or symbol not in data['data']:
                return None
            
            kline_data = data['data'][symbol].get('qfqday', [])
            if not kline_data:
                return None
            
            records = []
            for item in kline_data:
                records.append({
                    'date': item[0],
                    'open': float(item[1]),
                    'close': float(item[2]),
                    'high': float(item[3]),
                    'low': float(item[4]),
                    'volume': float(item[5]) if len(item) > 5 else 0
                })
            
            df = pd.DataFrame(records)
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date')
            
            logger.info(f"腾讯API获取成功: {code}, {len(df)}条数据")
            return df
            
        except Exception as e:
            logger.warning(f"腾讯API失败: {code}, {e}")
            return None
    
    def fetch_index_data(self, code: str = "sh000001", days: int = 1000) -> Optional[pd.DataFrame]:
        """
        获取指数历史数据
        
        Args:
            code: 指数代码，如 "sh000001"（上证指数）
            days: 获取天数
        
        Returns:
            DataFrame with columns: date, open, high, low, close, volume
        """
        try:
            url = f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
            params = {
                "symbol": code,
                "scale": 240,
                "ma": "no",
                "datalen": days
            }
            
            headers = {
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://finance.sina.com.cn/"
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            data = json.loads(response.text)
            
            if not data:
                return None
            
            df = pd.DataFrame(data)
            df = df.rename(columns={
                'day': 'date',
                'open': 'open',
                'high': 'high',
                'low': 'low',
                'close': 'close',
                'volume': 'volume'
            })
            
            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date')
            
            logger.info(f"指数数据获取成功: {code}, {len(df)}条数据")
            return df
            
        except Exception as e:
            logger.error(f"指数数据获取失败: {code}, {e}")
            return None
    
    def save_to_db(self, code: str, df: pd.DataFrame, table: str = "stock_daily"):
        """保存数据到数据库"""
        if df is None or df.empty:
            return
        
        conn = sqlite3.connect(self.db_path)
        
        # 删除旧数据
        conn.execute(f"DELETE FROM {table} WHERE code = ?", (code,))
        
        # 插入新数据
        for _, row in df.iterrows():
            conn.execute(f'''
                INSERT INTO {table} (code, date, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (code, row['date'].strftime('%Y-%m-%d'), 
                  row['open'], row['high'], row['low'], row['close'], row['volume']))
        
        conn.commit()
        conn.close()
        logger.info(f"数据保存到数据库: {code}, {len(df)}条")
    
    def load_from_db(self, code: str, table: str = "stock_daily") -> Optional[pd.DataFrame]:
        """从数据库加载数据"""
        try:
            conn = sqlite3.connect(self.db_path)
            query = f"SELECT * FROM {table} WHERE code = ? ORDER BY date"
            df = pd.read_sql_query(query, conn, params=(code,))
            conn.close()
            
            if df.empty:
                return None
            
            df['date'] = pd.to_datetime(df['date'])
            logger.info(f"从数据库加载数据: {code}, {len(df)}条")
            return df
            
        except Exception as e:
            logger.error(f"从数据库加载数据失败: {code}, {e}")
            return None


if __name__ == "__main__":
    # 测试代码
    logging.basicConfig(level=logging.INFO)
    
    fetcher = DataFetcher()
    
    # 测试获取股票数据
    print("测试获取股票数据...")
    df = fetcher.fetch_stock_data("600519", days=100)
    if df is not None:
        print(f"获取成功: {len(df)}条数据")
        print(df.tail())
        
        # 保存到数据库
        fetcher.save_to_db("600519", df)
        
        # 从数据库加载
        df2 = fetcher.load_from_db("600519")
        print(f"从数据库加载: {len(df2)}条数据")
    
    # 测试获取指数数据
    print("\n测试获取指数数据...")
    df_index = fetcher.fetch_index_data("sh000001", days=100)
    if df_index is not None:
        print(f"获取成功: {len(df_index)}条数据")
        print(df_index.tail())
