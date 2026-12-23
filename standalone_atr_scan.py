import os
import sys
import time
from argparse import Namespace

# Override input globally so "press Enter" doesn't stop execution
import builtins
builtins.input = lambda *args, **kwargs: ""

# Add the project root to the Python path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.append(project_root)

from pkscreener.globals import main

def run_standalone_scan(options_list, exit_after=True):
    """
    Run multiple screening options without reloading data each time.
    
    Args:
        options_list: List of screening option strings
        exit_after: Whether to exit after running all scans
    """
    for i, options in enumerate(options_list):
        user_args = Namespace(
            answerdefault='y',
            backtestdaysago=None,
            barometer=False,
            bot=False,
            botavailable=False,
            croninterval=None,
            download=False,
            exit=exit_after and (i == len(options_list) - 1),  # Only exit after last scan
            fname=None,
            forceBacktestsForZeroResultDays=False,
            intraday=None,
            log=False,
            maxdisplayresults=None,
            maxprice=None,
            minprice=None,
            monitor=None,
            options=options,
            pipedmenus=None,
            pipedtitle=f"Scan {i+1}/{len(options_list)}: {options}",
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
        
        print(f"\nRunning scan {i+1}/{len(options_list)}: {options}")
        main(userArgs=user_args)
        
        if i < len(options_list) - 1:
            # Clean transition before next scan
            print("\n" + "="*80)
            print(f"Automatically proceeding to next scan...")
            print("="*80)
            time.sleep(1)

def run_atr_cross_scans():
    """
    Run all the ATR cross scan variations you specified
    """
    screening_options = [
        'X:4:27:',      # ATR cross scan 1
        # 'X:4:27:',     # ATR cross scan 2  
        # 'X:4:9:2.5:',  # ATR cross scan 3
        # 'X:4:7:4:',    # ATR cross scan 4
    ]
    
    run_standalone_scan(screening_options, exit_after=True)

if __name__ == '__main__':
    run_atr_cross_scans()
