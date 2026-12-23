#!/usr/bin/env python3
"""
pkscreener CLI Entry Point
"""

import warnings
warnings.simplefilter("ignore", UserWarning)

import argparse
import builtins
import logging
import json
import traceback
import datetime
import os
import csv
import re
import sys
import tempfile
import time
import multiprocessing
from time import sleep
from unittest.mock import patch

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Environment settings
os.environ["PYTHONWARNINGS"] = "ignore::UserWarning"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ["AUTOGRAPH_VERBOSITY"] = "0"

# Suppress TensorFlow logs
logging.getLogger("tensorflow").setLevel(logging.ERROR)

# Internal imports
from PKDevTools.classes import log as log_module
from PKDevTools.classes.ColorText import colorText
from PKDevTools.classes.log import default_logger
from PKDevTools.classes.PKDateUtilities import PKDateUtilities
from PKDevTools.classes.OutputControls import OutputControls
from PKDevTools.classes.FunctionTimeouts import ping

from pkscreener.Imports import Imports
from pkscreener.classes.MarketMonitor import MarketMonitor
import pkscreener.classes.ConfigManager as ConfigManager
from pkscreener.classes.PKAnalytics import PKAnalyticsService
from pkscreener.globals import (
    main, sendQuickScanResult, sendMessageToTelegramChannel,
    sendGlobalMarketBarometer, updateMenuChoiceHierarchy, isInterrupted,
    refreshStockData, closeWorkersAndExit, resetUserMenuChoiceOptions,
    menuChoiceHierarchy
)
from pkscreener.classes.MenuOptions import (
    menus, PREDEFINED_SCAN_MENU_TEXTS,
    PREDEFINED_PIPED_MENU_ANALYSIS_OPTIONS, PREDEFINED_SCAN_MENU_VALUES
)

# Global flags
printenabled = False
originalStdOut = None
original__stdout = None
LoggedIn = False
cron_runs = 0


def decorator(func):
    # Placeholder for decorator logic
    return func


def disableSysOut(input=True, disable=True):
    # Placeholder for output control
    pass


def csv_split(s):
    return s.split(',') if s else []


def re_split(s):
    return re.split(r'[,|]', s) if s else []


def get_debug_args():
    # Simulate debug args or return sys.argv
    try:
        if "pytest" in sys.modules:
            return []
    except:
        pass
    return sys.argv[1:]


def exitGracefully():
    closeWorkersAndExit()
    sys.exit(0)


def logFilePath():
    from PKDevTools.classes import Archiver
    return os.path.join(Archiver.get_user_data_dir(), "pkscreener.log")


def setupLogger(shouldLog=False, trace=False):
    if shouldLog:
        logging.basicConfig(
            filename=logFilePath(),
            level=logging.DEBUG,
            format="%(asctime)s - %(levelname)s - %(message)s"
        )


def warnAboutDependencies():
    if not Imports["talib"]:
        print(colorText("[!] TA-Lib not found. Some indicators may not work."))


def updateProgressStatus(args, monitorOptions=None):
    choices = ""
    if args.systemlaunched or monitorOptions is not None:
        optionsToUse = args.options if monitorOptions is None else monitorOptions
        choices = f"--systemlaunched -a y -e -o '{optionsToUse.replace('C:', 'X:').replace('D:', '')}'"
    return args, choices


def generateIntradayAnalysisReports(args):
    # Placeholder for intraday analysis
    pass


def saveSendFinalOutcomeDataframe(optionalFinalOutcome_df):
    # Placeholder
    pass


def checkIntradayComponent(args, monitorOption):
    # Placeholder
    return False


def updateConfigDurations(args):
    # Placeholder
    pass


def pipeResults(prevOutput, args):
    # Placeholder
    return False


def removeOldInstances():
    import glob
    pattern = "pkscreenercli*"
    for f in glob.glob(pattern, root_dir=os.getcwd(), recursive=True):
        try:
            os.remove(f)
        except:
            pass


def updateConfig(args):
    # Placeholder
    pass


@ping(interval=60, instance=PKAnalyticsService())
def pkscreenercli():
    global args
    args = None
    try:
        args = get_debug_args()
        if args is not None and not isinstance(args, list):
            args = [args]
        args = argParser.parse_known_args(args=args)[0]
    except Exception as e:
        args = argParser.parse_args()

    if args.testbuild:
        print("Running in test mode.")
        sys.exit(0)

    configManager = ConfigManager.tools()
    configManager.getConfig(ConfigManager.parser)

    if args.log or configManager.logsEnabled:
        setupLogger(shouldLog=True)

    if args.barometer:
        sendGlobalMarketBarometer()
        sys.exit(0)

    if args.bot:
        # Telegram bot mode
        pass

    if args.monitor:
        monitorOption = args.monitor
        checkIntradayComponent(args, monitorOption)

    if args.runintradayanalysis:
        generateIntradayAnalysisReports(args)
        sys.exit(0)

    if args.download:
        refreshStockData()
        sys.exit(0)

    updateConfig(args)
    updateConfigDurations(args)

    if args.options:
        args.options = args.options.replace("::", ":").replace("\"", "").replace("'", "")
        if args.options.upper().startswith("C") or "C:" in args.options.upper():
            args.options = args.options.replace("C:", "X:")

    if args.pipedmenus:
        # Handle piped menu logic
        pass

    try:
        results, plainResults = main(userArgs=args)
        if plainResults is not None and not plainResults.empty:
            print(plainResults.head())
    except Exception as e:
        traceback.print_exc()

    if args.exit:
        exitGracefully()


