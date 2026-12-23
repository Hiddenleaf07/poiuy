import math
import sys
import warnings
import datetime
import numpy as np
import os
import pandas as pd
from sys import float_info as sflt

warnings.simplefilter("ignore", DeprecationWarning)
warnings.simplefilter("ignore", FutureWarning)

import pkscreener.classes.Utility as Utility
from pkscreener.Imports import Imports
from pkscreener.classes.Pktalib import pktalib
from PKDevTools.classes.OutputControls import OutputControls
from PKDevTools.classes import Archiver
from PKNSETools.morningstartools import Stock
from PKDevTools.classes.ColorText import colorText
from PKDevTools.classes.PKDateUtilities import PKDateUtilities
from PKDevTools.classes.SuppressOutput import SuppressOutput
from PKDevTools.classes.MarketHours import MarketHours

if sys.version_info >= (3, 11):
    import advanced_ta as ata

if Imports["scipy"]:
    from scipy.stats import linregress

class DownloadDataOnly(Exception):
    pass

class EligibilityConditionNotMet(Exception):
    pass

class NotNewlyListed(Exception):
    pass

class NotAStageTwoStock(Exception):
    pass

class LTPNotInConfiguredRange(Exception):
    pass

class NotEnoughVolumeAsPerConfig(Exception):
    pass

class StockDataNotAdequate(Exception):
    pass

