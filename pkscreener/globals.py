#!/usr/bin/python3
import os
import random
import warnings
warnings.simplefilter("ignore", UserWarning,append=True)
os.environ["PYTHONWARNINGS"]="ignore::UserWarning"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import logging
import multiprocessing
import sys
import time
import urllib
import warnings
from datetime import datetime, UTC, timedelta
from time import sleep

import numpy as np

warnings.simplefilter("ignore", DeprecationWarning)
warnings.simplefilter("ignore", FutureWarning)
import pandas as pd
from alive_progress import alive_bar
from PKDevTools.classes.Committer import Committer
from PKDevTools.classes.ColorText import colorText
from PKDevTools.classes.PKDateUtilities import PKDateUtilities
from PKDevTools.classes.log import default_logger #, tracelog
from PKDevTools.classes.SuppressOutput import SuppressOutput
from PKDevTools.classes import Archiver
from PKDevTools.classes.Telegram import (
    is_token_telegram_configured,
    send_document,
    send_message,
    send_photo,
    send_media_group
)
from PKNSETools.morningstartools.PKMorningstarDataFetcher import morningstarDataFetcher
from PKNSETools.Nasdaq.PKNasdaqIndex import PKNasdaqIndexFetcher
from tabulate import tabulate
from halo import Halo

import pkscreener.classes.ConfigManager as ConfigManager
import pkscreener.classes.Fetcher as Fetcher
import pkscreener.classes.ScreeningStatistics as ScreeningStatistics
from pkscreener.classes import Utility,ConsoleUtility, ConsoleMenuUtility, ImageUtility
from pkscreener.classes.Utility import STD_ENCODING
from pkscreener.classes import VERSION, PortfolioXRay
from pkscreener.classes.Backtest import backtest, backtestSummary
from pkscreener.classes.PKSpreadsheets import PKSpreadsheets
from PKDevTools.classes.OutputControls import OutputControls
from PKDevTools.classes.Environment import PKEnvironment
from pkscreener.classes.CandlePatterns import CandlePatterns
from pkscreener.classes import AssetsManager
from PKDevTools.classes.FunctionTimeouts import exit_after
from pkscreener.classes.MenuOptions import (
    level0MenuDict,
    level1_X_MenuDict,
    level1_P_MenuDict,
    level2_X_MenuDict,
    level2_P_MenuDict,
    level3_X_ChartPattern_MenuDict,
    level3_X_PopularStocks_MenuDict,
    level3_X_PotentialProfitable_MenuDict,
    PRICE_CROSS_SMA_EMA_DIRECTION_MENUDICT,
    PRICE_CROSS_SMA_EMA_TYPE_MENUDICT,
    PRICE_CROSS_PIVOT_POINT_TYPE_MENUDICT,
    level3_X_Reversal_MenuDict,
    level4_X_Lorenzian_MenuDict,
    level4_X_ChartPattern_Confluence_MenuDict,
    level4_X_ChartPattern_BBands_SQZ_MenuDict,
    level4_X_ChartPattern_MASignalMenuDict,
    level1_index_options_sectoral,
    menus,
    MAX_SUPPORTED_MENU_OPTION,
    MAX_MENU_OPTION,
    PIPED_SCANNERS,
    PREDEFINED_SCAN_MENU_KEYS,
    PREDEFINED_SCAN_MENU_TEXTS,
    INDICES_MAP,
    CANDLESTICK_DICT
)
from pkscreener.classes.OtaUpdater import OTAUpdater
from pkscreener.classes.Portfolio import PortfolioCollection
from pkscreener.classes.PKTask import PKTask
from pkscreener.classes.PKScheduler import PKScheduler
from pkscreener.classes.PKScanRunner import PKScanRunner
from pkscreener.classes.PKMarketOpenCloseAnalyser import PKMarketOpenCloseAnalyser
from pkscreener.classes.PKPremiumHandler import PKPremiumHandler
from pkscreener.classes.AssetsManager import PKAssetsManager
from pkscreener.classes.PKAnalytics import PKAnalyticsService

if __name__ == '__main__':
    multiprocessing.freeze_support()

TEST_STKCODE = "SBIN"
# Constants
np.seterr(divide="ignore", invalid="ignore")

# Variabls
configManager = ConfigManager.tools()
configManager.getConfig(ConfigManager.parser)
defaultAnswer = None
fetcher = Fetcher.screenerStockDataFetcher(configManager)
mstarFetcher = morningstarDataFetcher(configManager)
keyboardInterruptEvent = None
keyboardInterruptEventFired=False
loadCount = 0
loadedStockData = False
m0 = menus()
m1 = menus()
m2 = menus()
m3 = menus()
m4 = menus()
maLength = None
nValueForMenu = 0
menuChoiceHierarchy = ""
newlyListedOnly = False
screenCounter = None
screener = ScreeningStatistics.ScreeningStatistics(configManager, default_logger())
screenResults = None
backtest_df = None
screenResultsCounter = None
selectedChoice = {"0": "", "1": "", "2": "", "3": "", "4": ""}
stockDictPrimary = None
stockDictSecondary = None
userPassedArgs = None
elapsed_time = 0
start_time = 0
scanCycleRunning = False
test_messages_queue = None
strategyFilter=[]
listStockCodes = None
lastScanOutputStockCodes = None
tasks_queue = None
results_queue = None
consumers = None
logging_queue = None
mp_manager = None
analysis_dict = {}
download_trials = 0
media_group_dict = {}
DEV_CHANNEL_ID="-1001785195297"
criteria_dateTime = None
saved_screen_results = None
show_saved_diff_results = False
resultsContentsEncoded = None
runCleanUp = False

def startMarketMonitor(mp_dict,keyboardevent):
    if not 'pytest' in sys.modules:
        from PKDevTools.classes.NSEMarketStatus import NSEMarketStatus
        NSEMarketStatus(mp_dict,keyboardevent).startMarketMonitor()

def finishScreening(
    downloadOnly,
    testing,
    stockDictPrimary,
    configManager,
    loadCount,
    testBuild,
    screenResults,
    saveResults,
    user=None,
):
    global defaultAnswer, menuChoiceHierarchy, userPassedArgs, selectedChoice
    if "RUNNER" not in os.environ.keys() or downloadOnly:

        saveDownloadedData(downloadOnly, testing, stockDictPrimary, configManager, loadCount)
    if not testBuild and not downloadOnly and not testing and ((userPassedArgs is not None and "|" not in userPassedArgs.options) or userPassedArgs is None):
        saveNotifyResultsFile(
            screenResults, saveResults, defaultAnswer, menuChoiceHierarchy, user=user
        )
    if ("RUNNER" in os.environ.keys() and not downloadOnly) or userPassedArgs.log:
        sendMessageToTelegramChannel(mediagroup=True,user=userPassedArgs.user)

def getDownloadChoices(defaultAnswer=None):
    pass
def getHistoricalDays(numStocks, testing):
    pass
def getScannerMenuChoices(
    testBuild=False,
    downloadOnly=False,
    startupoptions=None,
    menuOption=None,
    indexOption=None,
    executeOption=None,
    defaultAnswer=None,
    user=None
):
    executeOption = executeOption
    menuOption = menuOption
    indexOption = indexOption
    
    try:
        if menuOption is None:
            pass
        
        if menuOption in ["H", "U", "T", "E", "Y"]:
            pass
        elif menuOption in ["X", "C"]:
            indexOption, executeOption = initPostLevel0Execution(
                menuOption=menuOption,
                indexOption=indexOption,
                executeOption=executeOption,
            )
            indexOption, executeOption = initPostLevel1Execution(
                indexOption=indexOption, executeOption=executeOption
            )
    except:
        pass
    
    return menuOption, indexOption, executeOption, selectedChoice
def getSummaryCorrectnessOfStrategy(resultdf, summaryRequired=True):
    pass
def getTestBuildChoices(indexOption=None, executeOption=None, menuOption=None):
    pass
def getTopLevelMenuChoices(startupoptions, testBuild, downloadOnly, defaultAnswer=None):
    global selectedChoice, userPassedArgs, lastScanOutputStockCodes
    executeOption = None
    menuOption = None
    indexOption = None
    options = []
    if startupoptions is not None:
        options = startupoptions.split(":")
        menuOption = options[0] if len(options) >= 1 else None
        indexOption = options[1] if len(options) >= 2 else None
        executeOption = options[2] if len(options) >= 3 else None
    if testBuild:
        menuOption, indexOption, executeOption, selectedChoice = getTestBuildChoices(
            indexOption=indexOption,
            executeOption=executeOption,
            menuOption=menuOption,
        )
    elif downloadOnly:
        menuOption, indexOption, executeOption, selectedChoice = getDownloadChoices(
            defaultAnswer=defaultAnswer
        )
        intraday = userPassedArgs.intraday or configManager.isIntradayConfig()
        filePrefix = "INTRADAY_" if intraday else ""
        _, cache_file_name = AssetsManager.PKAssetsManager.afterMarketStockDataExists(intraday)
        Utility.tools.set_github_output(f"{filePrefix}DOWNLOAD_CACHE_FILE_NAME",cache_file_name)
    indexOption = 0 if lastScanOutputStockCodes is not None else indexOption
    return options, menuOption, indexOption, executeOption
def handleScannerExecuteOption4(executeOption, options):
    pass
def handleSecondaryMenuChoices(
    menuOption, testing=False, defaultAnswer=None, user=None
):
    pass
def showSendConfigInfo(defaultAnswer=None, user=None):
    pass
def showSendHelpInfo(defaultAnswer=None, user=None):
    pass
def ensureMenusLoaded(menuOption=None,indexOption=None,executeOption=None):
    try:
        if len(m0.menuDict.keys()) == 0:
            m0.renderForMenu(asList=True)
        if len(m1.menuDict.keys()) == 0:
            m1.renderForMenu(selectedMenu=m0.find(menuOption),asList=True)
        if len(m2.menuDict.keys()) == 0:
            m2.renderForMenu(selectedMenu=m1.find(indexOption),asList=True)
        if len(m3.menuDict.keys()) == 0:
            m3.renderForMenu(selectedMenu=m2.find(executeOption),asList=True)
    except:
        pass
def initExecution(menuOption=None):
    ConsoleUtility.PKConsoleTools.clearScreen(forceTop=True)
    if userPassedArgs is not None and userPassedArgs.pipedmenus is not None:
        pass
    
    m0.renderForMenu(selectedMenu=None, asList=(userPassedArgs is not None and userPassedArgs.options is not None))
    
    try:
        needsCalc = userPassedArgs is not None and userPassedArgs.backtestdaysago is not None
        pastDate = f"  [+] [ Running in Quick Backtest Mode for {colorText.WARN}{PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago) if needsCalc else 0)}{colorText.END} ]\n" if needsCalc else ""
        
        if menuOption is None:
            pass
        
        if menuOption == "" or menuOption is None:
            pass
        
        menuOption = menuOption.upper()
        selectedMenu = m0.find(menuOption)
        
        if selectedMenu is not None:
            if selectedMenu.menuKey == "Z":
                pass
            elif selectedMenu.menuKey in ["B", "C", "G", "H", "U", "T", "S", "E", "X", "Y", "M", "D", "I", "L", "F"]:
                ConsoleUtility.PKConsoleTools.clearScreen(forceTop=True)
                selectedChoice["0"] = selectedMenu.menuKey
                return selectedMenu
    except:
        pass
