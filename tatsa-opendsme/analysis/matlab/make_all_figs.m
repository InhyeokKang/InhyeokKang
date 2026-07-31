%MAKE_ALL_FIGS Build every manuscript comparison figure as an editable .fig.
%
% Reads the CSVs written by analysis/aggregate.py (results/csv/) and saves
% native MATLAB .fig files (plus PDF/PNG previews) to results/figures_matlab/.
% Open any .fig later with OPENFIG and edit data, style, and layout freely.
%
% Run from the analysis/matlab directory:
%   >> make_all_figs

csvDir = fullfile('..', '..', 'results', 'csv');
outDir = fullfile('..', '..', 'results', 'figures_matlab');
if ~exist(outDir, 'dir'); mkdir(outDir); end

metrics = { ...
    'unused_gts',        'Number of unused GTSs'; ...
    'dropped',           'Number of dropped packets'; ...
    'delay_ms',          'Average queuing delay (ms)'; ...
    'ptr',               'Packet transmission ratio'; ...
    'ap_throughput_bps', 'Aggregate throughput of aperiodic traffic (bps)'; ...
    'collisions',        'Total number of collisions'; ...
    'gts_requests',      'Number of DSME GTS Request attempts'};

sweeps = { ...
    'nodes', 'Number of node pairs'; ...
    'load',  'Mean inter-burst time of aperiodic traffic (s)'};

for s = 1:size(sweeps, 1)
    for m = 1:size(metrics, 1)
        csvFile = fullfile(csvDir, sprintf('fig_%s__%s.csv', metrics{m, 1}, sweeps{s, 1}));
        if ~exist(csvFile, 'file')
            fprintf('skip (missing): %s\n', csvFile);
            continue
        end
        fig = tatsa_plot_metric(csvFile, sweeps{s, 2}, metrics{m, 2});
        base = fullfile(outDir, sprintf('fig_%s__%s', metrics{m, 1}, sweeps{s, 1}));
        savefig(fig, [base '.fig']);
        exportgraphics(fig, [base '.pdf'], 'ContentType', 'vector');
        exportgraphics(fig, [base '.png'], 'Resolution', 300);
        close(fig);
        fprintf('wrote %s.fig\n', base);
    end
end

make_convergence_figs;
fprintf('all figures done -> %s\n', outDir);
