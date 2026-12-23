
import sys
import os
# Add the project root to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from pkscreener.pkscreenercli import pkscreenercli as main

def run_atr_cross_scan():
    """
    This function runs the pkscreener application with pre-defined arguments
    for the ATR cross scan.
    """
    # Simulate the command line arguments for the ATR cross scan
    sys.argv = [
        'pkscreenercli.py',
        '--systemlaunched',
        '-a', 'y',
        '-e',
        '-o', 'X:4:27:'
    ]
    main()

if __name__ == '__main__':
    run_atr_cross_scan()
