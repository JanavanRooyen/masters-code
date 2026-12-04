#!/usr/bin/env python3
"""Usage: python run_auto.py your_script.py [args...]"""
import builtins, runpy, sys
import matplotlib.pyplot as plt

YES_COUNT = 4
SHOW_SECONDS = 5          # how long each figure stays open (0 = close immediately)
answers = iter(["y"] * YES_COUNT + ["n"])

_real_show = plt.show     # keep the original; plt.pause() calls plt.show internally

def auto_show(*args, **kwargs):
    if plt.get_fignums():
        _real_show(block=False)                     # open the window(s)
        if SHOW_SECONDS > 0:
            plt.gcf().canvas.start_event_loop(SHOW_SECONDS)  # keep GUI responsive while waiting
    plt.close("all")

def auto_input(prompt=""):
    ans = next(answers)
    print(f"{prompt}{ans}", flush=True)
    return ans

plt.show = auto_show
builtins.input = auto_input

sys.argv = sys.argv[1:]          # make the target see its own argv
runpy.run_path(sys.argv[0], run_name="__main__")