def runApplication():
    # Placeholder
    pass


def runLoopOnScheduleOrStdApplication(hasCronInterval):
    # Placeholder
    pass


def runApplicationForScreening():
    # Placeholder
    pass


def scheduleNextRun():
    # Placeholder
    pass


# Argument Parser
argParser = argparse.ArgumentParser()

argParser.add_argument("-a", "--answerdefault", help="Pass default answer to questions/choices in the application. Example Y, N", required=False)
argParser.add_argument("--backtestdaysago", help="Run scanner for -b days ago from today.", required=False)
argParser.add_argument("--barometer", action="store_true", help="Send global market barometer to telegram channel or a user", required=False)
argParser.add_argument("--bot", action="store_true", help="Run only in telegram bot mode", required=False)
argParser.add_argument("--botavailable", action="store_true", help="Enforce whether bot is going to be available or not.", required=False)
argParser.add_argument("-c", "--croninterval", help="Pass interval in seconds to wait before the program is run again with same parameters", required=False)
argParser.add_argument("-d", "--download", action="store_true", help="Only download Stock data in .pkl file (No analysis will be run)", required=False)
argParser.add_argument("-e", "--exit", action="store_true", help="Exit right after executing just once", required=False)
argParser.add_argument("--fname", help="file name with results contents", required=False)
argParser.add_argument("--forceBacktestsForZeroResultDays", help="Force run the backtests even for those days when we already have zero results saved in the repo", action=argparse.BooleanOptionalAction)
argParser.add_argument("-i", "--intraday", help="Use Intraday configurations and use the candlestick duration that is passed. Acceptable values 1m, 5m, 10m, 15m, 1h etc.", required=False)
argParser.add_argument("-m", "--monitor", help="Monitor for intraday scanners and their results.", nargs='?', const='X', type=str, required=False)
argParser.add_argument("--maxdisplayresults", help="Maximum number of results to display.", required=False)
argParser.add_argument("--maxprice", help="Maximum Price for the stock to be considered.", required=False)
argParser.add_argument("--minprice", help="Minimum Price for the stock to be considered.", required=False)
argParser.add_argument("-o", "--options", help="Pass selected options in the <MainMenu>:<SubMenu>:<SubMenu>:etc. format.", required=False)
argParser.add_argument("-p", "--prodbuild", action="store_true", help="Run in production-build mode", required=False)
argParser.add_argument("--progressstatus", help="Pass default progress status that you'd like to get displayed when running the scans", required=False)
argParser.add_argument("--runintradayanalysis", action="store_true", help="Run analysis for morning vs EoD LTP values", required=False)
argParser.add_argument("--simulate", type=json.loads, help='Simulate various conditions', required=False)
argParser.add_argument("--singlethread", action="store_true", help="Run analysis for debugging purposes in a single process, single threaded environment", required=False)
argParser.add_argument("--slicewindow", type=str, help="Time slice window value - a date or datetime string with timezone in international format", required=False)
argParser.add_argument("--stocklist", type=str, help="Comma separated list of stocks passed from previous scan results", required=False)
argParser.add_argument("--systemlaunched", action="store_true", help="Indicator to show that this is a system launched screener, using os.system", required=False)
argParser.add_argument("-t", "--testbuild", action="store_true", help="Run in test-build mode", required=False)
argParser.add_argument("--telegram", action="store_true", help="Run with an assumption that this instance is launched via telegram bot", required=False)
argParser.add_argument("--triggertimestamp", help="Optionally, send the timestamp value when this was triggered", required=False)
argParser.add_argument("-u", "--user", help="Telegram user ID to whom the results must be sent.", required=False)
argParser.add_argument("-l", "--log", action="store_true", help="Run with full logging enabled", required=False)
argParser.add_argument("-v", action="store_true")  # Dummy Arg for pytest -v
argParser.add_argument("--pipedtitle", help="Piped Titles", required=False)
argParser.add_argument("--pipedmenus", help="Piped Menus", required=False)
argParser.add_argument("--usertag", help="User defined tag value(s)", required=False)
argParser.add_argument("--testalloptions", action="store_true", help="runs and tests all options", required=False)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        pkscreenercli()
    except KeyboardInterrupt:
        exitGracefully()
    except Exception as e:
        traceback.print_exc()
        sys.exit(1)