def initPostLevel0Execution(
    menuOption=None, indexOption=None, executeOption=None, skip=[], retrial=False
):
    ConsoleUtility.PKConsoleTools.clearScreen(forceTop=True)
    
    if menuOption is None:
        pass
    
    OutputControls().printOutput(
        colorText.FAIL
        + "  [+] You chose: "
        + level0MenuDict[menuOption].strip()
        + (f" (Piped Scan Mode) [{userPassedArgs.pipedmenus}]" if (userPassedArgs is not None and userPassedArgs.pipedmenus is not None) else "")
        + colorText.END
    )
    
    if indexOption is None:
        pass
    
    try:
        needsCalc = userPassedArgs is not None and userPassedArgs.backtestdaysago is not None
        pastDate = f"  [+] [ Running in Quick Backtest Mode for {colorText.WARN}{PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago) if needsCalc else 0)}{colorText.END} ]\n" if needsCalc else ""
        
        if indexOption is None:
            pass
        
        if (str(indexOption).isnumeric() and int(indexOption) > 1 and str(executeOption).isnumeric() and int(str(executeOption)) <= MAX_SUPPORTED_MENU_OPTION) or \
           ensureMenusLoaded(menuOption, indexOption, executeOption):
            if not PKPremiumHandler.hasPremium(m1.find(str(indexOption).upper())):
                pass
        
        if indexOption == "" or indexOption is None:
            pass
        elif not str(indexOption).isnumeric():
            pass
        else:
            indexOption = int(indexOption)
            if indexOption < 0 or indexOption > 15:
                pass
            elif indexOption == 13:
                pass
        
        if indexOption == 15:
            pass
        
        selectedChoice["1"] = str(indexOption)
    
    except:
        pass
    
    return indexOption, executeOption
def initPostLevel1Execution(indexOption, executeOption=None, skip=[], retrial=False):
    listStockCodes = [] if listStockCodes is None or len(listStockCodes) == 0 else listStockCodes
    
    if executeOption is None:
        pass
    
    try:
        needsCalc = userPassedArgs is not None and userPassedArgs.backtestdaysago is not None
        pastDate = f"  [+] [ Running in Quick Backtest Mode for {colorText.WARN}{PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago) if needsCalc else 0)}{colorText.END} ]\n" if needsCalc else ""
        
        if indexOption is not None and indexOption != "W":
            if executeOption is None:
                pass
            
            ensureMenusLoaded("X", indexOption, executeOption)
            
            if not PKPremiumHandler.hasPremium(m2.find(str(executeOption))):
                pass
            
            if executeOption == "":
                pass
            
            if not str(executeOption).isnumeric():
                pass
            else:
                executeOption = int(executeOption)
                if executeOption < 0 or executeOption > MAX_MENU_OPTION:
                    pass
        
        selectedChoice["2"] = str(executeOption)
    
    except:
        pass
    
    return indexOption, executeOption
def labelDataForPrinting(screenResults, saveResults, configManager, volumeRatio,executeOption, reversalOption, menuOption):
    # Publish to gSheet with https://github.com/burnash/gspread
    global menuChoiceHierarchy, userPassedArgs
    if saveResults is None:
        return
    try:
        isTrading = PKDateUtilities.isTradingTime() and not PKDateUtilities.isTodayHoliday()[0]
        if "RUNNER" not in os.environ.keys() and (isTrading or userPassedArgs.monitor or ("RSIi" in saveResults.columns)) and configManager.calculatersiintraday:
            screenResults['RSI'] = screenResults['RSI'].astype(str) + "/" + screenResults['RSIi'].astype(str)
            saveResults['RSI'] = saveResults['RSI'].astype(str) + "/" + saveResults['RSIi'].astype(str)
            screenResults.rename(columns={"RSI": "RSI/i"},inplace=True)
            saveResults.rename(columns={"RSI": "RSI/i"},inplace=True)
        sortKey = ["Volume"] if "RSI" not in menuChoiceHierarchy else ("RSIi" if (isTrading or "RSIi" in saveResults.columns) else "RSI")
        ascending = [False if "RSI" not in menuChoiceHierarchy else True]
        if executeOption == 21:
            if reversalOption in [3,5,6,7]:
                sortKey = ["MFI"]
                ascending = [reversalOption in [6,7]]
            elif reversalOption in [8,9]:
                sortKey = ["FVDiff"]
                ascending = [reversalOption in [9]]
        elif executeOption == 7:
            if reversalOption in [3]:
                if "SuperConfSort" in saveResults.columns:
                    sortKey = ["SuperConfSort"]
                    ascending = [False]
                else:
                    sortKey = ["Volume"]
                    ascending = [False]
            elif reversalOption in [4]:
                if "deviationScore" in saveResults.columns:
                    sortKey = ["deviationScore"]
                    ascending = [True]
                else:
                    sortKey = ["Volume"]
                    ascending = [False]
        elif executeOption == 23:
            sortKey = ["bbands_ulr_ratio_max5"] if "bbands_ulr_ratio_max5" in screenResults.columns else ["Volume"]
            ascending = [False]
        elif executeOption == 27: # ATR Cross
            sortKey = ["ATR"] if "ATR" in screenResults.columns else ["Volume"]
            ascending = [False]
        elif executeOption == 31: # DEEL Momentum
            sortKey = ["%Chng"]
            ascending = [False]
        try:
            try:
                screenResults[sortKey] = screenResults[sortKey].replace("", np.nan).replace(np.inf, np.nan).replace(-np.inf, np.nan).astype(float)
            except: # pragma: no cover
                pass
            try:
                saveResults[sortKey] = saveResults[sortKey].replace("", np.nan).replace(np.inf, np.nan).replace(-np.inf, np.nan).astype(float)
            except: # pragma: no cover
                pass
            screenResults.sort_values(by=sortKey, ascending=ascending, inplace=True)
            saveResults.sort_values(by=sortKey, ascending=ascending, inplace=True)
        except Exception as e: # pragma: no cover
            default_logger().debug(e, exc_info=True)
            pass
        columnsToBeDeleted = ["MFI","FVDiff","ConfDMADifference","bbands_ulr_ratio_max5", "RSIi"]
        if menuOption not in ["F"]:
            columnsToBeDeleted.extend(["ScanOption"])
        if "EoDDiff" in saveResults.columns:
            columnsToBeDeleted.extend(["Trend","Breakout"])
        if "SuperConfSort" in saveResults.columns:
            columnsToBeDeleted.extend(["SuperConfSort"])
        if "deviationScore" in saveResults.columns:
            columnsToBeDeleted.extend(["deviationScore"])
        if userPassedArgs is not None and userPassedArgs.options is not None and userPassedArgs.options.upper().startswith("C"):
            columnsToBeDeleted.append("FairValue")
        if executeOption == 27 and "ATR" in screenResults.columns: # ATR Cross
            # columnsToBeDeleted.append("Consol.")
            screenResults['ATR'] = screenResults['ATR'].astype(str)
            screenResults['ATR'] = colorText.GREEN + screenResults['ATR'] + colorText.END
        for column in columnsToBeDeleted:
            if column in saveResults.columns:
                saveResults.drop(column, axis=1, inplace=True, errors="ignore")
                screenResults.drop(column, axis=1, inplace=True, errors="ignore")
        if "Stock" in screenResults.columns:
            screenResults.set_index("Stock", inplace=True)
        if "Stock" in saveResults.columns:
            saveResults.set_index("Stock", inplace=True)
        screenResults['Volume'] = screenResults['Volume'].astype(str)
        saveResults['Volume'] = saveResults['Volume'].astype(str)
        screenResults.loc[:, "Volume"] = screenResults.loc[:, "Volume"].apply(
            lambda x: Utility.tools.formatRatio(float(ImageUtility.PKImageTools.removeAllColorStyles(x)), volumeRatio) if len(str(x).strip()) > 0 else ''
        )
        saveResults.loc[:, "Volume"] = saveResults.loc[:, "Volume"].apply(
            lambda x: str(x) + "x"
        )
        screenResults.rename(
            columns={
                "Trend": f"Trend({configManager.daysToLookback}Prds)",
                "Breakout": f"Breakout({configManager.daysToLookback}Prds)",
                # "Consol.": f"Consol.({configManager.daysToLookback}Prds)",
            },
            inplace=True,
        )
        saveResults.rename(
            columns={
                "Trend": f"Trend({configManager.daysToLookback}Prds)",
                "Breakout": f"Breakout({configManager.daysToLookback}Prds)",
                # "Consol.": f"Consol.({configManager.daysToLookback}Prds)",
            },
            inplace=True,
        )
    except Exception as e:  # pragma: no cover
        default_logger().debug(e, exc_info=True)
    screenResults.dropna(how= "all" if menuOption not in ["F"] else "any", axis=1, inplace=True)
    saveResults.dropna(how= "all" if menuOption not in ["F"] else "any", axis=1, inplace=True)
    return screenResults, saveResults
def isInterrupted():
    global keyboardInterruptEventFired
    return keyboardInterruptEventFired
def resetUserMenuChoiceOptions():
    pass

@Halo(text='', spinner='dots')
def refreshStockData(startupoptions=None):
    pass
def closeWorkersAndExit():
    global consumers, tasks_queue,userPassedArgs
    if consumers is not None:
        PKScanRunner.terminateAllWorkers(userPassedArgs=userPassedArgs,consumers=consumers, tasks_queue=tasks_queue, testing=userPassedArgs.testbuild)
