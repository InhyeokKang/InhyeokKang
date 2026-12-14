# Toolchain Setup

Tested on Ubuntu 24.04, gcc 13 / clang 18, Python 3.11.

## 1. OMNeT++ 5.7 (core, no IDE)

```bash
sudo apt-get install build-essential clang bison flex zlib1g-dev libxml2-dev python3
wget https://github.com/omnetpp/omnetpp/releases/download/omnetpp-5.7/omnetpp-5.7-src-linux.tgz
tar xzf omnetpp-5.7-src-linux.tgz && cd omnetpp-5.7
sed -i 's/^WITH_TKENV=yes/WITH_TKENV=no/;s/^WITH_QTENV=yes/WITH_QTENV=no/;s/^WITH_OSG=yes/WITH_OSG=no/;s/^WITH_OSGEARTH=yes/WITH_OSGEARTH=no/' configure.user
source setenv -f
./configure && make MODE=release -j$(nproc)
```

## 2. INET fork required by openDSME

```bash
git clone https://github.com/openDSME/inet.git --single-branch
cd inet && make makefiles && make MODE=release -j$(nproc)
```

## 3. This repository (inet-dsme + TaTSA)

The `src/` tree here is a modified copy of
[inet-dsme](https://github.com/openDSME/inet-dsme) with the openDSME
submodule vendored in (all TaTSA changes marked with `TaTSA` comments).

```bash
cd src
opp_makemake -f --deep -o inet-dsme -O ../out \
  -KINET_PROJ=<path-to-inet> -DINET_IMPORT \
  '-I$(INET_PROJ)/src' '-L$(INET_PROJ)/src' '-lINET$(D)'
make MODE=release -j$(nproc)
```

## 4. Run

```bash
cd simulations
# headline experiment R (3-D, shadowing, 1 channel) - recommended:
OMNETPP_ROOT=<path-to-omnetpp-5.7> INET_ROOT=<path-to-inet> ./runrev.sh $(nproc)
# earlier 16-channel campaign (adjust the two paths at the top first):
./runcampaign.sh $(nproc)
```

Every parameter value, the experiment catalogue and the full
aggregation/plotting commands are recorded in `docs/SIMULATION_SETUP.md`.

## 5. Analysis

```bash
pip3 install pandas numpy matplotlib
cd analysis
python3 aggregate.py ../simulations/results_tatsa ../results/csv
./export_convergence.sh ../simulations/results_tatsa ../results/csv/convergence_vectors.csv
python3 plot_figures.py ../results/csv ../results/figures
```

MATLAB figures (`.fig`): open MATLAB in `analysis/matlab/` and run
`make_all_figs`.
