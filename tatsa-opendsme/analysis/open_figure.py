#!/usr/bin/env python3
"""Reopen a pickled matplotlib figure for interactive editing.

Usage: python3 open_figure.py results/figures/fig_unused_gts__nodes.pickle

Once open you can edit every property (data, colors, labels, positions)
through the matplotlib GUI or the console, then save to any format.
"""

import pickle
import sys

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt

with open(sys.argv[1], "rb") as f:
    fig = pickle.load(f)

fig.canvas.manager.set_window_title(sys.argv[1])
plt.show()