def main(userArgs=None, optionalFinalOutcome_df=None):
    global lastScanOutputStockCodes, scanCycleRunning, runCleanUp, test_messages_queue, show_saved_diff_results, criteria_dateTime, analysis_dict, mp_manager, listStockCodes, screenResults, selectedChoice, defaultAnswer, menuChoiceHierarchy, screenCounter, screenResultsCounter, stockDictPrimary, stockDictSecondary, userPassedArgs, loadedStockData, keyboardInterruptEvent, loadCount, maLength, newlyListedOnly, keyboardInterruptEventFired, strategyFilter, elapsed_time, start_time
    
    selectedChoice = {"0": "", "1": "", "2": "", "3": "", "4": ""}
    elapsed_time = 0 if not scanCycleRunning else elapsed_time
    start_time = 0 if not scanCycleRunning else start_time
    testing = False if userArgs is None else (userArgs.testbuild and userArgs.prodbuild)
    testBuild = False if userArgs is None else (userArgs.testbuild and not testing)
    downloadOnly = False if userArgs is None else userArgs.download
    startupoptions = None if userArgs is None else userArgs.options
    user = None if userArgs is None else userArgs.user
    defaultAnswer = None if userArgs is None else userArgs.answerdefault
    userPassedArgs = userArgs
    runOptionName = ""
    options = []
    strategyFilter = []
    test_messages_queue = []
    describeUser()
    
    if keyboardInterruptEventFired:
        return None, None
    
    screenCounter = multiprocessing.Value("i", 1)
    screenResultsCounter = multiprocessing.Value("i", 0)
    
    if mp_manager is None:
        mp_manager = multiprocessing.Manager()
        
    if keyboardInterruptEvent is None and not keyboardInterruptEventFired:
        keyboardInterruptEvent = mp_manager.Event()
        mkt_monitor_dict = mp_manager.dict()
        startMarketMonitor(mkt_monitor_dict, keyboardInterruptEvent)
        
    keyboardInterruptEventFired = False
    
    if stockDictPrimary is None or isinstance(stockDictPrimary, dict):
        stockDictPrimary = mp_manager.dict()
        stockDictSecondary = mp_manager.dict()
        loadCount = 0
    
    minRSI = 0
    maxRSI = 100
    insideBarToLookback = 7
    respChartPattern = None
    daysForLowestVolume = 30
    backtestPeriod = 0
    reversalOption = None
    listStockCodes = None if lastScanOutputStockCodes is None else lastScanOutputStockCodes
    lastScanOutputStockCodes = None
    
    if not runCleanUp and userPassedArgs is not None and not userPassedArgs.systemlaunched:
        cleanupLocalResults()
    
    if userPassedArgs.log:
        default_logger().debug(f"User Passed args: {userPassedArgs}")
    
    screenResults, saveResults = PKScanRunner.initDataframes()
    options, menuOption, indexOption, executeOption = getTopLevelMenuChoices(
        startupoptions, testBuild, downloadOnly, defaultAnswer=defaultAnswer
    )
    
    selectedMenu = initExecution(menuOption=menuOption)
    menuOption = selectedMenu.menuKey
    
    if menuOption in ["F", "M", "S", "B", "G", "C", "P", "D"] or selectedMenu.isPremium:
        ensureMenusLoaded(menuOption, indexOption, executeOption)
        if not PKPremiumHandler.hasPremium(selectedMenu):
            PKAnalyticsService().send_event(f"non_premium_user_{menuOption}_{indexOption}_{executeOption}")
            PKAnalyticsService().send_event("app_exit")
            sys.exit(0)
    
    if menuOption in ["X", "T", "E", "Y", "U", "H", "C"]:
        menuOption, indexOption, executeOption, selectedChoice = getScannerMenuChoices(
            testBuild or testing,
            downloadOnly,
            startupoptions,
            menuOption=menuOption,
            indexOption=indexOption,
            executeOption=executeOption,
            defaultAnswer=defaultAnswer,
            user=user,
        )
        
        if indexOption is None:
            return None, None
        
        if menuOption in ["H", "U", "T", "E", "Y"]:
            ConsoleUtility.PKConsoleTools.clearScreen(forceTop=True)
            return None, None
    
    handleMenu_XBG(menuOption, indexOption, executeOption)
    
    if str(indexOption).upper() == "M" or str(executeOption).upper() == "M":
        ConsoleUtility.PKConsoleTools.clearScreen(forceTop=True)
        return None, None
    
    listStockCodes = handleRequestForSpecificStocks(options, indexOption)
    handleExitRequest(executeOption)
    
    if executeOption is None:
        executeOption = 0
    
    executeOption = int(executeOption)
    volumeRatio = configManager.volumeRatio
    
    if str(indexOption).isnumeric() and int(indexOption) > 1 and executeOption <= MAX_SUPPORTED_MENU_OPTION:
        ensureMenusLoaded(menuOption, indexOption, executeOption)
        if not PKPremiumHandler.hasPremium(m2.find(str(executeOption).upper())):
            PKAnalyticsService().send_event(f"non_premium_user_{menuOption}_{indexOption}_{executeOption}")
            PKAnalyticsService().send_event("app_exit")
            sys.exit(0)
    
    if ((not str(indexOption).isnumeric() and str(indexOption).upper() in ["W", "E", "M", "N", "Z", "S"]) or
        (str(indexOption).isnumeric() and (int(indexOption) >= 0 and int(indexOption) < 16))):
        
        configManager.getConfig(ConfigManager.parser)
        
        try:
            if str(indexOption).upper() in ["W", "E", "S"]:
                if not PKPremiumHandler.hasPremium(m1.find(str(indexOption).upper())):
                    PKAnalyticsService().send_event(f"non_premium_user_{menuOption}_{indexOption}_{executeOption}")
                    PKAnalyticsService().send_event("app_exit")
                    sys.exit(0)
            
            if indexOption == "W":
                listStockCodes = fetcher.fetchWatchlist()
                if listStockCodes is None:
                    input(
                        colorText.FAIL
                        + f"  [+] Please create the watchlist.xlsx file in {os.getcwd()} and Restart the Program!"
                        + colorText.END
                    )
                    PKAnalyticsService().send_event("app_exit")
                    sys.exit(0)
            elif indexOption == "Z":
                OutputControls().takeUserInput(
                    colorText.FAIL
                    + "  [+] Press <Enter> to Exit!"
                    + colorText.END
                )
                PKAnalyticsService().send_event("app_exit")
                sys.exit(0)
            else:
                if str(indexOption) not in ["S"]:
                    listStockCodes = prepareStocksForScreening(testing, downloadOnly, listStockCodes, indexOption)
        
        except urllib.error.URLError as e:
            default_logger().debug(e, exc_info=True)
            OutputControls().printOutput(
                colorText.FAIL
                + "\n\n  [+] Oops! It looks like you don't have an Internet connectivity at the moment!"
                + colorText.END
            )
            OutputControls().takeUserInput("Press <Enter> to continue...")
            ConsoleUtility.PKConsoleTools.clearScreen(clearAlways=True, forceTop=True)
            return None, None
        
        if userPassedArgs.options is None or len(userPassedArgs.options) == 0:
            userPassedArgs.options = ""
            for choice in selectedChoice.keys():
                userPassedArgs.options = (f"{userPassedArgs.options}:" if len(userPassedArgs.options) > 0 else '') + f"{selectedChoice[choice]}"
        
        loadedStockData = loadedStockData and stockDictPrimary is not None and len(stockDictPrimary) > 0
        
        if (menuOption in ["X", "B", "G", "S", "F"] and not loadedStockData) or (
            configManager.cacheEnabled and not loadedStockData and not testing):
            
            try:
                import tensorflow as tf # type: ignore
                with tf.device("/device:GPU:0"):
                    stockDictPrimary, stockDictSecondary = loadDatabaseOrFetch(downloadOnly, listStockCodes, menuOption, indexOption)
            except:
                stockDictPrimary, stockDictSecondary = loadDatabaseOrFetch(downloadOnly, listStockCodes, menuOption, indexOption)
                pass
        
        loadCount = len(stockDictPrimary) if stockDictPrimary is not None else 0
        
        savedOrDownloadedKeys = list(stockDictPrimary.keys())
        missingStocks = set(listStockCodes) - set(savedOrDownloadedKeys)
        OutputControls().printOutput(f"{colorText.GREEN}  [+] Adding {len(listStockCodes)-len(missingStocks)} stocks out of {len(listStockCodes)} to the queue...{colorText.END}")
        listStockCodes = list(set(listStockCodes)-set(missingStocks)) if not downloadOnly else listStockCodes
        
        if downloadOnly:
            OutputControls().printOutput(
                colorText.WARN
                + "  [+] Starting download.. Press Ctrl+C to stop!"
            )
            if not configManager.isIntradayConfig():
                fetcher.saveAllNSEIndices()
        
        samplingDuration, fillerPlaceHolder, actualHistoricalDuration = PKScanRunner.getScanDurationParameters(testing, menuOption)
        totalStocksInReview = 0
        savedStocksCount = 0
        downloadedRecently = False
        items = []
        backtest_df = None
        bar, spinner = Utility.tools.getProgressbarStyle()
        
        OutputControls().printOutput(f"{colorText.GREEN}  [+] Adding stocks to the queue...{colorText.END}")
        
        with alive_bar(actualHistoricalDuration, bar=bar, spinner=spinner) as progressbar:
            while actualHistoricalDuration >= 0:
                daysInPast = PKScanRunner.getBacktestDaysForScan(userPassedArgs, backtestPeriod, menuOption, actualHistoricalDuration)
                
                try:
                    listStockCodes, savedStocksCount, pastDate = PKScanRunner.getStocksListForScan(userPassedArgs, menuOption, totalStocksInReview, downloadedRecently, daysInPast) if menuOption not in ["C"] else (listStockCodes, 0, "")
                except KeyboardInterrupt:
                    try:
                        keyboardInterruptEvent.set()
                        keyboardInterruptEventFired = True
                        actualHistoricalDuration = -1
                        break
                    except KeyboardInterrupt:
                        pass
                    OutputControls().printOutput(
                        colorText.FAIL
                        + "\n  [+] Terminating Script, Please wait..."
                        + colorText.END
                    )
                except Exception:
                    pass
                
                exchangeName = "NASDAQ" if (indexOption == 15 or (configManager.defaultIndex == 15 and indexOption == 0)) else "INDIA"
                runOptionName = PKScanRunner.getFormattedChoices(userPassedArgs, selectedChoice)
                
                if ((":0:" in runOptionName or "_0_" in runOptionName) and userPassedArgs.progressstatus is not None) or userPassedArgs.progressstatus is not None:
                    runOptionName = userPassedArgs.progressstatus.split("=>")[0].split("  [+] ")[1]
                
                if menuOption in ["F"]:
                    if "^NSEI" in listStockCodes:
                        listStockCodes.remove("^NSEI")
                    items = PKScanRunner.addScansWithDefaultParams(userPassedArgs, testing, testBuild, newlyListedOnly, downloadOnly, backtestPeriod, listStockCodes, menuOption, exchangeName, executeOption, volumeRatio, items, daysInPast, runOption=f"{userPassedArgs.options} =>{runOptionName} => {menuChoiceHierarchy}")
                else:
                    PKScanRunner.addStocksToItemList(userPassedArgs, testing, testBuild, newlyListedOnly, downloadOnly, minRSI, maxRSI, insideBarToLookback, respChartPattern, daysForLowestVolume, backtestPeriod, reversalOption, maLength, listStockCodes, menuOption, exchangeName, executeOption, volumeRatio, items, daysInPast, runOption=f"{userPassedArgs.options} =>{runOptionName} => {menuChoiceHierarchy}")
                
                if savedStocksCount > 0:
                    progressbar.text(
                        colorText.GREEN
                        + f"Total Stocks: {len(items)}. Added {savedStocksCount} to Stocks from {pastDate} saved from earlier..."
                        + colorText.END
                    )
                
                fillerPlaceHolder = fillerPlaceHolder + 1
                actualHistoricalDuration = samplingDuration - fillerPlaceHolder
                
                if actualHistoricalDuration >= 0:
                    progressbar()
        
        OutputControls().moveCursorUpLines(1 if userPassedArgs.monitor else 2)
        
        if not keyboardInterruptEventFired:
            global tasks_queue, results_queue, consumers, logging_queue
            screenResults, saveResults, backtest_df, tasks_queue, results_queue, consumers, logging_queue = PKScanRunner.runScanWithParams(userPassedArgs, keyboardInterruptEvent, screenCounter, screenResultsCounter, stockDictPrimary, stockDictSecondary, testing, backtestPeriod, menuOption, executeOption, samplingDuration, items, screenResults, saveResults, backtest_df, scanningCb=runScanners, tasks_queue=tasks_queue, results_queue=results_queue, consumers=consumers, logging_queue=logging_queue)
            
            if userPassedArgs is not None and not userPassedArgs.testalloptions and (userPassedArgs.monitor is None and "|" not in userPassedArgs.options and not userPassedArgs.options.upper().startswith("C")):
                tasks_queue = None
                results_queue = None
                consumers = None
            
            if not downloadOnly and menuOption in ["X", "G", "C", "F"]:
                if menuOption == "G":
                    userPassedArgs.backtestdaysago = backtestPeriod
                
                if screenResults is not None and len(screenResults) > 0:
                    screenResults, saveResults = labelDataForPrinting(
                        screenResults, saveResults, configManager, volumeRatio, executeOption, reversalOption or respChartPattern, menuOption
                    )
                
                if not newlyListedOnly and not configManager.showunknowntrends and screenResults is not None and len(screenResults) > 0 and not userPassedArgs.runintradayanalysis:
                    screenResults, saveResults = removeUnknowns(screenResults, saveResults)
                    OutputControls().printOutput(colorText.FAIL + f"  [+] Configuration to remove unknown cell values resulted into removing all rows!" + colorText.END)
                
                if len(strategyFilter) > 0 and saveResults is not None and len(saveResults) > 0:
                    df_screenResults = None
                    cleanedUpSaveResults = PortfolioXRay.cleanupData(saveResults)
                    
                    for strFilter in strategyFilter:
                        cleanedUpSaveResults = PortfolioXRay.strategyForKey(strFilter)(cleanedUpSaveResults)
                        saveResults = saveResults[saveResults.index.isin(cleanedUpSaveResults.index.values)]
                    
                    for stk in saveResults.index.values:
                        df_screenResults_filter = screenResults[screenResults.index.astype(str).str.contains(f"NSE%3A{stk}") == True]
                        df_screenResults = pd.concat([df_screenResults, df_screenResults_filter], axis=0)
                    
                    if df_screenResults is None or len(df_screenResults) == 0:
                        OutputControls().printOutput(colorText.FAIL + f"  [+] Of the {len(screenResults) if screenResults is not None else 0} stocks, no results matching the selected strategies!" + colorText.END)
                    
                    screenResults = df_screenResults
                
                if "|" not in userPassedArgs.options:
                    try:
                        printNotifySaveScreenedResults(
                            screenResults,
                            saveResults,
                            selectedChoice,
                            menuChoiceHierarchy,
                            testing,
                            user=user,
                            executeOption=executeOption,
                            menuOption=menuOption
                        )
                    except Exception as e:
                        default_logger().debug(e, exc_info=True)
                        if userPassedArgs.log:
                            import traceback
                            traceback.print_exc()
                        pass
        
        if (menuOption in ["X", "C", "F"] and (userPassedArgs.monitor is None or configManager.alwaysExportToExcel)) or ("|" not in userPassedArgs.options and menuOption not in ["B"]):
            finishScreening(
                downloadOnly,
                testing,
                stockDictPrimary,
                configManager,
                loadCount,
                testBuild,
                screenResults,
                saveResults,
                user,
            )
    
    newlyListedOnly = False
    resetConfigToDefault()
    
    if userPassedArgs is not None:
        existingTitle = f"{userPassedArgs.pipedtitle}|" if userPassedArgs.pipedtitle is not None else ""
        choiceSegments = menuChoiceHierarchy.split(">")
        choiceSegments = f"{choiceSegments[-2]} > {choiceSegments[-1]}" if len(choiceSegments) >= 4 else f"{choiceSegments[-1]}"
        userPassedArgs.pipedtitle = f'{existingTitle}{choiceSegments}[{len(saveResults)}]'
        
        if userPassedArgs.runintradayanalysis:
            return analysisFinalResults(screenResults, saveResults, optionalFinalOutcome_df, runOptionName)
        else:
            return screenResults, saveResults

    return None, None

