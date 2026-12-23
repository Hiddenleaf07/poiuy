import os
import sys
from argparse import Namespace
import pandas as pd
import yfinance as yf
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import warnings

# Suppress warnings
warnings.simplefilter("ignore", DeprecationWarning)
warnings.simplefilter("ignore", FutureWarning)

# Add the project root to the Python path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.append(project_root)

# Mock ConfigManager
class MockConfigManager:
    def __init__(self):
        self.volumeRatio = 10
        self.minLTP = 20.0
        self.maxLTP = 50000
        self.period = '1y'
        self.duration = '1d'
        self.daysToLookback = 30
        self.cacheEnabled = True
        self.logLevel = 'INFO'
        self.progress = True
        self.showPastStrategyData = False
        self.longTimeout = 2

    def getConfig(self, parser):
        pass

    def setConfig(self, parser, default=True, showFileCreatedText=False):
        pass

# Standalone Fetcher
class StandaloneFetcher:
    def __init__(self, config_manager):
        self.configManager = config_manager

    def fetchStockData(self, stockCode, period, duration, proxyServer=None, exchangeSuffix=".NS"):
        data = None
        try:
            data = yf.download(
                tickers=stockCode,
                period=period,
                interval=duration,
                proxy=proxyServer,
                progress=False,
                rounding=True,
                group_by='ticker',
                timeout=self.configManager.longTimeout,
                auto_adjust=True,
                threads=True
            )
            if data is None or data.empty:
                raise StockDataEmptyException
        except Exception as e:
            # default_logger().debug(e, exc_info=True)
            raise StockDataEmptyException
        return data

class StockDataEmptyException(Exception):
    pass

def load_stock_data(fetcher, stock_list):
    stock_data = {}
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(fetcher.fetchStockData, stock, fetcher.configManager.period, fetcher.configManager.duration): stock for stock in stock_list}
        for future in futures:
            stock = futures[future]
            try:
                data = future.result()
                stock_data[stock] = data
            except StockDataEmptyException:
                print(f"Failed to fetch data for {stock}")
    return stock_data

# Standalone Pktalib
class StandalonePktalib:
    @staticmethod
    def SMA(close, timeperiod):
        return close.rolling(window=timeperiod).mean()

    @staticmethod
    def ATR(high, low, close, timeperiod=14):
        tr1 = pd.DataFrame(high - low)
        tr2 = pd.DataFrame(abs(high - close.shift(1)))
        tr3 = pd.DataFrame(abs(low - close.shift(1)))
        tr = pd.concat([tr1, tr2, tr3], axis=1, join='inner').max(axis=1)
        atr = tr.ewm(alpha=1/timeperiod, adjust=False).mean()
        return atr

# Standalone StockScreener
class StandaloneStockScreener:
    def __init__(self, config_manager):
        self.configManager = config_manager
        self.talib = StandalonePktalib

    def findATRCross(self, df, saveDict, screenDict):
        if df is None or len(df) == 0:
            return False
        
        df["ATR"] = self.talib.ATR(df["High"], df["Low"], df["Close"], timeperiod=10)
        df["MA_ATR"] = self.talib.SMA(df["ATR"], 20)
        
        # ATR is crossing above its 20 day moving average
        if df["ATR"].iloc[-1] > df["MA_ATR"].iloc[-1] and df["ATR"].iloc[-2] <= df["MA_ATR"].iloc[-2]:
            saveDict["ATR"] = f'{round(df["ATR"].iloc[-1],2)}'
            screenDict["ATR"] = f'{round(df["ATR"].iloc[-1],2)}'
            return True
        return False

    def screen_atr_cross(self, data):
        screening_dict = {}
        save_dict = {}
        
        if self.findATRCross(data, save_dict, screening_dict):
            return screening_dict
        return None

def run_scan(screener, stock_data_dict):
    results = []
    for stock, data in stock_data_dict.items():
        if data is not None and not data.empty:
            result = screener.screen_atr_cross(data.copy())
            if result:
                result['Stock'] = stock
                results.append(result)
    return results

# User arguments
user_args = Namespace(
    options='X:4:27:',
)

configManager = MockConfigManager()
fetcher = StandaloneFetcher(configManager)
screener = StandaloneStockScreener(configManager)

# For demonstration, I'm using a small list of stocks.
# In a real scenario, you would fetch the list of stocks for a given index.
sample_stock_list = ['SBIN', 'RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'AXISBANK', 'ICICIBANK']

print("Fetching stock data...")
stock_data_dict = load_stock_data(fetcher, sample_stock_list)

if stock_data_dict:
    print(f"Successfully fetched data for {len(stock_data_dict)} stocks.")
    print("Running ATR Cross Scan...")
    scan_results = run_scan(screener, stock_data_dict)
    if scan_results:
        print("\nScan Results:")
        for result in scan_results:
            print(f"  - Stock: {result['Stock']}, ATR: {result['ATR']}")
    else:
        print("No stocks found matching the ATR Cross criteria.")
else:
    print("Failed to fetch any stock data.")