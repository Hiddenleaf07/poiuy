
import os
import sys
from argparse import Namespace

# Add the project root to the Python path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.append(project_root)

from pkscreener.globals import main

def run_standalone_atr_cross_scan():
    """
    This function runs the pkscreener application with pre-defined arguments
    for the ATR cross scan in a more standalone manner.
    """
    user_args = Namespace(
        answerdefault='y',
        backtestdaysago=None,
        barometer=False,
        bot=False,
        botavailable=False,
        croninterval=None,
        download=False,
        exit=True,
        fname=None,
        forceBacktestsForZeroResultDays=False,
        intraday=None,
        log=False,
        maxdisplayresults=None,
        maxprice=None,
        minprice=None,
        monitor=None,
        options='X:4:27:',
        pipedmenus=None,
        pipedtitle=None,
        prodbuild=False,
        progressstatus=None,
        runintradayanalysis=False,
        simulate=None,
        singlethread=False,
        slicewindow=None,
        stocklist=None,
        systemlaunched=True,
        telegram=False,
        testalloptions=False,
        testbuild=False,
        triggertimestamp=None,
        user=None,
        usertag=None,
        v=False
    )

    main(userArgs=user_args)

if __name__ == '__main__':
    run_standalone_atr_cross_scan()