@Halo(text='', spinner='dots')
def getPerformanceStats():
    pass
@Halo(text='', spinner='dots')
def getMFIStats(popOption):
    pass
@Halo(text='', spinner='dots')
def analysisFinalResults(screenResults,saveResults,optionalFinalOutcome_df,runOptionName=None):
    pass
@exit_after(10)
def tryLoadDataOnBackgroundThread():
    pass          
def loadDatabaseOrFetch(downloadOnly, listStockCodes, menuOption, indexOption): 
    global stockDictPrimary,stockDictSecondary, configManager, defaultAnswer, userPassedArgs, loadedStockData
    if menuOption not in ["C"]:
        stockDictPrimary = AssetsManager.PKAssetsManager.loadStockData(
                    stockDictPrimary,
                    configManager,
                    downloadOnly=downloadOnly,
                    defaultAnswer=defaultAnswer,
                    forceLoad=(menuOption in ["X", "B", "G", "S", "F"]),
                    stockCodes = listStockCodes,
                    exchangeSuffix = "" if (indexOption == 15 or (configManager.defaultIndex == 15 and indexOption == 0)) else ".NS",
                    userDownloadOption = menuOption
            )
    if menuOption not in ["C"] and (userPassedArgs is not None and (userPassedArgs.monitor is not None or \
                                    ("|" in userPassedArgs.options and ':i' in userPassedArgs.options) or \
                                    (":33:3:" in userPassedArgs.options or \
                                     ":32:" in userPassedArgs.options or \
                                        ":38:" in userPassedArgs.options))) :#not configManager.isIntradayConfig() and configManager.calculatersiintraday:
        prevDuration = configManager.duration
        prevPeriod = configManager.period
        candleDuration = (userPassedArgs.intraday if (userPassedArgs is not None and userPassedArgs.intraday is not None) else ("1m" if configManager.duration.endswith("d") else configManager.duration))
        configManager.toggleConfig(candleDuration=candleDuration,clearCache=False)
        if userPassedArgs is not None and ":33:3:" in userPassedArgs.options:
            exists, cache_file = AssetsManager.PKAssetsManager.afterMarketStockDataExists(True, forceLoad=(menuOption in ["X", "B", "G", "S", "F"]))
            cache_file = os.path.join(Archiver.get_user_data_dir(),cache_file)
            cacheFileSize = os.stat(cache_file).st_size if os.path.exists(cache_file) else 0
            if cacheFileSize < 1024*1024*100: # 1m data for 5d is at least 450MB
                configManager.deleteFileWithPattern(pattern="*intraday_stock_data_*.pkl",rootDir=Archiver.get_user_data_dir())
            configManager.duration = "1m"
            configManager.period = "5d"
            configManager.setConfig(ConfigManager.parser,default=True,showFileCreatedText=False)
        # We also need to load the intraday data to be able to calculate intraday RSI
        stockDictSecondary = AssetsManager.PKAssetsManager.loadStockData(
                        stockDictSecondary,
                        configManager,
                        downloadOnly=downloadOnly,
                        defaultAnswer=defaultAnswer,
                        forceLoad=(menuOption in ["X", "B", "G", "S", "F"]),
                        stockCodes = listStockCodes,
                        isIntraday=True,
                        exchangeSuffix = "" if (indexOption == 15 or (configManager.defaultIndex == 15 and indexOption == 0)) else ".NS",
                        userDownloadOption = menuOption
                )
        configManager.duration = prevDuration
        configManager.period = prevPeriod
        configManager.setConfig(ConfigManager.parser,default=True,showFileCreatedText=False)
    loadedStockData = True
    Utility.tools.loadLargeDeals()
    return stockDictPrimary, stockDictSecondary
def getLatestTradeDateTime(stockDictPrimary):
    pass
def FinishBacktestDataCleanup(backtest_df, df_xray):
    pass
def addOrRunPipedMenus():
    pass

def describeUser():
    if not configManager.enableUsageAnalytics:
        return
    service = PKAnalyticsService()
    func_args = None
    task = PKTask("Usage Analytics",
                    long_running_fn=service.collectMetrics,
                    long_running_fn_args=func_args)
    task.total = 1
    try:
        # On Github CI, we may run out of memory because of saving results in
        # shared multiprocessing dict.
        PKScheduler.scheduleTasks([task],"Starting up...", showProgressBars=False,submitTaskAsArgs=False,timeout=600)
    except Exception as e: # pragma: no cover
        pass
@Halo(text='', spinner='dots')
def prepareGroupedXRay(backtestPeriod, backtest_df):
    pass
def showSortedBacktestData(backtest_df, summary_df, sortKeys):
    OutputControls().printOutput(
                    colorText.FAIL
                    + "  [+] Would you like to sort the results?"
                    + colorText.END
                )
    OutputControls().printOutput(
                    colorText.GREEN
                    + "  [+] Press :\n   [+] s, v, t, m : sort by Stocks, Volume, Trend, MA-Signal\n   [+] d : sort by date\n   [+] 1,2,3...30 : sort by period\n   [+] n : Exit sorting\n"
                    + colorText.END
                )
    if defaultAnswer is None:
        choice = input(
                        colorText.FAIL + "  [+] Select option:"
                    )
        OutputControls().printOutput(colorText.END, end="")
        if choice.upper() in sortKeys.keys():
            ConsoleUtility.PKConsoleTools.clearScreen(forceTop=True)
            showBacktestResults(backtest_df, sortKeys[choice.upper()])
            showBacktestResults(summary_df, optionalName="Summary")
        else:
            sorting = False
    else:
        OutputControls().printOutput("Finished backtesting!")
        sorting = False
    return sorting

def resetConfigToDefault(force=False):
    global userPassedArgs
    # isIntraday = userPassedArgs is not None and userPassedArgs.intraday is not None
    # if configManager.isIntradayConfig() or isIntraday:
    #     configManager.toggleConfig(candleDuration="1d", clearCache=False)
    if userPassedArgs is not None and userPassedArgs.monitor is None:
        if "PKDevTools_Default_Log_Level" in os.environ.keys():
            if userPassedArgs is None or (userPassedArgs is not None and userPassedArgs.options is not None and "|" not in userPassedArgs.options and not userPassedArgs.runintradayanalysis and userPassedArgs.pipedtitle is None):
                del os.environ['PKDevTools_Default_Log_Level']
        configManager.logsEnabled = False
    if force:
        configManager.logsEnabled = False
    configManager.setConfig(ConfigManager.parser,default=True,showFileCreatedText=False)

def prepareStocksForScreening(testing, downloadOnly, listStockCodes, indexOption):
    if not downloadOnly:
        updateMenuChoiceHierarchy()
    indexOption = int(indexOption)
    if listStockCodes is None or len(listStockCodes) == 0:
        if indexOption >= 0 and indexOption <= 14:
            shouldSuppress = not OutputControls().enableMultipleLineOutput
            with SuppressOutput(suppress_stderr=shouldSuppress, suppress_stdout=shouldSuppress):
                listStockCodes = fetcher.fetchStockCodes(
                                indexOption, stockCode=None
                            )
        elif indexOption == 15:
            OutputControls().printOutput("  [+] Getting Stock Codes From NASDAQ... ", end="")
            nasdaq = PKNasdaqIndexFetcher(configManager)
            listStockCodes,_ = nasdaq.fetchNasdaqIndexConstituents()
            if len(listStockCodes) > 10:
                OutputControls().printOutput(
                    colorText.GREEN
                    + ("=> Done! Fetched %d stock codes." % len(listStockCodes))
                    + colorText.END
                )
                if configManager.shuffleEnabled:
                    random.shuffle(listStockCodes)
                    OutputControls().printOutput(
                        colorText.BLUE
                        + "  [+] Stock shuffling is active."
                        + colorText.END
                    )
            else:
                OutputControls().printOutput(
                    colorText.FAIL
                    + ("=> Failed! Could not fetch stock codes from NASDAQ!")
                    + colorText.END
                )
        if (listStockCodes is None or len(listStockCodes) == 0) and testing:
            listStockCodes = [TEST_STKCODE if indexOption < 15 else "AMD"]
    if indexOption == 0:
        selectedChoice["3"] = ".".join(listStockCodes)
    if testing:
        listStockCodes = [random.choice(listStockCodes)]
    return listStockCodes

def handleMonitorFiveEMA():
    pass

def handleRequestForSpecificStocks(options, indexOption):
    global listStockCodes
    listStockCodes = [] if listStockCodes is None or len(listStockCodes) ==0 else listStockCodes
    strOptions = ""
    if isinstance(options, list):
        strOptions = ":".join(options).split(">")[0]
    else:
        strOptions = options.split(">")[0]
    
    if indexOption == 0:
        if len(strOptions) >= 4:
            strOptions = strOptions.replace(":D:",":").replace(">","")
            providedOptions = strOptions.split(":")
            for option in providedOptions:
                if not "".join(str(option).split(".")).isdecimal() and len(option.strip()) > 1:
                    listStockCodes = str(option.strip()).split(",")
                    break
    return listStockCodes

def handleExitRequest(executeOption):
    if executeOption == "Z":
        OutputControls().takeUserInput(
            colorText.FAIL
            + "  [+] Press <Enter> to Exit!"
            + colorText.END
        )
        PKAnalyticsService().send_event("app_exit")
        sys.exit(0)

