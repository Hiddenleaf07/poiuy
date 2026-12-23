import sys, os, json
from collections import defaultdict

APP_DIR = "/media/remuru/new/pkscreener/pkscreener"
TARGET_FILE = os.path.join(APP_DIR, "pkscreenercli.py")
OUT_DIR = "/media/remuru/new/pkscreener/runtime_trace_output"
TARGET_FILENAME = "StockScreener.py"

sys.path.insert(0, APP_DIR)
os.makedirs(OUT_DIR, exist_ok=True)

seen_lines = defaultdict(set)
seen_functions = defaultdict(set)
execution_stats = {'lines': defaultdict(int), 'functions': defaultdict(int), 'files': set()}

def trace_calls(frame, event, arg):
    try:
        if frame.f_code.co_filename is None:
            return trace_calls
        filename = os.path.abspath(frame.f_code.co_filename)
        if os.path.basename(filename) != TARGET_FILENAME:
            return trace_calls
        func_name = frame.f_code.co_name
        lineno = frame.f_lineno
        execution_stats['files'].add(filename)
        if event == "call":
            seen_functions[filename].add(func_name)
            execution_stats['functions'][func_name] += 1
        elif event == "line":
            seen_lines[filename].add(lineno)
            execution_stats['lines'][lineno] += 1
    except:
        pass
    return trace_calls

sys.settrace(trace_calls)
sys.argv = ["pkscreenercli.py", "--systemlaunched", "-a", "y", "-e", "-o", "X:4:27:"]
globals_dict = {"__name__": "__main__", "__file__": TARGET_FILE, "__package__": None}

try:
    with open(TARGET_FILE, "rb") as f:
        code = compile(f.read(), TARGET_FILE, "exec")
        exec(code, globals_dict)
except Exception as e:
    print(f"Error during execution: {e}")

def generate_report():
    report_file = os.path.join(OUT_DIR, "execution_report.json")
    report_data = {
        "executed_lines": {k: list(v) for k, v in seen_lines.items()},
        "executed_functions": {k: list(v) for k, v in seen_functions.items()},
        "execution_stats": {
            "line_executions": dict(execution_stats['lines']),
            "function_calls": dict(execution_stats['functions']),
            "traced_files": list(execution_stats['files'])
        },
        "summary": {
            "total_unique_lines": sum(len(lines) for lines in seen_lines.values()),
            "total_unique_functions": sum(len(funcs) for funcs in seen_functions.values()),
            "traced_files": list(execution_stats['files'])
        }
    }
    with open(report_file, 'w') as f:
        json.dump(report_data, f, indent=2)
    for filename, lines in seen_lines.items():
        outpath = os.path.join(OUT_DIR, os.path.basename(filename) + ".txt")
        try:
            with open(filename, "r", encoding="utf-8") as f:
                all_lines = f.readlines()
            with open(outpath, "w", encoding="utf-8") as out:
                out.write(os.path.basename(filename) + "\n")
                for lineno in sorted(lines):
                    if lineno <= len(all_lines):
                        out.write(f"{lineno}: {all_lines[lineno - 1].rstrip()}\n")
        except Exception as e:
            print(f"Error writing trace file for {filename}: {e}")

sys.settrace(None)
generate_report()
print(f"Enhanced trace finished. Output saved in {OUT_DIR}")
