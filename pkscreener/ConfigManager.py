import configparser
import glob
import os
import sys
import re

# Default attributes for Downloading Cache from Git repo
default_period = "1y"
default_duration = "1d"
default_timeout = 2

parser = configparser.ConfigParser(strict=False)

# Simple singleton implementation
class SingletonType(type):
    _instances = {}
    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super(SingletonType, cls).__call__(*args, **kwargs)
        return cls._instances[cls]

class SingletonMixin(metaclass=SingletonType):
    pass

# This Class manages read/write of user configuration
class tools(SingletonMixin):
    def __init__(self):
        super(tools, self).__init__()
        self.appVersion = None
        self.userID = None
        self.otp = None
        self.alwaysHiddenDisplayColumns = ",52Wk-L,RSI,22-Pd,Consol.,Pattern,CCI"
        self.consolidationPercentage = 10
        self.otpInterval = 120
        
        self.volumeRatio = 2.5
        self.minLTP = 20.0
        self.maxLTP = 50000
        self.period = "1y"
        self.duration = "1d"
        self.shuffleEnabled = True
        self.alwaysExportToExcel = False
        self.cacheEnabled = True
        self.stageTwo = True
        self.useEMA = False
        self.showunknowntrends = True
        self.enablePortfolioCalculations = False
        self.logsEnabled = False
        self.tosAccepted = False
        self.generalTimeout = 2
        self.defaultIndex = 12
        self.longTimeout = 4
        self.maxNetworkRetryCount = 10
        self.maxdisplayresults = 100
        self.baseIndex = "^NSEI"
        self.backtestPeriod = 120
        self.marketOpen = "09:15"
        self.marketClose = "15:30"
        self.maxBacktestWindow = 30
        self.minVolume = 10000
        self.morninganalysiscandlenumber = 15
        self.morninganalysiscandleduration = '1m'
        self.pinnedMonitorSleepIntervalSeconds = 5
        self.logger = None
        self.showPastStrategyData = False
        self.showPinnedMenuEvenForNoResult = True
        self.atrTrailingStopSensitivity = 1
        self.atrTrailingStopPeriod = 10
        self.atrTrailingStopEMAPeriod = 200
        self.vcpRangePercentageFromTop = 20
        self.vcpLegsToCheckForConsolidation = 3
        self.enableAdditionalVCPFilters = True
        self.enableAdditionalVCPEMAFilters = False
        self.enableUsageAnalytics = False
        self.backtestPeriodFactor = 1
        self.vcpVolumeContractionRatio = 0.4
        self.maxDashboardWidgetsPerRow = 7
        self.maxNumResultRowsInMonitor = 3
        self.calculatersiintraday = False
        self.defaultMonitorOptions = "X:12:9:2.5:>|X:0:31:>|X:0:23:>|X:0:27:~X:12:9:2.5:>|X:0:31:>|X:0:27:~X:12:9:2.5:>|X:0:31:~X:12:9:2.5:>|X:0:27:~X:12:9:2.5:>|X:0:29:~X:12:9:2.5:>|X:0:27:>|X:12:30:1:~X:12:9:2.5:>|X:12:30:1:~X:12:31:>|X:0:27:~X:12:31:>|X:0:30:1:~X:12:27:>|X:0:30:1:~X:12:7:8:>|X:12:7:9:1:1:~X:12:7:4:>|X:12:7:9:1:1:~X:12:2:>|X:12:7:8:>|X:12:7:9:1:1:~X:12:30:1:>|X:12:7:8:~X:12:7:9:5:>|X:12:21:8:~X:12:7:4:~X:12:7:9:7:>|X:0:9:2.5:~X:12:7:9:7:>|X:0:31:>|X:0:30:1:~X:12:7:3:0.008:4:>|X:0:30:1:~X:12:7:3:0.008:4:>|X:12:7:9:7:>|X:0:7:3:0.008:4:~X:12:9:2.5~X:12:23~X:12:28~X:12:31~|{1}X:0:23:>|X:0:27:>|X:0:31:~|{2}X:0:31:~|{3}X:0:27:~X:12:7:3:.01:1~|{5}X:0:5:0:35:~X:12:7:6:1~X:12:11:~X:12:12:i 5m~X:12:17~X:12:24~X:12:6:7:1~X:12:6:3~X:12:6:8~X:12:6:9~X:12:2:>|X:12:7:8:>|X:12:7:9:1:1:~X:12:6:10:1~X:12:7:4:>|X:12:30:1:~X:12:7:3:.02:1~X:12:13:i 1m~X:12:2~|{1}X:0:29:"
        self.myMonitorOptions = ""
        self.minimumChangePercentage = 0
        self.daysToLookback = 22 * self.backtestPeriodFactor
        self.periods = [1,2,3,4,5,10,15,22,30]
        self.superConfluenceEMAPeriods = '8,21,55'
        self.superConfluenceMaxReviewDays = 3
        self.superConfluenceEnforce200SMA = True
        self.telegramSampleNumberRows = 5
        self.anchoredAVWAPPercentage = 100
        if self.maxBacktestWindow > self.periods[-1]:
            self.periods.extend([self.maxBacktestWindow])

    @property
    def candleDurationInt(self):
        temp = re.compile("([0-9]+)([a-zA-Z]+)")
        try:
            res = temp.match(self.duration).groups()
        except:
            return self.duration
        return int(res[0])
    
    @property
    def candleDurationFrequency(self):
        temp = re.compile("([0-9]+)([a-zA-Z]+)")
        try:
            res = temp.match(self.duration).groups()
        except:
            return self.duration
        return res[1]

    @property
    def candlePeriodInt(self):
        temp = re.compile("([0-9]+)([a-zA-Z]+)")
        try:
            res = temp.match(self.period).groups()
        except:
            return self.period
        return int(res[0])
    
    @property
    def candlePeriodFrequency(self):
        temp = re.compile("([0-9]+)([a-zA-Z]+)")
        try:
            res = temp.match(self.period).groups()
        except:
            return self.period
        return res[1]

    @property
    def periodsRange(self):
        self._periodsRange = []
        if self.maxBacktestWindow > self.periods[-1]:
            self.periods.extend([self.maxBacktestWindow])
        for prd in self.periods:
            self._periodsRange.append(prd*self.backtestPeriodFactor)
        return self._periodsRange

    @property
    def effectiveDaysToLookback(self):
        return self.daysToLookback* self.backtestPeriodFactor
    
    @property
    def default_logger(self):
        import logging
        return self.logger if self.logger is not None else logging.getLogger(__name__)

    @default_logger.setter
    def default_logger(self, logger):
        self.logger = logger

    def deleteFileWithPattern(self, pattern=None, excludeFile=None, rootDir=None, recursive=True):
        if pattern is None:
            pattern = f"{'intraday_' if self.isIntradayConfig() else ''}stock_data_*.pkl"
        if rootDir is None:
            rootDir = [os.path.expanduser("~"), os.getcwd()]
        else:
            rootDir = [rootDir]
        for dir in rootDir:
            for f in glob.glob(pattern, root_dir=dir, recursive=recursive):
                if excludeFile is not None:
                    if not f.endswith(excludeFile):
                        try:
                            os.remove(f if os.sep in f else os.path.join(dir,f))
                        except Exception as e:
                            pass
                else:
                    try:
                        os.remove(f if os.sep in f else os.path.join(dir,f))
                    except Exception as e:
                        pass

    # Handle user input and save config
    def setConfig(self, parser, default=False, showFileCreatedText=True):
        if default:
            try:
                parser.remove_section("config")
                parser.remove_section("filters")
            except Exception as e:
                pass
            parser.add_section("config")
            parser.add_section("filters")
            
            # Set all config values
            config_attrs = [
                ("alwaysExportToExcel", "y" if self.alwaysExportToExcel else "n"),
                ("alwaysHiddenDisplayColumns", str(self.alwaysHiddenDisplayColumns)),
                ("appVersion", str(self.appVersion)),
                ("atrtrailingstopemaperiod", str(self.atrTrailingStopEMAPeriod)),
                ("atrtrailingstopperiod", str(self.atrTrailingStopPeriod)),
                ("atrtrailingstopsensitivity", str(self.atrTrailingStopSensitivity)),
                ("backtestPeriod", str(self.backtestPeriod)),
                ("backtestPeriodFactor", str(self.backtestPeriodFactor)),
                ("baseIndex", str(self.baseIndex)),
                ("cacheStockData", "y" if self.cacheEnabled else "n"),
                ("daysToLookback", str(self.daysToLookback)),
                ("defaultIndex", str(self.defaultIndex)),
                ("duration", self.duration),
                ("generalTimeout", str(self.generalTimeout)),
                ("logsEnabled", "y" if self.logsEnabled else "n"),
                ("longTimeout", str(self.longTimeout)),
                ("marketOpen", str(self.marketOpen)),
                ("marketClose", str(self.marketClose)),
                ("maxBacktestWindow", str(self.maxBacktestWindow)),
                ("maxdisplayresults", str(self.maxdisplayresults)),
                ("maxNetworkRetryCount", str(self.maxNetworkRetryCount)),
                ("minVolume", str(self.minVolume)),
                ("onlyStageTwoStocks", "y" if self.stageTwo else "n"),
                ("period", self.period),
                ("showunknowntrends", "y" if self.showunknowntrends else "n"),
                ("shuffle", "y" if self.shuffleEnabled else "n"),
                ("useEMA", "y" if self.useEMA else "n"),
                ("volumeRatio", str(self.volumeRatio)),
            ]
            
            for key, value in config_attrs:
                parser.set("config", key, value)
                
            # Set filter values
            filter_attrs = [
                ("consolidationPercentage", str(self.consolidationPercentage)),
                ("maxPrice", str(self.maxLTP)),
                ("minPrice", str(self.minLTP)),
                ("volumeRatio", str(self.volumeRatio)),
            ]
            
            for key, value in filter_attrs:
                parser.set("filters", key, value)

            try:
                with open("pkscreener.ini", "w") as fp:
                    parser.write(fp)
                if showFileCreatedText:
                    print("  [+] Default configuration generated as user configuration is not found!")
                    input("Press <Enter> to continue...")
                return
            except IOError as e:
                print("  [+] Failed to save user config. Exiting..")
                input("Press <Enter> to continue...")
                sys.exit(1)

    # Load user config from file
    def getConfig(self, parser):
        if len(parser.read("pkscreener.ini")):
            try:
                # Basic config values
                self.duration = parser.get("config", "duration")
                self.period = parser.get("config", "period")
                self.minLTP = float(parser.get("filters", "minPrice"))
                self.maxLTP = float(parser.get("filters", "maxPrice"))
                self.volumeRatio = float(parser.get("filters", "volumeRatio"))
                self.consolidationPercentage = float(parser.get("filters", "consolidationPercentage"))
                self.daysToLookback = int(parser.get("config", "daysToLookback"))
                
                # Boolean config values
                self.shuffleEnabled = "n" not in str(parser.get("config", "shuffle")).lower()
                self.cacheEnabled = "n" not in str(parser.get("config", "cacheStockData")).lower()
                self.stageTwo = "n" not in str(parser.get("config", "onlyStageTwoStocks")).lower()
                self.useEMA = "y" in str(parser.get("config", "useEMA")).lower()
                self.showunknowntrends = "y" in str(parser.get("config", "showunknowntrends")).lower()
                
                # Other config values
                self.generalTimeout = float(parser.get("config", "generalTimeout"))
                self.defaultIndex = int(parser.get("config", "defaultIndex"))
                self.longTimeout = float(parser.get("config", "longTimeout"))
                self.maxdisplayresults = int(parser.get("config", "maxdisplayresults"))
                self.maxNetworkRetryCount = int(parser.get("config", "maxNetworkRetryCount"))
                self.backtestPeriod = int(parser.get("config", "backtestPeriod"))
                self.maxBacktestWindow = int(parser.get("config", "maxBacktestWindow"))
                self.minVolume = int(parser.get("filters", "minVolume"))
                self.backtestPeriodFactor = int(parser.get("config", "backtestPeriodFactor"))
                self.baseIndex = str(parser.get("config", "baseIndex"))
                
            except configparser.NoOptionError as e:
                # If config is missing options, recreate it
                parser.remove_section("config")
                parser.remove_section("filters")
                self.setConfig(parser, default=True, showFileCreatedText=False)
            except Exception as e:
                # If any other error, recreate config
                parser.remove_section("config")
                parser.remove_section("filters")
                self.setConfig(parser, default=True, showFileCreatedText=False)
        else:
            self.setConfig(parser, default=True, showFileCreatedText=False)

    def toggleConfig(self, candleDuration, clearCache=True):
        if candleDuration is None:
            candleDuration = self.duration.lower()
        self.getConfig(parser)
        if candleDuration.endswith("m") or candleDuration.endswith("h"):
            self.period = "1d"
            self.duration = candleDuration
            self.cacheEnabled = True
            self.daysToLookback = 22  # At least the past 1.5 month
        else:
            self.period = "1y"
            self.duration = candleDuration
            self.cacheEnabled = True
            self.daysToLookback = 22  # At least the past 1.5 month
        
        self.setConfig(parser, default=True, showFileCreatedText=False)
        if clearCache:
            self.deleteFileWithPattern()

    def restartRequestsCache(self):
        # Simple implementation - no external requests_cache dependency
        pass

    def isIntradayConfig(self):
        return self.duration.endswith("m") or self.duration.endswith("h")

    # Print config file
    def showConfigFile(self, defaultAnswer=None):
        try:
            prompt = "  [+] PKScreener User Configuration:"
            with open("pkscreener.ini", "r") as f:
                configData = f.read()
            print(prompt)
            print("\n" + configData)
            if defaultAnswer is None:
                input("Press <Enter> to continue...")
            return f"{prompt}\n{configData}"
        except Exception as e:
            print("  [+] User Configuration not found!")
            print("  [+] Configure the limits to continue.")
            self.setConfig(parser, default=True, showFileCreatedText=False)

    # Check if config file exists
    def checkConfigFile(self):
        try:
            with open("pkscreener.ini", "r") as f:
                pass
            self.getConfig(parser)
            return True
        except FileNotFoundError as e:
            self.setConfig(parser, default=True, showFileCreatedText=False)