def handleMenu_XBG(menuOption, indexOption, executeOption):
    if menuOption in ["X", "B", "G", "C"]:
        selMenu = m0.find(menuOption)
        m1.renderForMenu(selMenu, asList=True)
        if indexOption is not None:
            selMenu = m1.find(indexOption)
            m2.renderForMenu(selMenu, asList=True)
            if executeOption is not None:
                selMenu = m2.find(executeOption)
                m3.renderForMenu(selMenu, asList=True)


def updateMenuChoiceHierarchy():
    global userPassedArgs, selectedChoice, menuChoiceHierarchy
    try:
        menuChoiceHierarchy = f'{level0MenuDict[selectedChoice["0"]].strip()}'
        topLevelMenuDict  = level1_X_MenuDict if selectedChoice["0"] not in "P" else level1_P_MenuDict
        level2MenuDict = level2_X_MenuDict if selectedChoice["0"] not in "P" else level2_P_MenuDict
        if len(selectedChoice["1"]) > 0:
            menuChoiceHierarchy = f'{menuChoiceHierarchy}>{topLevelMenuDict[selectedChoice["1"]].strip()}'
        if len(selectedChoice["2"]) > 0:
            menuChoiceHierarchy = f'{menuChoiceHierarchy}>{level2MenuDict[selectedChoice["2"]].strip()}'
        if selectedChoice["0"] not in "P":
            if selectedChoice["2"] == "6":
                menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level3_X_Reversal_MenuDict[selectedChoice["3"]].strip()}'
                )
                if len(selectedChoice) >= 5 and selectedChoice["3"] in ["7","10"]:
                    menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level4_X_Lorenzian_MenuDict[selectedChoice["4"]].strip()}'
                )
            elif selectedChoice["2"] in ["30"]:
                if len(selectedChoice) >= 3:
                    menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level4_X_Lorenzian_MenuDict[selectedChoice["3"]].strip()}'
                )
            elif selectedChoice["2"] == "7":
                menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level3_X_ChartPattern_MenuDict[selectedChoice["3"]].strip()}'
                )
                if len(selectedChoice) >= 5 and selectedChoice["3"] == "3":
                    menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level4_X_ChartPattern_Confluence_MenuDict[selectedChoice["4"]].strip()}'
                )
                elif len(selectedChoice) >= 5 and selectedChoice["3"] == "6":
                    menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level4_X_ChartPattern_BBands_SQZ_MenuDict[selectedChoice["4"]].strip()}'
                )
                elif len(selectedChoice) >= 5 and selectedChoice["3"] == "9":
                    menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level4_X_ChartPattern_MASignalMenuDict[selectedChoice["4"]].strip()}'
                )
                elif len(selectedChoice) >= 5 and selectedChoice["3"] == "7":
                    menuChoiceHierarchy = (
                        menuChoiceHierarchy
                        + f'>{CANDLESTICK_DICT[selectedChoice["4"]].strip() if selectedChoice["4"] != 0 else "No Filter"}'
                )
            elif selectedChoice["2"] == "21":
                menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level3_X_PopularStocks_MenuDict[selectedChoice["3"]].strip()}'
                )
            elif selectedChoice["2"] == "33":
                menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{level3_X_PotentialProfitable_MenuDict[selectedChoice["3"]].strip()}'
                )
            elif selectedChoice["2"] == "40":
                menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{PRICE_CROSS_SMA_EMA_DIRECTION_MENUDICT[selectedChoice["3"]].strip()}'
                )
                menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{PRICE_CROSS_SMA_EMA_TYPE_MENUDICT[selectedChoice["4"]].strip()}'
                )
            elif selectedChoice["2"] == "41":
                menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{PRICE_CROSS_PIVOT_POINT_TYPE_MENUDICT[selectedChoice["3"]].strip()}'
                )
                menuChoiceHierarchy = (
                    menuChoiceHierarchy
                    + f'>{PRICE_CROSS_SMA_EMA_DIRECTION_MENUDICT[selectedChoice["4"]].strip()}'
                )
        
        intraday = "(Intraday)" if ("Intraday" not in menuChoiceHierarchy and (userPassedArgs is not None and userPassedArgs.intraday) or configManager.isIntradayConfig()) else ""
        menuChoiceHierarchy = f"{menuChoiceHierarchy}{intraday}"
        global nValueForMenu
        menuChoiceHierarchy = menuChoiceHierarchy.replace("N-",f"{nValueForMenu}-")
    except: # pragma: no cover
        pass
    ConsoleUtility.PKConsoleTools.clearScreen(forceTop=True)
    needsCalc = userPassedArgs is not None and userPassedArgs.backtestdaysago is not None
    pastDate = f"[ {PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago) if needsCalc else 0)} ]" if needsCalc else ""
    reportTitle = f"{userPassedArgs.pipedtitle}|" if userPassedArgs is not None and userPassedArgs.pipedtitle is not None else ""
    runOptionName = PKScanRunner.getFormattedChoices(userPassedArgs,selectedChoice)
    if ((":0:" in runOptionName or "_0_" in runOptionName) and userPassedArgs.progressstatus is not None) or userPassedArgs.progressstatus is not None:
        runOptionName = userPassedArgs.progressstatus.split("=>")[0].split("  [+] ")[1].strip()
    reportTitle = f"{runOptionName} | {reportTitle}" if runOptionName is not None else reportTitle
    if len(runOptionName) >= 5:
        PKAnalyticsService().send_event(runOptionName)
    OutputControls().printOutput(
        colorText.FAIL
        + f"  [+] You chose: {reportTitle} "
        + menuChoiceHierarchy
        + (f" (Piped Scan Mode) [{userPassedArgs.pipedmenus}] {pastDate}" if (userPassedArgs is not None and userPassedArgs.pipedmenus is not None) else "")
        + colorText.END
    )
    default_logger().info(menuChoiceHierarchy)
    return menuChoiceHierarchy
def saveScreenResultsEncoded(encodedText:None):
    import uuid
    uuidFileName = str(uuid.uuid4())
    os.makedirs(os.path.dirname(os.path.join(Archiver.get_user_outputs_dir(),f"DeleteThis{os.sep}")), exist_ok=True)
    toBeDeletedFolder = os.path.join(Archiver.get_user_outputs_dir(),"DeleteThis")
    fileName = os.path.join(toBeDeletedFolder, uuidFileName)
    try:
        with open(fileName, 'w', encoding="utf-8") as f:
            f.write(encodedText)
    except: # pragma: no cover
        pass
    return f'{uuidFileName}~{PKDateUtilities.currentDateTime().strftime("%Y-%m-%d %H:%M:%S.%f%z").replace(" ","~")}'

def readScreenResultsDecoded(fileName=None):
    pass

def findPipedScannerOptionFromStdScanOptions(df_scr, df_sr,menuOption="X"):
    if menuOption not in ["F"] or "ScanOption" not in df_sr.columns:
       return df_scr, df_sr
