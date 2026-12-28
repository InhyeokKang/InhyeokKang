TaTSA manuscript simulation (slot-level, Python)

Files
  tatsa_sim.py        simulator (DSME frame, CSMA/CA, GTS handshake, 4 allocation + 4 backoff schemes)
                      all values not stated in the manuscript are in DEFAULTS
  run_campaign.py     runs Exp 1 (Figs. 10-14) and Exp 2 (Figs. 15-17, Tables 3-5)
  export_figdata.py   averages -> results/figdata.mat, fig_values.csv, exp2_tables.csv
  make_figures.m      MATLAB: builds figures/Figure_10_a.fig ... Figure_17_c.fig (+ 300 dpi tif)
  preview_figures.py  PNG previews of the same figures
  summarize.py        prints mean values per figure

Run
  python3 run_campaign.py --runs 100 --out results     (about 12 min on 4 cores)
  python3 export_figdata.py results
  MATLAB: run make_figures.m in this folder

TaTSA temporary GTS: released at the start of the next MD whether or not it was used.
Requires: Python 3, numpy, scipy, pandas, matplotlib.
