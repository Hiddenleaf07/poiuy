import glob
import os
import pickle
import shutil
import tempfile
import datetime
import pandas as pd
import numpy as np
from halo import Halo
from alive_progress import alive_bar
from yfinance import shared

from PKDevTools.classes.log import default_logger
from PKDevTools.classes import Archiver
from PKDevTools.classes.PKDateUtilities import PKDateUtilities
from PKDevTools.classes.OutputControls import OutputControls
from PKDevTools.classes.ColorText import colorText
from PKDevTools.classes.MarketHours import MarketHours
from PKDevTools.classes.Committer import Committer
from PKDevTools.classes.SuppressOutput import SuppressOutput

import pkscreener.classes.Fetcher as Fetcher
from pkscreener.classes.PKTask import PKTask
from pkscreener.classes import Utility, ImageUtility
import pkscreener.classes.ConfigManager as ConfigManager
from pkscreener.classes.PKScheduler import PKScheduler

class PKAssetsManager:
    fetcher = Fetcher.screenerStockDataFetcher()
    configManager = ConfigManager.tools()
    configManager.getConfig(ConfigManager.parser)

    @staticmethod
    def promptSaveResults(sheetName, df_save, defaultAnswer=None, pastDate=None, screenResults=None):
        data = df_save.copy()
        try:
            data = data.fillna(0)
            data = data.replace([np.inf, -np.inf], 0)
            data = ImageUtility.PKImageTools.removeAllColorStyles(data)
        except Exception:
            pass
        
        try:
            data.reset_index(inplace=True)
            with pd.option_context('mode.chained_assignment', None):
                data["Stock"] = data['Stock'].apply(PKAssetsManager.make_hyperlink)
        except Exception:
            pass
        
        df = data
        isSaved = False
        try:
            if defaultAnswer is None:
                response = input(
                    colorText.BOLD
                    + colorText.WARN
                    + "[>] Do you want to save results to Excel? (Y/N): "
                    + colorText.END
                ).strip()
            else:
                response = defaultAnswer
        except Exception:
            response = "N"
        
        if response is not None and response.upper() != "N":
            pastDateString = f"{pastDate}_to_" if pastDate is not None else ""
            filename = (
                f"PKS_{sheetName.strip()}_"
                + pastDateString
                + PKDateUtilities.currentDateTime().strftime("%d-%m-%y_%H.%M.%S")
                + ".xlsx"
            )
            
            desktop = os.path.normpath(os.path.expanduser("~/Desktop"))
            filePath = ""
            try:
                filePath = os.path.join(Archiver.get_user_reports_dir(), filename)
                writer = pd.ExcelWriter(filePath, engine='xlsxwriter')
                df.to_excel(writer, sheet_name=sheetName[-31:])
                writer.close()
                df.to_csv(filePath.replace(".xlsx", ".csv"))
                isSaved = True
            except Exception as e:
                default_logger().debug(e)
                try:
                    filePath = os.path.join(desktop, filename)
                    writer = pd.ExcelWriter(filePath, engine='xlsxwriter')
                    df.to_excel(writer, sheet_name=sheetName[-31:])
                    writer.close()
                    df.to_csv(filePath.replace(".xlsx", ".csv"))
                    isSaved = True
                except Exception as e:
                    default_logger().debug(e)
            
            OutputControls().printOutput(
                (colorText.GREEN if isSaved else colorText.FAIL)
                + (("  [+] Results saved to %s" % filePath) if isSaved else "  [+] Failed saving results into Excel file!")
                + colorText.END
            )
            return filePath
        return None

    @staticmethod
    def afterMarketStockDataExists(intraday=False, forceLoad=False):
        curr = PKDateUtilities.currentDateTime()
        openTime = curr.replace(hour=MarketHours().openHour, minute=MarketHours().openMinute)
        cache_date = PKDateUtilities.previousTradingDate(PKDateUtilities.nextTradingDate(curr))
        weekday = curr.weekday()
        isTrading = PKDateUtilities.isTradingTime()
        
        if (forceLoad and isTrading) or isTrading:
            cache_date = curr
        
        if curr < openTime:
            cache_date = PKDateUtilities.previousTradingDate(curr)
        
        if weekday == 0 and curr < openTime:  # for monday before market open
            cache_date = PKDateUtilities.previousTradingDate(curr)
        
        if weekday == 5 or weekday == 6:  # for saturday and sunday
            cache_date = PKDateUtilities.previousTradingDate(curr)
        
        cache_date = cache_date.strftime("%d%m%y")
        pattern = f"{'intraday_' if intraday else ''}stock_data_"
        cache_file = pattern + str(cache_date) + ".pkl"
        exists = False
        
        for f in glob.glob(f"{pattern}*.pkl", root_dir=Archiver.get_user_data_dir()):
            if f.endswith(cache_file):
                exists = True
                break
        
        return exists, cache_file

    @staticmethod
    @Halo(text='', spinner='dots')
    def saveStockData(stockDict, configManager, loadCount, intraday=False, downloadOnly=False, forceSave=False):
        exists, fileName = PKAssetsManager.afterMarketStockDataExists(
            configManager.isIntradayConfig() or intraday
        )
        
        outputFolder = Archiver.get_user_data_dir()
        if downloadOnly:
            outputFolder = tempfile.mkdtemp()
        
        cache_file = os.path.join(outputFolder, fileName)
        if not os.path.exists(cache_file) or forceSave or (loadCount >= 0 and len(stockDict) > (loadCount + 1)):
            try:
                with open(cache_file, "wb") as f:
                    pickle.dump(stockDict, f)
                OutputControls().printOutput(
                    colorText.GREEN + "=> Cached." + colorText.END
                )
            except Exception as e:
                default_logger().debug(e)
        else:
            OutputControls().printOutput(
                colorText.GREEN + "=> Already Cached." + colorText.END
            )
            if downloadOnly:
                shutil.rmtree(outputFolder, ignore_errors=True)
        
        return cache_file

    @staticmethod
    def had_rate_limit_errors():
        return False

    @staticmethod
    @Halo(text='  [+] Downloading fresh data from Data Providers...', spinner='dots')
    def downloadLatestData(stockDict, configManager, stockCodes=[], exchangeSuffix=".NS", downloadOnly=False, numStocksPerIteration=0):
        pass  # Implementation details would go here

    @staticmethod
    def loadStockData(
        stockDict,
        configManager,
        downloadOnly=False,
        defaultAnswer=None,
        retrial=False,
        forceLoad=False,
        stockCodes=[],
        exchangeSuffix=".NS",
        isIntraday=False,
        forceRedownload=False,
        userDownloadOption=None
    ):
        isIntraday = isIntraday or configManager.isIntradayConfig()
        exists, cache_file = PKAssetsManager.afterMarketStockDataExists(
            isIntraday, forceLoad=forceLoad
        )
        
        initialLoadCount = len(stockDict)
        leftOutStocks = None
        recentDownloadFromOriginAttempted = False
        isTrading = PKDateUtilities.isTradingTime() and (PKDateUtilities.wasTradedOn() or not PKDateUtilities.isTodayHoliday()[0])
        
        if userDownloadOption is not None and "B" in userDownloadOption:  # Backtests
            pass  # Implementation details would go here
        
        if configManager.baseIndex not in stockCodes:
            stockCodes.insert(0, configManager.baseIndex)
        
        if (stockCodes is not None and len(stockCodes) > 0) and (isTrading or downloadOnly):
            pass  # Implementation details would go here
        
        if downloadOnly or isTrading:
            pass  # Implementation details would go here
        
        default_logger().debug(
            f"Stock data cache file:{cache_file} exists ->{str(exists)}"
        )
        
        stockDataLoaded = False
        srcFilePath = os.path.join(Archiver.get_user_data_dir(), cache_file)
        
        if os.path.exists(srcFilePath) and not forceRedownload:
            stockDict, stockDataLoaded = PKAssetsManager.loadDataFromLocalPickle(
                stockDict, configManager, downloadOnly, defaultAnswer, exchangeSuffix, cache_file, isTrading
            )
        
        if (not exists or not stockDataLoaded) or forceRedownload:
            pass  # Implementation details would go here
        
        if not stockDataLoaded:
            pass  # Implementation details would go here
        
        if not stockDataLoaded and not recentDownloadFromOriginAttempted and not PKAssetsManager.had_rate_limit_errors():
            pass  # Implementation details would go here
        
        stockDataLoaded = stockDataLoaded or (len(stockDict) > 0 and (len(stockDict) != initialLoadCount))
        leftOutStocks = list(set(stockCodes) - set(list(stockDict.keys())))
        
        if len(leftOutStocks) > int(len(stockCodes) * 0.05) and not PKAssetsManager.had_rate_limit_errors():
            pass  # Implementation details would go here
        
        if stockDataLoaded and downloadOnly:
            pass  # Implementation details would go here
        
        return stockDict

    @staticmethod
    @Halo(text='  [+] Loading data from local cache...', spinner='dots')
    def loadDataFromLocalPickle(stockDict, configManager, downloadOnly, defaultAnswer, exchangeSuffix, cache_file, isTrading):
        stockDataLoaded = False
        srcFilePath = os.path.join(Archiver.get_user_data_dir(), cache_file)
        
        try:
            with open(srcFilePath, "rb") as f:
                stockData = pickle.load(f)
            if not stockData:
                return stockDict, stockDataLoaded
            
            if not downloadOnly:
                OutputControls().printOutput(
                    colorText.GREEN
                    + f"\n  [+] Automatically Using [{len(stockData)}] Tickers' Cached Stock Data"
                    + (" due to After-Market hours" if not PKDateUtilities.isTradingTime() else "")
                    + colorText.END
                )
            
            multiIndex = stockData.keys()
            if isinstance(multiIndex, pd.MultiIndex):
                listStockCodes = list(stockData.index.get_level_values(0).unique())
            else:
                listStockCodes = list(stockData.keys())
            
            if exchangeSuffix and any(exchangeSuffix in code for code in listStockCodes):
                pass  # Implementation details would go here
            
            for stock in listStockCodes:
                df_or_dict = stockData.get(stock)
                df_or_dict = df_or_dict.to_dict("split") if isinstance(df_or_dict, pd.DataFrame) else df_or_dict
                existingPreLoadedData = stockDict.get(stock)
                if existingPreLoadedData:
                    pass  # Implementation details would go here
                elif not isTrading:
                    stockDict[stock] = df_or_dict
            
            stockDataLoaded = True
        except Exception as e:
            default_logger().debug(e)
        
        return stockDict, stockDataLoaded

    @staticmethod
    @Halo(text='', spinner='dots')
    def downloadSavedDefaultsFromServer(cache_file):
        pass  # Implementation details would go here

    @staticmethod
    def downloadSavedDataFromServer(stockDict, configManager, downloadOnly, defaultAnswer, retrial, forceLoad, stockCodes, exchangeSuffix, isIntraday, forceRedownload, cache_file, isTrading):
        pass  # Implementation details would go here

    @staticmethod
    def promptFileExists(cache_file="stock_data_*.pkl", defaultAnswer=None):
        pass  # Implementation details would go here

    @staticmethod
    def make_hyperlink(stock_code):
        return stock_code