def printNotifySaveScreenedResults(
    screenResults, saveResults, selectedChoice, menuChoiceHierarchy, testing, user=None,executeOption=None,menuOption=None
):
    global scanCycleRunning,userPassedArgs, elapsed_time, saved_screen_results, resultsContentsEncoded
    diff_from_prev_scan = None
    onlyInCurrent_df = None
    common_df = None
    addedList = []
    printableColumns = []
    if userPassedArgs.monitor is not None:
        return
    screenResults, saveResults = findPipedScannerOptionFromStdScanOptions(screenResults, saveResults,menuOption)
    MAX_ALLOWED = (configManager.maxdisplayresults if userPassedArgs.maxdisplayresults is None else (int(userPassedArgs.maxdisplayresults) if not testing else 1))
    tabulated_backtest_summary = ""
    tabulated_backtest_detail = ""
    recordDate = PKDateUtilities.tradingDate().strftime('%Y-%m-%d') if (userPassedArgs.backtestdaysago is None) else (PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago)))
    if user is None and userPassedArgs.user is not None:
        user = userPassedArgs.user
    ConsoleUtility.PKConsoleTools.clearScreen(forceTop=True)
    if screenResults is not None and len(screenResults) > 0 and menuOption not in ["F"]:
        screenResults = screenResults[~screenResults.index.duplicated(keep='first')]
        saveResults = saveResults[~saveResults.index.duplicated(keep='first')]
        if "Stock" in screenResults.columns:
            screenResults.drop_duplicates(keep="first", inplace=True)
        if "Stock" in saveResults.columns:
            saveResults.drop_duplicates(keep="first", inplace=True)
    runOptionName = PKScanRunner.getFormattedChoices(userPassedArgs,selectedChoice)
    if ((":0:" in runOptionName or "_0_" in runOptionName) and userPassedArgs.progressstatus is not None) or userPassedArgs.progressstatus is not None:
        runOptionName = userPassedArgs.progressstatus.split("=>")[0].split("  [+] ")[1].strip()
    indexName = ""
    if runOptionName.startswith("P"):
        indexName = f" for {INDICES_MAP[runOptionName.split('_')[-1]]}" if runOptionName is not None and len(runOptionName.split('_')) >= 4 and str(runOptionName.split('_')[-1]).isnumeric() and int(str(runOptionName.split('_')[-1])) <= int(list(INDICES_MAP.keys())[-2]) else ""
    userPassedArgs.pipedtitle = f"{userPassedArgs.pipedtitle}{indexName}" if userPassedArgs.pipedtitle is not None else ""
    reportTitle = f"{userPassedArgs.pipedtitle}|" if userPassedArgs is not None and userPassedArgs.pipedtitle is not None else ""
    reportTitle = f"{runOptionName} | {reportTitle}" if runOptionName is not None else reportTitle
    OutputControls().printOutput(
        colorText.FAIL
        + f"  [+] You chose: {reportTitle}{menuChoiceHierarchy}[{len(screenResults) if screenResults is not None and not screenResults.empty else 0}]"
        + (f" (Piped Scan Mode) [{userPassedArgs.pipedmenus}]" if (userPassedArgs is not None and userPassedArgs.pipedmenus is not None) else "")
        + colorText.END
        , enableMultipleLineOutput=True
    )
    pngName = f'PKS_{"IA_" if userPassedArgs is not None and userPassedArgs.runintradayanalysis else ""}{runOptionName}_{PKDateUtilities.currentDateTime().strftime("%d-%m-%y_%H.%M.%S")}'
    pngExtension = ".png"
    eligible = is_token_telegram_configured()
    targetDateG10k = prepareGrowthOf10kResults(saveResults, selectedChoice, menuChoiceHierarchy, testing, user, pngName, pngExtension, eligible)
    if saveResults is not None and "Date" in saveResults.columns and len(saveResults) > 0:
        recordDate = saveResults["Date"].iloc[0].replace("/","-")
    summaryReturns = removedUnusedColumns(screenResults, saveResults, ["Date","Breakout","Resistance"],userArgs=userPassedArgs)
    tabulated_results = ""
    console_results = ""
    if screenResults is not None and len(screenResults) > 0:
        try:
            screenResults = screenResults.loc[:,(screenResults!='-').any(axis=0)]
            saveResults = saveResults.loc[:,(saveResults!='-').any(axis=0)]
        except ValueError:
            pass
        tabulated_results = colorText.miniTabulator().tabulate(
            screenResults, headers="keys", tablefmt=colorText.No_Pad_GridFormat,
            maxcolwidths=Utility.tools.getMaxColumnWidths(screenResults)
        ).encode("utf-8").decode(STD_ENCODING)
        copyScreenResults = screenResults.copy()
        hiddenColumns = configManager.alwaysHiddenDisplayColumns.split(",")
        try:
            if userPassedArgs.runintradayanalysis or ("VCP" in menuChoiceHierarchy) or ("Patterns" in menuChoiceHierarchy) or ("Reversal" in menuChoiceHierarchy):
                hiddenColumns.remove("Pattern")
            if executeOption in [33]:
                hiddenColumns.remove("52Wk-L")
            if executeOption in [30,5] or "RSI" in menuChoiceHierarchy:
                hiddenColumns.remove("RSI")
                hiddenColumns.remove("CCI")
        except:
            pass
        for col in screenResults.columns:
            if col in hiddenColumns:
                copyScreenResults.drop(col, axis=1, inplace=True, errors="ignore")
        saved_screen_results = screenResults
        try:
            console_results = colorText.miniTabulator().tabulate(
                                    copyScreenResults, headers="keys", tablefmt=colorText.No_Pad_GridFormat,
                                    maxcolwidths=Utility.tools.getMaxColumnWidths(copyScreenResults)
                                ).encode("utf-8").decode(STD_ENCODING)
            console_results = console_results
            printableColumns = copyScreenResults.columns
        except:
            console_results = tabulated_results
            printableColumns = screenResults.columns
        resultsContentsEncoded = saveScreenResultsEncoded(encodedText=console_results)
    if userPassedArgs.stocklist is None:
        OutputControls().printOutput(f"{console_results}\n", enableMultipleLineOutput=True)
    criteria_dateTime = None
    _, reportNameInsights = getBacktestReportFilename(
        sortKey="Date", optionalName="Insights"
    )
    strategy_df = PortfolioXRay.bestStrategiesFromSummaryForReport(reportNameInsights,includeLargestDatasets=True)
    addendumLabel = (
        "  [+] Strategies that have best results in the past for this scan option (calculated with 1 stock each with matching strategy in the result):"
    )
    tabulated_strategy = ""
    if strategy_df is not None and len(strategy_df) > 0:
        tabulated_strategy = colorText.miniTabulator().tabulate(
            strategy_df,
            headers="keys",
            tablefmt=colorText.No_Pad_GridFormat,
            showindex=False,
            maxcolwidths=Utility.tools.getMaxColumnWidths(strategy_df)
        ).encode("utf-8").decode(STD_ENCODING)
        OutputControls().printOutput(addendumLabel)
        OutputControls().printOutput(tabulated_strategy)
    if screenResults is not None and len(screenResults) >= 1:
        choiceSegments = menuChoiceHierarchy.split(">")
        choiceSegments = f"{choiceSegments[-2]} > {choiceSegments[-1]}" if len(choiceSegments)>=4 else f"{choiceSegments[-1]}"
        pipedTitle = f"{userPassedArgs.pipedtitle}|" if userPassedArgs.pipedtitle is not None else ""
        pipedTitle = f'| Piped Results: {pipedTitle}{choiceSegments}[{len(saveResults)}]' if len(pipedTitle) > 0 else ""
        pipedTitle = pipedTitle.replace("[","<b>[").replace("]","]</b>")
        title = f'<b>{reportTitle}{choiceSegments}</b>{"" if selectedChoice["0"] != "G" else " for Date:"+ targetDateG10k}'
        if (
            ("RUNNER" in os.environ.keys() and os.environ["RUNNER"] != "LOCAL_RUN_SCANNER")
            or "PKDevTools_Default_Log_Level" in os.environ.keys()
        ):
            if eligible:
                screenResultsTrimmed = screenResults.copy()
                saveResultsTrimmed = saveResults.copy()
                warn_text = (
                    f" but showing only {MAX_ALLOWED}. "
                    if (len(saveResults) > MAX_ALLOWED)
                    else ""
                )
                caption = f"{title}"
                elapsed_text = f"<i>({len(saveResults)}{'+' if (len(saveResults) > MAX_ALLOWED) else ''} stocks found in {str(int(elapsed_time))} sec. Queue Wait Time:{int(PKDateUtilities.currentDateTimestamp()-userPassedArgs.triggertimestamp-int(elapsed_time))}s){warn_text}</i>"
                backtestExtension = "_backtest.png"
                if len(screenResultsTrimmed) > MAX_ALLOWED:
                    screenResultsTrimmed = screenResultsTrimmed.head(MAX_ALLOWED)
                    saveResultsTrimmed = saveResultsTrimmed.head(MAX_ALLOWED)
                    if saveResultsTrimmed is not None and len(saveResultsTrimmed) > 0:
                        tabulated_results = colorText.miniTabulator().tabulate(
                            screenResultsTrimmed,
                            headers="keys",
                            tablefmt=colorText.No_Pad_GridFormat,
                            maxcolwidths=Utility.tools.getMaxColumnWidths(screenResultsTrimmed)
                        ).encode("utf-8").decode(STD_ENCODING)
                markdown_results = ""
                if saveResultsTrimmed is not None and len(saveResultsTrimmed) > 0:
                    markdown_results = colorText.miniTabulator().tabulate(
                        saveResultsTrimmed,
                        headers="keys",
                        tablefmt=colorText.No_Pad_GridFormat,
                        maxcolwidths=Utility.tools.getMaxColumnWidths(saveResultsTrimmed)
                    ).encode("utf-8").decode(STD_ENCODING)
                    try:
                        if "EoDDiff" in saveResultsTrimmed.columns:
                            caption = f"<b>Intraday Analysis</b>:{caption}"
                            caption_df = saveResultsTrimmed[['LTP','DayHighDiff','EoDDiff']].tail(configManager.telegramSampleNumberRows)
                            for col in caption_df.columns:
                                caption_df.loc[:, col] = caption_df.loc[:, col].apply(
                                    lambda x: str(int(round(float(x),0))) if "%" not in str(x) else str(x)
                                )
                            with pd.option_context('mode.chained_assignment', None):
                                caption_df.rename(columns={"DayHighDiff": "Hgh","EoDDiff":"EoD"}, inplace=True)
                        else:
                            caption_df = saveResultsTrimmed[['LTP','%Chng','Volume']].head(configManager.telegramSampleNumberRows)
                            caption_df.loc[:, "LTP"] = caption_df.loc[:, "LTP"].apply(
                                lambda x: str(int(round(float(x),0)))
                            )
                            caption_df.loc[:, "%Chng"] = caption_df.loc[:, "%Chng"].apply(
                                lambda x: f'{int(round(float(x.split(" ")[0].replace("%","")),0))}%'
                            )
                            caption_df.loc[:, "Volume"] = caption_df.loc[:, "Volume"].apply(
                                lambda x: f'{int(round(float(x.replace("x","")),0))}x' if (len(x.replace("x","").strip()) > 0 and not pd.isna(float(x.replace("x","")))) else ''
                            )
                            caption_df.rename(columns={"%Chng": "Ch%","Volume":"Vol"}, inplace=True)
                    except:
                        cols = [list(saveResultsTrimmed.columns)[0]]
                        cols.extend(list(saveResultsTrimmed.columns[5:]))
                        caption_df = saveResultsTrimmed[cols].head(2)
                    with pd.option_context('mode.chained_assignment', None):
                        for col in caption_df.columns:
                            caption_df[col] = caption_df[col].astype(str)
                    caption_results = colorText.miniTabulator().tabulate(
                        caption_df,
                        headers="keys",
                        tablefmt=colorText.No_Pad_GridFormat,
                        maxcolwidths=[None,None,4,3]
                    ).encode("utf-8").decode(STD_ENCODING).replace("-K-----S-----C-----R","-K-----S----C---R").replace("%  ","% ").replace("=K=====S=====C=====R","=K=====S====C===R").replace("Vol  |","Vol|").replace("Hgh  |","Hgh|").replace("EoD  |","EoD|").replace("x  ","x")
                    caption_results = ImageUtility.PKImageTools.removeAllColorStyles(caption_results.replace("-E-----N-----E-----R","-E-----N----E---R").replace("=E=====N=====E=====R","=E=====N====E===R"))
                    suggestion_text = "Try @nse_pkscreener_bot for more scans! <i><b><u>You agree that you have read</u></b>:https://pkjmesra.github.io/PKScreener/Disclaimer.txt</i> <b>and accept TOS</b>: https://pkjmesra.github.io/PKScreener/tos.txt <b>STOP using and exit from channel/group, if you do not</b>"
                    finalCaption = f"{caption}.Feel free to share on social media.Open attached image for more. Samples:<pre>{caption_results}</pre>{elapsed_text} {suggestion_text}"
                if not testing:
                    if PKDateUtilities.isTradingTime() and not PKDateUtilities.isTodayHoliday()[0]:
                        kite_file_path, kite_caption = sendKiteBasketOrderReviewDetails(saveResultsTrimmed,runOptionName,caption,user)
                    else:
                        kite_file_path, kite_caption = "Dummy.html", "Dummy"
                    sendQuickScanResult(
                        f"{reportTitle}{menuChoiceHierarchy}",
                        user,
                        tabulated_results,
                        markdown_results,
                        finalCaption,
                        pngName,
                        pngExtension,
                        addendum=tabulated_strategy,
                        addendumLabel=addendumLabel,
                    )
                    png_filepath = pngName+pngExtension
                    if not userPassedArgs.runintradayanalysis or (userPassedArgs.runintradayanalysis and "Intraday Analysis" in finalCaption):
                        media_group_dict["ATTACHMENTS"] = [{"FILEPATH":kite_file_path,"CAPTION":kite_caption.replace('&','n')},
                                                        {"FILEPATH":png_filepath,"CAPTION":finalCaption.replace('&','n')}]
                        media_group_dict["CAPTION"] = caption
                    if user is not None:
                        (
                            tabulated_backtest_summary,
                            tabulated_backtest_detail,
                        ) = tabulateBacktestResults(
                            saveResultsTrimmed, maxAllowed=MAX_ALLOWED, force=True
                        )
                        try:
                            if tabulated_backtest_summary is not None:
                                ImageUtility.PKImageTools.tableToImage(
                                    "",
                                    "",
                                    pngName + backtestExtension,
                                    menuChoiceHierarchy,
                                    backtestSummary=tabulated_backtest_summary,
                                    backtestDetail=tabulated_backtest_detail,
                                )
                                caption = f"Backtest data for stocks listed in <b>{title}</b> scan results. See more past backtest data at https://pkjmesra.github.io/PKScreener/BacktestReports.html"
                                sendMessageToTelegramChannel(
                                    message=None,
                                    document_filePath=pngName + backtestExtension,
                                    caption=caption,
                                    user=user,
                                )
                                os.remove(pngName + backtestExtension)
                        except Exception as e:
                            default_logger().debug(e, exc_info=True)
                            pass
            else:
                tabulateBacktestResults(saveResults)
        else:
            tabulateBacktestResults(saveResults)
            needsCalc = userPassedArgs is not None and userPassedArgs.backtestdaysago is not None
            pastDate = PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago) if needsCalc else 0)
            pastDate = pastDate if criteria_dateTime is None else criteria_dateTime
            OutputControls().printOutput(
                colorText.GREEN
                + f"  [+] Found {len(screenResults) if screenResults is not None else 0} {'Scan Options' if menuOption in 'F' else 'Stocks'} in {str('{:.2f}'.format(elapsed_time))} sec for {pastDate}. Showing only {'Scan Options' if menuOption in 'F' else 'stocks'} that met the filter criteria in the filters section of user configuration{(' with portfolio returns:' + summaryReturns) if (len(summaryReturns) > 0) else ''}"
                + colorText.END
            )
    elif user is not None and not str(user).startswith("-"):
        sendMessageToTelegramChannel(
            message=f"No scan results found for {menuChoiceHierarchy}", user=user
        )
    if not testing:
        runOptionName = PKScanRunner.getFormattedChoices(userPassedArgs,selectedChoice)
        if ((":0:" in runOptionName or "_0_" in runOptionName) and userPassedArgs.progressstatus is not None) or userPassedArgs.progressstatus is not None:
            runOptionName = userPassedArgs.progressstatus.split("=>")[0].split("  [+] ")[1].strip()
        ConsoleUtility.PKConsoleTools.setLastScreenedResults(screenResults, saveResults, f"{runOptionName}_{recordDate if recordDate is not None else ''}")
    scanCycleRunning = False

