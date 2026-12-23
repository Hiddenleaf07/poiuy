import sys, os, atexit, subprocess

APP_DIR = "/media/remuru/new/pkscreener/pkscreener"
TARGET_FILE = os.path.join(APP_DIR, "pkscreenercli.py")
OUT_DIR = "/media/remuru/new/pkscreener/runtime_trace_output"

os.makedirs(OUT_DIR, exist_ok=True)

# Keep track of collected lines per file
seen = {}

def trace_lines(frame, event, arg):
    if event != "line":
        return trace_lines
    filename = os.path.abspath(frame.f_code.co_filename)
    if not filename.startswith(os.path.abspath(APP_DIR)):
        return trace_lines

    lineno = frame.f_lineno
    if filename not in seen:
        seen[filename] = {}

    if lineno not in seen[filename]:
        with open(filename, "r", encoding="utf-8") as f:
            lines = f.readlines()
        line_text = lines[lineno - 1].rstrip()
        seen[filename][lineno] = line_text

    return trace_lines

def dump_traces():
    for filename, lines in seen.items():
        outpath = os.path.join(OUT_DIR, os.path.basename(filename) + ".txt")
        with open(outpath, "w", encoding="utf-8") as out:
            out.write(os.path.basename(filename) + "\n")
            for lineno, text in sorted(lines.items()):
                out.write(f"{lineno}: {text}\n")

atexit.register(dump_traces)

sys.settrace(trace_lines)

# Run the target script with your args
cmd = [
    sys.executable, TARGET_FILE,
    "--systemlaunched", "-a", "y", "-e", "-o", "X:4:27:"
]
subprocess.run(cmd)

print(f"Trace finished. Output saved in {OUT_DIR}")
