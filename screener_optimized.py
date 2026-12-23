import os
import sys
import time
import pickle
import pandas as pd
import numpy as np
import warnings
import multiprocessing

warnings.filterwarnings("ignore", category=FutureWarning)

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from test.classes.test_Pktalib import pktalib

def load_stock_data(original_path, optimized_path):
    """
    Load stock data. If an optimized version exists, load it.
    Otherwise, create the optimized version from the original file for future use.
    """
    if os.path.exists(optimized_path):
        print("📦 Loading optimized stock data...")
        load_start = time.time()
        try:
            with open(optimized_path, "rb") as f:
                data = pickle.load(f)
            load_elapsed = time.time() - load_start
            print(f"✅ Loaded stock data for {len(data)} tickers in {load_elapsed:.2f} seconds.")
            return data
        except Exception as e:
            print(f"⚠️ Error loading optimized file: {e}. Falling back to original.")
            # If optimized file is corrupt, proceed to load original

    print("📦 Loading stock data from original source (first-time setup)...")
    load_start = time.time()
    if not os.path.exists(original_path):
        print(f"❌ Original pickle file {original_path} does not exist.")
        return {}
    try:
        with open(original_path, "rb") as f:
            data = pickle.load(f)

        print("⚙️ Converting dictionaries to DataFrames for optimization...")
        for k, v in data.items():
            if isinstance(v, dict):
                df = pd.DataFrame(**v)
                df = df.sort_index(ascending=True)
                data[k] = df

        print(f"💾 Saving optimized data to {optimized_path} for future runs...")
        try:
            with open(optimized_path, "wb") as f:
                pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
            print("✅ Optimized data saved successfully.")
        except Exception as e:
            print(f"❌ Error saving optimized file: {e}")

        load_elapsed = time.time() - load_start
        print(f"✅ Loaded and optimized stock data for {len(data)} tickers in {load_elapsed:.2f} seconds.")
        return data
    except Exception as e:
        print(f"❌ Error loading original pickle file: {e}")
        return {}

def screen_one_stock(stock_tuple):
    """
    Run the complete ATR screening logic for a single stock, mirroring the original app.
    """
    symbol, df = stock_tuple
    if df is None or df.empty or len(df) < 22:
        return None

    try:
        # 1. Calculate RSI on the full dataframe first, as in the original app
        df.loc[:, 'RSI'] = pktalib.RSI(df["Close"], 14)
        df.loc[:, 'RSIi'] = pktalib.RSI(df["Close"], 14)

        # 2. Now, trim the dataframe to the last 22 days
        df_trimmed = df.tail(22).copy()

        # 3. Fill NA/inf values on the trimmed data before other calculations
        df_processed = df_trimmed.fillna(0).replace([np.inf, -np.inf], 0)

        recent = df_processed.iloc[-1]
        recent_candle_height = recent['Close'] - recent['Open']

        atr_series = pktalib.ATR(df_processed["High"], df_processed["Low"], df_processed["Close"], 14)
        atr_value = atr_series.iloc[-1]

        smav7_value = pktalib.SMA(df_processed["Volume"], 7).iloc[-1]

        atr_cross = recent_candle_height >= atr_value
        bullish_rsi = recent["RSI"] >= 55 or recent["RSIi"] >= 55
        volume_rise = smav7_value < recent["Volume"]

        if atr_cross and bullish_rsi and volume_rise:
            return {
                "Stock": symbol,
                "LTP": recent['Close'],
                "ATR": round(atr_value, 2),
                "Pattern": ""
            }
        return None
    except Exception:
        return None

def main():
    """
    Run ATR Cross scan and display the results.
    """
    original_pickle = "/media/remuru/0D021B660D021B66/pkscreener/results_pkl/stock_data_080725.pkl"
    optimized_pickle = "/media/remuru/0D021B660D021B66/pkscreener/results_pkl/stock_data_optimized.pkl"
    stock_data = load_stock_data(original_pickle, optimized_pickle)

    if not stock_data:
        print("🚪 No stock data loaded. Exiting.")
        return

    print("\n🔍 Starting ATR Cross scan with full parallelization...")
    scan_start = time.time()

    with multiprocessing.Pool(processes=multiprocessing.cpu_count()) as pool:
        results = pool.map(screen_one_stock, stock_data.items())
    
    screened_stocks = [r for r in results if r is not None]

    scan_elapsed = time.time() - scan_start
    print(f"\n⏱️ Scanning completed in {scan_elapsed:.2f} seconds.")

    if screened_stocks:
        results_df = pd.DataFrame(screened_stocks)
        results_df = results_df[['Stock', 'LTP', 'ATR', 'Pattern']]
        print("\n📊 ATR Cross Results:")
        # Sort by stock name to have a consistent output order
        print(results_df.sort_values(by="Stock").to_string(index=False))
    else:
        print("📭 No stocks found for the given scan.")

if __name__ == "__main__":
    # This check is essential for multiprocessing on some platforms
    multiprocessing.freeze_support()
    total_start = time.time()
    main()
    total_elapsed = time.time() - total_start
    print(f"\n⏳ Total time (including load + scan): {total_elapsed:.2f} seconds.")