def sendKiteBasketOrderReviewDetails(saveResultsTrimmed,runOptionName,caption,user):
    pass

@Halo(text='', spinner='dots')
def prepareGrowthOf10kResults(saveResults, selectedChoice, menuChoiceHierarchy, testing, user, pngName, pngExtension, eligible):
    targetDateG10k = None
    if selectedChoice["0"] == "G" or \
        (userPassedArgs.backtestdaysago is not None and 
         int(userPassedArgs.backtestdaysago) > 0 and 
         "RUNNER" not in os.environ.keys() and
         configManager.enablePortfolioCalculations):
        if saveResults is not None and len(saveResults) > 0:
            df = PortfolioXRay.performXRay(saveResults, userPassedArgs,None, None)
            targetDateG10k = saveResults["Date"].iloc[0]
            if df is not None and len(df) > 0:
                titleLabelG10k = f"For {userPassedArgs.backtestdaysago}-Period(s) from {targetDateG10k}, portfolio calculations in terms of Growth of 10k:"
                g10kStyledTable = colorText.miniTabulator().tabulate(
                    df,
                    headers="keys",
                    tablefmt=colorText.No_Pad_GridFormat,
                    showindex=False,
                    maxcolwidths=Utility.tools.getMaxColumnWidths(df)
                ).encode("utf-8").decode(STD_ENCODING)
                # Show only if the configuration dicttates showing strategy data
                if configManager.showPastStrategyData:
                    OutputControls().printOutput(f"\n\n{titleLabelG10k}\n")
                    OutputControls().printOutput(g10kStyledTable)
                g10kUnStyledTable = ImageUtility.PKImageTools.removeAllColorStyles(g10kStyledTable)
                if not testing and eligible:
                    sendQuickScanResult(
                        menuChoiceHierarchy,
                        user,
                        g10kStyledTable,
                        g10kUnStyledTable,
                        titleLabelG10k,
                        pngName,
                        pngExtension,
                        forceSend=True
                    )
        elif user is not None and eligible and not str(user).startswith("-"):
            sendMessageToTelegramChannel(
                message=f"No scan results found for {menuChoiceHierarchy}", user=user
            )
            
    return targetDateG10k


def removedUnusedColumns(screenResults, saveResults, dropAdditionalColumns=[], userArgs=None):
    periods = configManager.periodsRange
    if userArgs is not None and userArgs.backtestdaysago is not None and int(userArgs.backtestdaysago) < 22:
        dropAdditionalColumns.append("22-Pd")
    summaryReturns = "" #("w.r.t. " + saveResults["Date"].iloc[0]) if "Date" in saveResults.columns else ""
    for period in periods:
        if saveResults is not None:
           
            with pd.option_context('mode.chained_assignment', None):
                saveResults.drop(f"LTP{period}", axis=1, inplace=True, errors="ignore")
                saveResults.drop(f"Growth{period}", axis=1, inplace=True, errors="ignore")
            
            if len(dropAdditionalColumns) > 0:
                for col in dropAdditionalColumns:
                    if col in saveResults.columns:
                        saveResults.drop(col, axis=1, inplace=True, errors="ignore")
        if screenResults is not None:
            with pd.option_context('mode.chained_assignment', None):
                screenResults.drop(f"LTP{period}", axis=1, inplace=True, errors="ignore")
                screenResults.drop(f"Growth{period}", axis=1, inplace=True, errors="ignore")
                if len(dropAdditionalColumns) > 0:
                    for col in dropAdditionalColumns:
                        if col in screenResults.columns:
                            screenResults.drop(col, axis=1, inplace=True, errors="ignore")
    return summaryReturns


def tabulateBacktestResults(saveResults, maxAllowed=0, force=False):
    if "PKDevTools_Default_Log_Level" not in os.environ.keys():
        if ("RUNNER" not in os.environ.keys()) or ("RUNNER" in os.environ.keys() and not force):
            return None, None
    if not configManager.showPastStrategyData:
        return None, None
    tabulated_backtest_summary = ""
    tabulated_backtest_detail = ""
    summarydf, detaildf = getSummaryCorrectnessOfStrategy(saveResults)
    if summarydf is not None and len(summarydf) > 0:
        tabulated_backtest_summary = colorText.miniTabulator().tabulate(
            summarydf,
            headers="keys",
            tablefmt=colorText.No_Pad_GridFormat,
            showindex=False,
            maxcolwidths=Utility.tools.getMaxColumnWidths(summarydf)
        ).encode("utf-8").decode(STD_ENCODING)
    if detaildf is not None and len(detaildf) > 0:
        if maxAllowed != 0 and len(detaildf) > 2 * maxAllowed:
            detaildf = detaildf.head(2 * maxAllowed)
        tabulated_backtest_detail = colorText.miniTabulator().tabulate(
            detaildf,
            headers="keys",
            tablefmt=colorText.No_Pad_GridFormat,
            showindex=False,
            maxcolwidths=Utility.tools.getMaxColumnWidths(detaildf)
        ).encode("utf-8").decode(STD_ENCODING)
    if tabulated_backtest_summary != "":
        OutputControls().printOutput(
            colorText.FAIL
            + "\n  [+] For chosen scan, summary of correctness from past: [Example, 70% of (100) under 1-Pd, means out of 100 stocks that were in the scan result in the past, 70% of them gained next day.)"
            + colorText.END
        )
        OutputControls().printOutput(tabulated_backtest_summary)
    if tabulated_backtest_detail != "":
        OutputControls().printOutput(
            colorText.FAIL
            + "\n  [+] 1 to 30 period gain/loss % on respective date for matching stocks from earlier predictions:[Example, 5% under 1-Pd, means the stock price actually gained 5% the next day from given date.]"
            + colorText.END
        )
        OutputControls().printOutput(tabulated_backtest_detail)
    return tabulated_backtest_summary, tabulated_backtest_detail


def sendQuickScanResult(
    menuChoiceHierarchy,
    user,
    tabulated_results,
    markdown_results,
    caption,
    pngName,
    pngExtension,
    addendum=None,
    addendumLabel=None,
    backtestSummary="",
    backtestDetail="",
    summaryLabel = None,
    detailLabel = None,
    legendPrefixText = "",
    forceSend=False
):
    if "PKDevTools_Default_Log_Level" not in os.environ.keys():
        if (("RUNNER" not in os.environ.keys()) or ("RUNNER" in os.environ.keys() and os.environ["RUNNER"] == "LOCAL_RUN_SCANNER")):
            return
    try:
        if not is_token_telegram_configured():
            return
        ImageUtility.PKImageTools.tableToImage(
            markdown_results,
            tabulated_results,
            pngName + pngExtension,
            menuChoiceHierarchy,
            backtestSummary=backtestSummary,
            backtestDetail=backtestDetail,
            addendum=addendum,
            addendumLabel=addendumLabel,
            summaryLabel = summaryLabel,
            detailLabel = detailLabel,
            legendPrefixText = legendPrefixText
        )
        if forceSend:
            sendMessageToTelegramChannel(
                message=None,
                document_filePath=pngName + pngExtension,
                caption=caption,
                user=user,
            )
            os.remove(pngName + pngExtension)
    except Exception as e:  # pragma: no cover
        default_logger().debug(e, exc_info=True)
        pass


def reformatTable(summaryText, headerDict, colored_text, sorting=True):
    pass


def removeUnknowns(screenResults, saveResults):
    pass



def runScanners(
    menuOption,
    items,
    tasks_queue,
    results_queue,
    numStocks,
    backtestPeriod,
    iterations,
    consumers,
    screenResults,
    saveResults,
    backtest_df,
    testing=False,
):
    global scanCycleRunning,selectedChoice, userPassedArgs, elapsed_time, start_time,userPassedArgs,criteria_dateTime
    result = None
    backtest_df = None
    reviewDate = getReviewDate(userPassedArgs) if criteria_dateTime is None else criteria_dateTime
    max_allowed = getMaxAllowedResultsCount(iterations, testing)
    try:
        originalNumberOfStocks = numStocks
        iterations, numStocksPerIteration = getIterationsAndStockCounts(numStocks, iterations)
        OutputControls().printOutput(
            colorText.GREEN
            + f"  [+] For {reviewDate}, total {'Scanners' if menuOption in ['F'] else 'Stocks'} under review: {numStocks} over {iterations} iterations..."
            + colorText.END
        )
        if not userPassedArgs.download:
            OutputControls().printOutput(colorText.WARN
                + f"  [+] Starting {'Stock' if menuOption not in ['C'] else 'Intraday'} {'Screening' if menuOption=='X' else ('Analysis' if menuOption == 'C' else 'Look-up' if menuOption in ['F'] else 'Backtesting.')}. Press Ctrl+C to stop!"
                + colorText.END
            )
            if userPassedArgs.progressstatus is not None:
                OutputControls().printOutput(f"{colorText.GREEN}{userPassedArgs.progressstatus}{colorText.END}")
        else:
            OutputControls().printOutput(
                colorText.FAIL
                + f"  [+] Download ONLY mode (OHLCV for period:{configManager.period}, candle-duration:{configManager.duration} )! Stocks will not be screened!"
                + colorText.END
            )
        bar, spinner = Utility.tools.getProgressbarStyle()
        # OutputControls().moveCursorUpLines(1)
        with alive_bar(numStocks, bar=bar, spinner=spinner) as progressbar:
            lstscreen = []
            lstsave = []
            result = None
            backtest_df = None
            start_time = time.time() if not scanCycleRunning else start_time
            scanCycleRunning = True
            def processResultsCallback(resultItem, processedCount,result_df, *otherArgs):
                global userPassedArgs
                (menuOption, backtestPeriod, result, lstscreen, lstsave) = otherArgs
                numStocks = processedCount
                result = resultItem
                backtest_df = processResults(menuOption, backtestPeriod, result, lstscreen, lstsave, result_df)
                progressbar()
                progressbar.text(
                    colorText.GREEN
                    + f"{'Remaining' if userPassedArgs.download else ('Found' if menuOption in ['X','F'] else 'Analysed')} {len(lstscreen) if not userPassedArgs.download else processedCount} {'Stocks' if menuOption in ['X'] else 'Records'}"
                    + colorText.END
                )
                if result is not None:
                    if not userPassedArgs.monitor and len(lstscreen) > 0 and userPassedArgs is not None and userPassedArgs.options.split(":")[2] in ["29"]:
                        scr_df = pd.DataFrame(lstscreen)
                        existingColumns = ["Stock","%Chng","LTP","Volume"]
                        newColumns = ["BidQty","AskQty","LwrCP","UprCP","VWAP","DayVola","Del(%)"]
                        existingColumns.extend(newColumns)
                        scr_df = scr_df[existingColumns]
                        scr_df.sort_values(by=["Volume","BidQty"], ascending=False, inplace=True)
                        tabulated_results = colorText.miniTabulator().tb.tabulate(
                                scr_df,
                                headers="keys",
                                showindex=False,
                                tablefmt=colorText.No_Pad_GridFormat,
                                maxcolwidths=Utility.tools.getMaxColumnWidths(scr_df)
                            )
                        tableLength = 2*len(lstscreen)+5
                        OutputControls().printOutput('\n'+tabulated_results)
                        
                        OutputControls().moveCursorUpLines(tableLength)
                if keyboardInterruptEventFired:
                    return False, backtest_df
                return not ((testing and len(lstscreen) >= 1) or len(lstscreen) >= max_allowed), backtest_df
            otherArgs = (menuOption, backtestPeriod, result, lstscreen, lstsave)
            backtest_df, result =PKScanRunner.runScan(userPassedArgs,testing,numStocks,iterations,items,numStocksPerIteration,tasks_queue,results_queue,originalNumberOfStocks,backtest_df,*otherArgs,resultsReceivedCb=processResultsCallback)

  
        OutputControls().moveCursorUpLines(3 if OutputControls().enableMultipleLineOutput else 1)
        elapsed_time = time.time() - start_time
        if menuOption in ["X", "G", "C", "F"]:
            # create extension
            screenResults = pd.DataFrame(lstscreen)
            saveResults = pd.DataFrame(lstsave)

    except KeyboardInterrupt: # pragma: no cover
        try:
            global keyboardInterruptEventFired
            keyboardInterruptEvent.set()
            keyboardInterruptEventFired = True
            OutputControls().printOutput(
                colorText.FAIL
                + "\n  [+] Terminating Script, Please wait..."
                + colorText.END
            )
            PKScanRunner.terminateAllWorkers(userPassedArgs=userPassedArgs,consumers=consumers, tasks_queue=tasks_queue,testing=testing)
            logging.shutdown()
        except KeyboardInterrupt: # pragma: no cover
            pass
    except Exception as e: # pragma: no cover
        default_logger().debug(e, exc_info=True)
        OutputControls().printOutput(
            colorText.FAIL
            + f"\nException:\n{e}\n  [+] Terminating Script, Please wait..."
            + colorText.END
        )
        PKScanRunner.terminateAllWorkers(userPassedArgs=userPassedArgs,consumers=consumers, tasks_queue=tasks_queue,testing=testing)
        logging.shutdown()

    if result is not None and len(result) >=1 and criteria_dateTime is None:
        if userPassedArgs is not None and userPassedArgs.backtestdaysago is not None:
            criteria_dateTime = result[2].copy().index[-1-int(userPassedArgs.backtestdaysago)]
        else:
            criteria_dateTime = result[2].copy().index[-1] if userPassedArgs.slicewindow is None else datetime.strptime(userPassedArgs.slicewindow.replace("'",""),"%Y-%m-%d %H:%M:%S.%f%z")
        localtz = datetime.now(UTC).astimezone().tzinfo
        exchangeTz = PKDateUtilities.currentDateTime().astimezone().tzinfo
        if localtz != exchangeTz:
            criteria_dateTime = PKDateUtilities.utc_to_ist(criteria_dateTime,localTz=localtz)
    if result is not None and len(result) >=1 and "Date" not in saveResults.columns:
        temp_df = result[2].copy()
        temp_df.reset_index(inplace=True)
        temp_df = temp_df.tail(1)
        temp_df.rename(columns={"index": "Date"}, inplace=True)
        targetDate = (
            temp_df["Date"].iloc[0]
            if "Date" in temp_df.columns
            else str(temp_df.iloc[:, 0][0])
        )
        saveResults["Date"] = str(targetDate).split(" ")[0]
    return screenResults, saveResults, backtest_df

        