class ScreeningStatistics:
    def __init__(self, configManager=None, default_logger=None, shouldLog=False):
        self.configManager = configManager
        self.default_logger = default_logger
        self.shouldLog = shouldLog

    def calc_relative_strength(self, df: pd.DataFrame):
        if df is None or len(df) <= 1:
            return -1
            
        closeColumn = 'Adj Close' if 'Adj Close' in df.columns else 'Close'

        with pd.option_context('mode.chained_assignment', None):
            df.sort_index(inplace=True)
            df['close_shift'] = df[closeColumn].shift(1)
            df['gains'] = df.apply(lambda x: x[closeColumn] if x[closeColumn] >= x['close_shift'] else 0, axis=1)
            df['loss'] = df.apply(lambda x: x[closeColumn] if x[closeColumn] <= x['close_shift'] else 0, axis=1)

        avg_gain = df['gains'].mean()
        avg_losses = df['loss'].mean()
        return avg_gain / avg_losses

    def validateVolume(self, df, screenDict, saveDict, volumeRatio=2.5, minVolume=100):
        if df is None or len(df) == 0:
            return False, False
            
        data = df.copy().fillna(0).replace([np.inf, -np.inf], 0)
        recent = data.head(1)
        
        hasMinimumVolume = recent["VolMA"].iloc[0] >= minVolume or recent["Volume"].iloc[0] >= minVolume
        
        if recent["VolMA"].iloc[0] == 0:
            saveDict["Volume"], screenDict["Volume"] = 0, 0
            return False, hasMinimumVolume
            
        ratio = round(recent["Volume"].iloc[0] / recent["VolMA"].iloc[0], 2)
        saveDict["Volume"] = ratio
        
        if ratio >= volumeRatio and not (np.isnan(ratio) or math.isinf(ratio)):
            screenDict["Volume"] = ratio
            return True, hasMinimumVolume
            
        screenDict["Volume"] = ratio
        return False, hasMinimumVolume

    def find52WeekHighLow(self, df, saveDict, screenDict):
        if df is None or len(df) == 0:
            return False
            
        data = df.copy().fillna(0).replace([np.inf, -np.inf], 0)
        one_week, week_52 = 5, 250
        full52Week = data.head(week_52 + 1).tail(week_52 + 1)
        recentHigh, recentLow = data.head(1)["High"].iloc[0], data.head(1)["Low"].iloc[0]
        full52WeekHigh, full52WeekLow = full52Week["High"].max(), full52Week["Low"].min()

        saveDict["52Wk-H"], saveDict["52Wk-L"] = "{:.2f}".format(full52WeekHigh), "{:.2f}".format(full52WeekLow)
        
        highColor = colorText.GREEN if recentHigh >= full52WeekHigh else colorText.WARN if recentHigh >= 0.9 * full52WeekHigh else colorText.FAIL
        lowColor = colorText.FAIL if recentLow <= full52WeekLow else colorText.WARN if recentLow <= 1.1 * full52WeekLow else colorText.GREEN
        
        screenDict["52Wk-H"] = f"{highColor}{full52WeekHigh:.2f}{colorText.END}"
        screenDict["52Wk-L"] = f"{lowColor}{full52WeekLow:.2f}{colorText.END}"

    def findATRCross(self, df, saveDict, screenDict):
        if df is None or len(df) == 0:
            return False
            
        data = df.copy().fillna(0).replace([np.inf, -np.inf], 0)
        recent, recentCandleHeight = data.head(1), self.getCandleBodyHeight(data.head(1))
        data = data[::-1]
        
        atr = pktalib.ATR(data["High"], data["Low"], data["Close"], 14)
        atrCross = recentCandleHeight >= atr.tail(1).iloc[0]
        
        bullishRSI = recent["RSI"].iloc[0] >= 55 if "RSIi" not in recent.columns else recent["RSIi"].iloc[0] >= 55 or recent["RSI"].iloc[0] >= 55
        smav7 = pktalib.SMA(data["Volume"], timeperiod=7).tail(1).iloc[0]
        
        atrCrossCondition = atrCross and bullishRSI and (smav7 < recent["Volume"].iloc[0])
        saveDict["ATR"] = round(atr.tail(1).iloc[0], 1)
        screenDict["ATR"] = saveDict["ATR"]
        
        return atrCrossCondition

    def findBreakoutValue(self, df, screenDict, saveDict, daysToLookback, alreadyBrokenout=False):
        if df is None or len(df) == 0:
            return False
            
        data = df.copy().fillna(0).replace([np.inf, -np.inf], 0)
        recent, data = data.head(1), data[1:]
        
        maxHigh, maxClose = round(data.describe()["High"]["max"], 2), round(data.describe()["Close"]["max"], 2)
        recentClose = round(recent["Close"].iloc[0], 2)
        
        if np.isnan(maxClose) or np.isnan(maxHigh):
            saveDict["Breakout"] = "BO: 0 R: 0"
            screenDict["Breakout"] = colorText.WARN + "BO: 0 R: 0" + colorText.END
            return False

        if maxHigh > maxClose:
            if (maxHigh - maxClose) <= (maxHigh * 0.02):
                saveDict["Breakout"] = f"BO: {maxClose} R: {maxHigh}"
                if recentClose >= maxClose:
                    screenDict["Breakout"] = colorText.GREEN + f"BO: {maxClose}" + colorText.END + (colorText.GREEN if recentClose >= maxHigh else colorText.FAIL) + f" R: {maxHigh}" + colorText.END
                    return True and alreadyBrokenout and self.getCandleType(recent)
                screenDict["Breakout"] = colorText.FAIL + f"BO: {maxClose}" + colorText.END + (colorText.GREEN if recentClose >= maxHigh else colorText.FAIL) + f" R: {maxHigh}" + colorText.END
                return not alreadyBrokenout
                
            noOfHigherShadows = len(data[data.High > maxClose])
            if daysToLookback / noOfHigherShadows <= 3:
                saveDict["Breakout"] = f"BO: {maxHigh} R: 0"
                if recentClose >= maxHigh:
                    screenDict["Breakout"] = colorText.GREEN + f"BO: {maxHigh} R: 0" + colorText.END
                    return True and alreadyBrokenout and self.getCandleType(recent)
                screenDict["Breakout"] = colorText.FAIL + f"BO: {maxHigh} R: 0" + colorText.END
                return not alreadyBrokenout
                
            saveDict["Breakout"] = f"BO: {maxClose} R: {maxHigh}"
            if recentClose >= maxClose:
                screenDict["Breakout"] = colorText.GREEN + f"BO: {maxClose}" + colorText.END + (colorText.GREEN if recentClose >= maxHigh else colorText.FAIL) + f" R: {maxHigh}" + colorText.END
                return True and alreadyBrokenout and self.getCandleType(recent)
            screenDict["Breakout"] = colorText.FAIL + f"BO: {maxClose}" + colorText.END + (colorText.GREEN if recentClose >= maxHigh else colorText.FAIL) + f" R: {maxHigh}" + colorText.END
            return not alreadyBrokenout
        else:
            saveDict["Breakout"] = f"BO: {maxClose} R: 0"
            if recentClose >= maxClose:
                screenDict["Breakout"] = colorText.GREEN + f"BO: {maxClose} R: 0" + colorText.END
                return True and alreadyBrokenout and self.getCandleType(recent)
            screenDict["Breakout"] = colorText.FAIL + f"BO: {maxClose} R: 0" + colorText.END
            return not alreadyBrokenout

    def findCurrentSavedValue(self, screenDict, saveDict, key):
        existingScreen = f"{screenDict.get(key)}, " if screenDict.get(key) and len(screenDict.get(key)) > 0 else ""
        existingSave = f"{saveDict.get(key)}, " if saveDict.get(key) and len(saveDict.get(key)) > 0 else ""
        return existingScreen, existingSave

    def findTrend(self, df, screenDict, saveDict, daysToLookback=None, stockName=""):
        if df is None or len(df) == 0:
            return "Unknown"
            
        data = df.copy()
        daysToLookback = daysToLookback or self.configManager.daysToLookback
        data = data.head(daysToLookback)[::-1].set_index(np.arange(len(data))).fillna(0).replace([np.inf, -np.inf], 0)
        
        saved, existingSave = self.findCurrentSavedValue(screenDict, saveDict, "Trend")
        
        try:
            with SuppressOutput(suppress_stdout=True, suppress_stderr=True):
                data["tops"] = data["Close"].iloc[list(pktalib.argrelextrema(np.array(data["Close"]), np.greater_equal, order=1)[0])]
            
            data = data.fillna(0).replace([np.inf, -np.inf], 0)
            
            try:
                data = data.replace(np.inf, np.nan).replace(-np.inf, np.nan).dropna()
                if len(data["tops"][data.tops > 0]) > 1:
                    slope = np.polyfit(data.index[data.tops > 0], data["tops"][data.tops > 0], 1)[0]
                else:
                    slope = 0
            except (np.linalg.LinAlgError, KeyboardInterrupt):
                raise
            except Exception:
                slope = 0
                
            angle = np.rad2deg(np.arctan(slope))
            
            if angle == 0:
                trend_text = "Unknown"
                color = colorText.WARN
            elif -30 <= angle <= 30:
                trend_text = "Sideways"
                color = colorText.WARN
            elif 30 <= angle < 61:
                trend_text = "Weak Up"
                color = colorText.GREEN
            elif angle >= 60:
                trend_text = "Strong Up"
                color = colorText.GREEN
            elif -61 < angle <= -30:
                trend_text = "Weak Down"
                color = colorText.FAIL
            else:
                trend_text = "Strong Down"
                color = colorText.FAIL
                
            screenDict["Trend"] = saved + color + trend_text + colorText.END
            saveDict["Trend"] = existingSave + trend_text
            
        except (np.linalg.LinAlgError, KeyboardInterrupt):
            raise
        except Exception:
            screenDict["Trend"] = saved + colorText.WARN + "Unknown" + colorText.END
            saveDict["Trend"] = existingSave + "Unknown"
            
        return saveDict["Trend"]

    def getCandleBodyHeight(self, dailyData):
        return dailyData["Close"].iloc[0] - dailyData["Open"].iloc[0]

    def getCandleType(self, dailyData):
        return dailyData["Close"].iloc[0] >= dailyData["Open"].iloc[0]
    

    def non_zero_range(self, high: pd.Series, low: pd.Series) -> pd.Series:
        diff = high - low
        if diff.eq(0).any().any():
            diff += sflt.epsilon
        return diff

    def preprocessData(self, df, daysToLookback=None):
        assert isinstance(df, pd.DataFrame)
        
        data = df.replace([np.inf, -np.inf], np.nan).dropna(how="all")
        if data.empty:
            return data, data
            
        daysToLookback = daysToLookback or self.configManager.daysToLookback
        
        try:
            close, high, low, volume = data["Close"], data["High"], data["Low"], data["Volume"]
            ma_func = pktalib.EMA if self.configManager.useEMA else pktalib.SMA
            
            data = data.assign(
                SMA=ma_func(close, timeperiod=50),
                LMA=ma_func(close, timeperiod=200),
                SSMA=ma_func(close, timeperiod=9),
                SSMA20=ma_func(close, timeperiod=20),
                Volatility=close.rolling(window=20).std(),
                VolMA=pktalib.SMA(volume, timeperiod=20),
                RSI=pktalib.RSI(close, timeperiod=14),
                CCI=pktalib.CCI(high, low, close, timeperiod=14),
            )
            
            try:
                fastk, fastd = pktalib.STOCHRSI(close, timeperiod=14, fastk_period=5, fastd_period=3, fastd_matype=0)
                data["FASTK"], data["FASTD"] = fastk, fastd
            except Exception:
                pass
                
        except Exception:
            pass
            
        data = data[::-1]
        return data, data.head(daysToLookback)

    def validateLorentzian(self, df, screenDict, saveDict, lookFor=3, stock=None):
        if df is None or len(df) < 20:
            return False
            
        data = df.copy()[::-1].rename(columns={
            "Open": "open", "Close": "close", "High": "high", "Low": "low", "Volume": "volume"
        })
        
        try:
            with SuppressOutput(suppress_stdout=True, suppress_stderr=True):
                lc = ata.LorentzianClassification(
                    data=data,
                    features=[
                        ata.LorentzianClassification.Feature("RSI", 14, 2),
                        ata.LorentzianClassification.Feature("WT", 10, 11),
                        ata.LorentzianClassification.Feature("CCI", 20, 2),
                        ata.LorentzianClassification.Feature("ADX", 20, 2),
                        ata.LorentzianClassification.Feature("RSI", 9, 2),
                        pktalib.MFI(data['high'], data['low'], data['close'], data['volume'], 14)
                    ],
                    settings=ata.LorentzianClassification.Settings(
                        source=data['close'],
                        neighborsCount=8,
                        maxBarsBack=2000,
                        useDynamicExits=False
                    ),
                    filterSettings=ata.LorentzianClassification.FilterSettings(
                        useVolatilityFilter=True,
                        useRegimeFilter=True,
                        useAdxFilter=False,
                        regimeThreshold=-0.1,
                        adxThreshold=20,
                        kernelFilter=ata.LorentzianClassification.KernelFilter(
                            useKernelSmoothing=False,
                            lookbackWindow=8,
                            relativeWeight=8.0,
                            regressionLevel=25,
                            crossoverLag=2,
                        )
                    )
                )
                
            saved = self.findCurrentSavedValue(screenDict, saveDict, "Pattern")
            
            if lc.df.iloc[-1]["isNewBuySignal"]:
                screenDict["Pattern"] = saved[0] + colorText.GREEN + "Lorentzian-Buy" + colorText.END
                saveDict["Pattern"] = saved[1] + "Lorentzian-Buy"
                return lookFor != 2
                
            elif lc.df.iloc[-1]["isNewSellSignal"]:
                screenDict["Pattern"] = saved[0] + colorText.FAIL + "Lorentzian-Sell" + colorText.END
                saveDict["Pattern"] = saved[1] + "Lorentzian-Sell"
                return lookFor != 1
                
        except KeyboardInterrupt:
            raise
        except Exception:
            pass
            
        return False

    def validateLTP(self, df, screenDict, saveDict, minLTP=None, maxLTP=None, minChange=0):
        data = df.copy().fillna(0).replace([np.inf, -np.inf], 0)
        recent = data.head(1)
        
        minLTP = minLTP or self.configManager.minLTP
        maxLTP = maxLTP or self.configManager.maxLTP
        
        pct_change = (data[::-1]["Close"].pct_change() * 100).iloc[-1]
        pct_change = 0 if pct_change in [np.inf, -np.inf] else pct_change
        pct_save = f"{pct_change:.1f}%"
        
        if pct_change > 0.2:
            pct_display = colorText.GREEN + pct_save + colorText.END
        elif pct_change < -0.2:
            pct_display = colorText.FAIL + pct_save + colorText.END
        else:
            pct_display = colorText.WARN + pct_save + colorText.END
            
        saveDict["%Chng"], screenDict["%Chng"] = pct_save, pct_display
        
        ltp = round(recent["Close"].iloc[0], 2)
        verifyStageTwo = True
        
        if len(data) > 250:
            yearlyLow, yearlyHigh = data.head(250)["Close"].min(), data.head(250)["Close"].max()
            if ltp < (2 * yearlyLow) and ltp < (0.75 * yearlyHigh):
                verifyStageTwo = False
                screenDict["Stock"] = colorText.FAIL + saveDict["Stock"] + colorText.END
                
        ltpValid = minLTP <= ltp <= maxLTP
        if minChange != 0:
            ltpValid = ltpValid and float(pct_save.replace("%", "")) >= minChange
            
        saveDict["LTP"] = ltp
        screenDict["LTP"] = (colorText.GREEN if ltpValid else colorText.FAIL) + f"{ltp:.2f}" + colorText.END
        
        try:
            dateTimePart = str(recent.index[0]).split(" ")
            if len(dateTimePart) == 1:
                indexDate = PKDateUtilities.dateFromYmdString(dateTimePart[0])
                dayDate = f"{indexDate.day}/{indexDate.month}"
            else:
                today = PKDateUtilities.currentDateTime()
                try:
                    indexDate = datetime.datetime.strptime(str(recent.index[0]), "%Y-%m-%d %H:%M:%S").replace(tzinfo=today.tzinfo)
                except:
                    indexDate = datetime.datetime.strptime(str(recent.index[0]), "%Y-%m-%d %H:%M:%S%z").replace(tzinfo=today.tzinfo)
                dayDate = f"{indexDate.day}/{indexDate.month} {indexDate.hour}:{indexDate.minute}" if indexDate.hour > 0 else f"{indexDate.day}/{indexDate.month} {today.hour}:{today.minute}"
                
            screenDict["Time"], saveDict["Time"] = f"{colorText.WHITE}{dayDate}{colorText.END}", dayDate
        except (KeyboardInterrupt, Exception):
            pass
            
        return ltpValid, verifyStageTwo

    def validateMovingAverages(self, df, screenDict, saveDict, maRange=2.5, maLength=0, filters={}):
        data = df.copy().fillna(0).replace([np.inf, -np.inf], 0)
        recent = data.head(1)
        maSignals = []
        
        if str(maLength) in ["0", "2", "3"]:
            saved = self.findCurrentSavedValue(screenDict, saveDict, "MA-Signal")
            
            if recent["SMA"].iloc[0] > recent["LMA"].iloc[0] and recent["Close"].iloc[0] > recent["SMA"].iloc[0]:
                signal_text, color = "Bullish", colorText.GREEN
                maSignals.append("3")
            elif recent["SMA"].iloc[0] < recent["LMA"].iloc[0]:
                signal_text, color = "Bearish", colorText.FAIL
                maSignals.append("2")
            elif recent["SMA"].iloc[0] == 0:
                signal_text, color = "Unknown", colorText.WARN
            else:
                signal_text, color = "Neutral", colorText.WARN
                
            screenDict["MA-Signal"] = saved[0] + color + signal_text + colorText.END
            saveDict["MA-Signal"] = saved[1] + signal_text
            
        reversedData = data[::-1]
        ema_20 = pktalib.EMA(reversedData["Close"], 20).tail(1).iloc[0]
        vwap = pktalib.VWAP(reversedData["High"], reversedData["Low"], reversedData["Close"], reversedData["Volume"]).tail(1).iloc[0]
        
        smaDev, lmaDev = data["SMA"].iloc[0] * maRange / 100, data["LMA"].iloc[0] * maRange / 100
        emaDev, vwapDev = ema_20 * maRange / 100, vwap * maRange / 100
        
        open, high, low, close, sma, lma = (
            data["Open"].iloc[0], data["High"].iloc[0], data["Low"].iloc[0],
            data["Close"].iloc[0], data["SMA"].iloc[0], data["LMA"].iloc[0]
        )
        
        mas, maDevs, maTexts = [sma, lma, ema_20, vwap], [smaDev, lmaDev, emaDev, vwapDev], ["50MA", "200MA", "20EMA", "VWAP"]
        maReversal, index, bullishCandle = 0, 0, self.getCandleType(data)
        
        if str(maLength) not in ["2", "3"]:
            for ma in mas:
                saved = self.findCurrentSavedValue(screenDict, saveDict, "MA-Signal")
                
                if close > ma and low <= (ma + maDevs[index]) and str(maLength) in ["0", "1"]:
                    screenDict["MA-Signal"] = saved[0] + colorText.GREEN + f"{maTexts[index]}-Support" + colorText.END
                    saveDict["MA-Signal"] = saved[1] + f"{maTexts[index]}-Support"
                    maReversal, maSignals = 1, maSignals + ["1"]
                    
                elif close < ma and high >= (ma - maDevs[index]) and str(maLength) in ["0", "6"]:
                    screenDict["MA-Signal"] = saved[0] + colorText.FAIL + f"{maTexts[index]}-Resist" + colorText.END
                    saveDict["MA-Signal"] = saved[1] + f"{maTexts[index]}-Resist"
                    maReversal, maSignals = -1, maSignals + ["6"]
                    
                saved = self.findCurrentSavedValue(screenDict, saveDict, "MA-Signal")
                
                if bullishCandle and open < ma and close > ma:
                    if str(maLength) in ["0", "5"] or (str(maLength) == "7" and index == maTexts.index("VWAP")):
                        screenDict["MA-Signal"] = saved[0] + colorText.GREEN + f"BullCross-{maTexts[index]}" + colorText.END
                        saveDict["MA-Signal"] = saved[1] + f"BullCross-{maTexts[index]}"
                        maReversal, maSignals = 1, maSignals + [str(maLength)]
                elif not bullishCandle and open > sma and close < sma and str(maLength) in ["0", "4"]:
                    screenDict["MA-Signal"] = saved[0] + colorText.FAIL + f"BearCross-{maTexts[index]}" + colorText.END
                    saveDict["MA-Signal"] = saved[1] + f"BearCross-{maTexts[index]}"
                    maReversal, maSignals = -1, maSignals + ["4"]
                    
                index += 1
                
        returnValue = maReversal
        if maLength != 0:
            hasRespectiveMAInList = str(maLength) in maSignals
            hasVWAP = "BullCross-VWAP" in saveDict["MA-Signal"]
            returnValue = (hasVWAP and hasRespectiveMAInList) if maLength == 7 else hasRespectiveMAInList
            
        savedMASignals = saveDict["MA-Signal"]
        bullCount = savedMASignals.count("Bull") + savedMASignals.count("Support")
        bearCount = savedMASignals.count("Bear") + savedMASignals.count("Resist")
        
        return returnValue, bullCount, bearCount

    def computeBuySellSignals(self, df, ema_period=200, retry=True):
        pass

    def custom_strategy(self, dataframe):
        pass

    def downloadSaveTemplateJsons(self, outputFolderPath=None):
        pass

    def find52WeekHighBreakout(self, df):
        pass


    def find10DaysLowBreakout(self, df):
        pass

    def find52WeekLowBreakout(self, df):
        pass

    def findAroonBullishCrossover(self, df):
        pass


    def findATRTrailingStops(self, df, sensitivity=1, atr_period=10, ema_period=1, buySellAll=1, saveDict=None, screenDict=None):
        pass

    def findBbandsSqueeze(self, fullData, screenDict, saveDict, filter=4):
        pass

    def findBreakingoutNow(self, df, fullData, saveDict, screenDict):
        pass

    def findBullishAVWAP(self, df, screenDict, saveDict):
        pass

    def findBullishIntradayRSIMACD(self, df):
        pass

    def findBuySellSignalsFromATRTrailing(self, df, key_value=1, atr_period=10, ema_period=200, buySellAll=1, saveDict=None, screenDict=None):
        pass

    def findCupAndHandlePattern(self, df, stockName):
        pass

    def validate_cup(self, df, cup_start, cup_bottom, cup_end):
        pass

    def get_dynamic_order(self, df):
        pass

    def validate_volume(self, df, cup_start, cup_end, handle_end):
        pass

    def find_cup_and_handle(self, df, saveDict=None, screenDict=None, order=0):
        pass

    def findHigherBullishOpens(self, df):
        pass

    def findHigherOpens(self, df):
        pass

    def findHighMomentum(self, df, strict=False):
        pass

    def findIntradayHighCrossover(self, df, afterTimestamp=None):
        pass

    def findIntradayOpenSetup(self, df, df_intraday, saveDict, screenDict, buySellAll=1):
        pass

    def findIntradayShortSellWithPSARVolumeSMA(self, df, df_intraday):
        pass

    def findIPOLifetimeFirstDayBullishBreak(self, df):
        pass

    def findMACDCrossover(self, df, afterTimestamp=None, nthCrossover=1, upDirection=True, minRSI=60):
        pass

    def findNR4Day(self, df):
        pass

    def findPerfectShortSellsFutures(self, df):
        pass

    def findPotentialBreakout(self, df, screenDict, saveDict, daysToLookback):
        pass

    def findPriceActionCross(self, df, ma, daysToConsider=1, baseMAOrPrice=None, isEMA=False, maDirectionFromBelow=True):
        pass

    def findProbableShortSellsFutures(self, df):
        pass

    def findPSARReversalWithRSI(self, df, screenDict, saveDict, minRSI=50):
        pass

    def findReversalMA(self, df, screenDict, saveDict, maLength, percentage=0.02):
        pass

    def findRisingRSI(self, df, rsiKey="RSI"):
        pass

    def findRSICrossingMA(self, df, screenDict, saveDict, lookFor=1, maLength=9, rsiKey="RSI"):
        pass

    def findRSRating(self, stock_rs_value=-1, index_rs_value=-1, df=None, screenDict={}, saveDict={}):
        pass

    def findRVM(self, df=None, screenDict={}, saveDict={}):
        pass

    def findShortSellCandidatesForVolumeSMA(self, df):
        pass

    def findSuperGainersLosers(self, df, percentChangeRequired=15, gainer=True):
        pass

    def findTrendlines(self, df, screenDict, saveDict, percentage=0.05):
        pass

    def findUptrend(self, df, screenDict, saveDict, testing, stock, onlyMF=False, hostData=None, exchangeName="INDIA", refreshMFAndFV=True, downloadOnly=False):
        pass

    def getFairValue(self, stock, hostData=None, force=False, exchangeName="INDIA"):
        pass

    def getFreshMFIStatus(self, stock, exchangeName="INDIA"):
        pass

    def getMorningClose(self, df):
        pass

    def getMorningOpen(self, df):
        pass

    def getMutualFundStatus(self, stock, onlyMF=False, hostData=None, force=False, exchangeName="INDIA"):
        pass

    def getNiftyPrediction(self, df):
        pass

    def getTopsAndBottoms(self, df, window=3, numTopsBottoms=6):
        pass

    def monitorFiveEma(self, fetcher, result_df, last_signal, risk_reward=3):
        pass


    def populate_entry_trend(self, dataframe: pd.DataFrame, metadata: dict) -> pd.DataFrame:
        pass

    def populate_exit_trend(self, dataframe: pd.DataFrame, metadata: dict) -> pd.DataFrame:
        pass

    def populate_indicators(self, dataframe: pd.DataFrame, metadata: dict) -> pd.DataFrame:
        pass



    def validate15MinutePriceVolumeBreakout(self, df):
        pass

    def validateBullishForTomorrow(self, df):
        pass

    def validateCCI(self, df, screenDict, saveDict, minCCI, maxCCI):
        pass

    def validateConfluence(self, stock, df, full_df, screenDict, saveDict, percentage=0.1, confFilter=3):
        pass

    def findPotentialProfitableEntriesBullishTodayForPDOPDC(self, df, saveDict, screenDict):
        pass

    def findPotentialProfitableEntriesFrequentHighsBullishMAs(self, df, full_df, saveDict, screenDict):
        pass

    def findPotentialProfitableEntriesForFnOTradesAbove50MAAbove200MA5Min(self, df_5min, full_df, saveDict, screenDict):
        pass

    def validateConsolidation(self, df, screenDict, saveDict, percentage=10):
        pass

    def validateIpoBase(self, stock, df, screenDict, saveDict, percentage=0.3):
        pass

    def validateLowerHighsLowerLows(self, df):
        pass

    def validateLowestVolume(self, df, daysForLowestVolume):
        pass


    def validateLTPForPortfolioCalc(self, df, screenDict, saveDict, requestedPeriod=0):
        pass

    def validateMACDHistogramBelow0(self, df):
        pass

    def validateMomentum(self, df, screenDict, saveDict):
        pass


    def validateNarrowRange(self, df, screenDict, saveDict, nr=4):
        pass

    def validateNewlyListed(self, df, daysToLookback):
        pass

    def validatePriceActionCrosses(self, full_df, screenDict, saveDict, mas=[], isEMA=False, maDirectionFromBelow=True):
        pass

    def validatePriceActionCrossesForPivotPoint(self, df, screenDict, saveDict, pivotPoint="1", crossDirectionFromBelow=True):
        pass

    def validatePriceRisingByAtLeast2Percent(self, df, screenDict, saveDict):
        pass

    def validateRSI(self, df, screenDict, saveDict, minRSI, maxRSI, rsiKey="RSI"):
        pass

    def validateShortTermBullish(self, df, screenDict, saveDict):
        pass

    def validateVCP(self, df, screenDict, saveDict, stockName=None, window=3, percentageFromTop=3):
        pass

    def validateVCPMarkMinervini(self, df: pd.DataFrame, screenDict, saveDict):
        pass

    def validateVolumeSpreadAnalysis(self, df, screenDict, saveDict):
        pass

    def xATRTrailingStop_func(self, close, prev_close, prev_atr, nloss):
        pass