def processResults(menuOption, backtestPeriod, result, lstscreen, lstsave, backtest_df):
    if result is not None:
        lstscreen.append(result[0])
        lstsave.append(result[1])
        sampleDays = result[4]
        if menuOption == "B":
            backtest_df = updateBacktestResults(
                            backtestPeriod,
                            start_time,
                            result,
                            sampleDays,
                            backtest_df,
                        )
            
    return backtest_df

def getReviewDate(userPassedArgs=None):
    reviewDate = PKDateUtilities.tradingDate().strftime('%Y-%m-%d')
    if userPassedArgs is not None and userPassedArgs.backtestdaysago is not None:
        reviewDate = PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago))
    return reviewDate

def getMaxAllowedResultsCount(iterations, testing):
    return iterations * (configManager.maxdisplayresults if userPassedArgs.maxdisplayresults is None else int(userPassedArgs.maxdisplayresults)) if not testing else 1

def getIterationsAndStockCounts(numStocks, iterations):
    if numStocks <= 2500:
        return 1,numStocks
    originalIterations = iterations
        
    idealNumStocksMaxPerIteration = 100
    iterations = int(numStocks*iterations/idealNumStocksMaxPerIteration) + 1
    numStocksPerIteration = int(numStocks/int(iterations))
    if numStocksPerIteration < 10:
        numStocksPerIteration = numStocks if (iterations == 1 or numStocks<= iterations) else int(numStocks/int(iterations))
        iterations = originalIterations
    if numStocksPerIteration > 500:
        numStocksPerIteration = 500
        iterations = int(numStocks/numStocksPerIteration) + 1
    return iterations,numStocksPerIteration


def updateBacktestResults(
    backtestPeriod, start_time, result, sampleDays, backtest_df
):
    pass
    
    


def saveDownloadedData(downloadOnly, testing, stockDictPrimary, configManager, loadCount):
    global userPassedArgs, keyboardInterruptEventFired, download_trials
    argsIntraday = userPassedArgs is not None and userPassedArgs.intraday is not None
    intradayConfig = configManager.isIntradayConfig()
    intraday = intradayConfig or argsIntraday
    if not keyboardInterruptEventFired and (downloadOnly or (
        configManager.cacheEnabled and not PKDateUtilities.isTradingTime() and not testing
    )):
        OutputControls().printOutput(
            colorText.GREEN
            + "  [+] Caching Stock Data for future use, Please Wait... "
            + colorText.END,
            end="",
        )
        AssetsManager.PKAssetsManager.saveStockData(stockDictPrimary, configManager, loadCount, intraday)
        if downloadOnly:
            cache_file = AssetsManager.PKAssetsManager.saveStockData(stockDictPrimary, configManager, loadCount, intraday, downloadOnly=downloadOnly)
            cacheFileSize = os.stat(cache_file).st_size if os.path.exists(cache_file) else 0
            if cacheFileSize < 1024*1024*40:
                try:
                    from PKDevTools.classes import Archiver
                    log_file_path = os.path.join(Archiver.get_user_data_dir(), "pkscreener-logs.txt")
                    message=f"{cache_file} has size: {cacheFileSize}! Something is wrong!"
                    if os.path.exists(log_file_path):
                        sendMessageToTelegramChannel(caption=message,document_filePath=log_file_path, user=DEV_CHANNEL_ID)
                    else:
                        sendMessageToTelegramChannel(message=message,user=DEV_CHANNEL_ID)
                except: # pragma: no cover
                    pass
                # Let's try again with logging
                if "PKDevTools_Default_Log_Level" not in os.environ.keys():
                    launcher = f'"{sys.argv[0]}"' if " " in sys.argv[0] else sys.argv[0]
                    launcher = f"python3.12 {launcher}" if (launcher.endswith(".py\"") or launcher.endswith(".py")) else launcher
                    os.system(f"{launcher} -a Y -e -l -d {'-i 1m' if configManager.isIntradayConfig() else ''}")
                else:
                    del os.environ['PKDevTools_Default_Log_Level']
                    PKAnalyticsService().send_event("app_exit")
                    sys.exit(0)
    else:
        OutputControls().printOutput(colorText.GREEN + "  [+] Skipped Saving!" + colorText.END)


def saveNotifyResultsFile(screenResults, saveResults, defaultAnswer, menuChoiceHierarchy, user=None):
    global userPassedArgs, elapsed_time, selectedChoice, media_group_dict, criteria_dateTime
    
    if user is None and userPassedArgs.user is not None:
        user = userPassedArgs.user
    
    if ">|" in userPassedArgs.options and not configManager.alwaysExportToExcel:
        return
    
    caption = f'<b>{menuChoiceHierarchy.split(">")[-1]}</b>'
    
    if screenResults is not None and len(screenResults) >= 1:
        choices = PKScanRunner.getFormattedChoices(userPassedArgs, selectedChoice)
        if userPassedArgs.progressstatus is not None:
            choices = userPassedArgs.progressstatus.split("=>")[0].split("  [+] ")[1]
        choices = f'{choices.strip()}{"_IA" if userPassedArgs.runintradayanalysis else ""}'
        
        needsCalc = userPassedArgs.backtestdaysago is not None
        pastDate = PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago)) if needsCalc else None
        
        filename = PKAssetsManager.promptSaveResults(choices, saveResults, defaultAnswer=defaultAnswer, pastDate=pastDate, screenResults=screenResults)
        
        if filename is not None:
            if "ATTACHMENTS" not in media_group_dict:
                media_group_dict["ATTACHMENTS"] = []
            caption = media_group_dict.get("CAPTION", menuChoiceHierarchy)
            media_group_dict["ATTACHMENTS"].append({"FILEPATH": filename, "CAPTION": caption.replace('&', 'n')})

        OutputControls().printOutput(
            colorText.WARN + f"  [+] Notes:\n  [+] 1.Trend calculation is based on 'daysToLookBack'. See configuration.\n  [+] 2.Reduce the console font size to fit all columns on screen.\n  [+] Standard data columns were hidden: {configManager.alwaysHiddenDisplayColumns}. If you want, you can change this in pkscreener.ini" + colorText.END
        )
    
    if userPassedArgs.monitor is None:
        needsCalc = userPassedArgs.backtestdaysago is not None
        pastDate = PKDateUtilities.nthPastTradingDateStringFromFutureDate(int(userPassedArgs.backtestdaysago)) if criteria_dateTime is None else criteria_dateTime
        
        if userPassedArgs.triggertimestamp is None:
            userPassedArgs.triggertimestamp = int(PKDateUtilities.currentDateTimestamp())
        
        OutputControls().printOutput(
            colorText.GREEN + f"  [+] Screening Completed. Found {len(screenResults) if screenResults is not None else 0} results in {round(elapsed_time,2)} sec. for {colorText.END}{colorText.FAIL}{pastDate}{colorText.END}{colorText.GREEN}. Queue Wait Time:{int(PKDateUtilities.currentDateTimestamp()-userPassedArgs.triggertimestamp-round(elapsed_time,2))}s! Press Enter to Continue.." + colorText.END,
            enableMultipleLineOutput=True
        )
        
        if defaultAnswer is None:
            OutputControls().takeUserInput("Press <Enter> to continue...")

def sendGlobalMarketBarometer(userArgs=None):
    pass

def sendMessageToTelegramChannel(
    message=None, photo_filePath=None, document_filePath=None, caption=None, user=None, mediagroup=False
):
    pass
def handleAlertSubscriptions(user,message):
 
    pass
            
def sendTestStatus(screenResults, label, user=None):
    pass
def showBacktestResults(backtest_df:pd.DataFrame, sortKey="Stock", optionalName="backtest_result",choices=None):
    pass

def scanOutputDirectory(backtest=False):
    pass

def getBacktestReportFilename(sortKey="Stock", optionalName="backtest_result",choices=None):
    global userPassedArgs,selectedChoice
    if choices is None:
        choices = PKScanRunner.getFormattedChoices(userPassedArgs,selectedChoice).strip()
    filename = f"PKScreener_{choices.strip()}_{optionalName.strip()}_{sortKey.strip() if sortKey is not None else 'Default'}Sorted.html"
    return choices.strip(), filename.strip()

def showOptionErrorMessage():
    pass

def takeBacktestInputs(
    menuOption=None, indexOption=None, executeOption=None, backtestPeriod=0
):
    pass

def toggleUserConfig():
    configManager.toggleConfig(
        candleDuration="1d" if configManager.isIntradayConfig() else "1m"
    )
    OutputControls().printOutput(
        colorText.GREEN
        + "\nConfiguration toggled to duration: "
        + str(configManager.duration)
        + " and period: "
        + str(configManager.period)
        + colorText.END
    )
    input("\nPress <Enter> to Continue...\n")


def userReportName(userMenuOptions):
    pass

def cleanupLocalResults():
    pass
