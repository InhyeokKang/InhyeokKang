%MAKE_REV_FIGS Build the experiment-R comparison figures as editable .fig.
%
% Experiment R is the reviewer-compliant validated operating point: 3-D
% deployment (15 x 15 x 3 m), log-normal shadowing (alpha 2.4, sigma 6 dB),
% one usable channel (GTS pool 14 slots/MD), SO/MO/BO = 4/5/6, 20 Tx-Rx
% pairs, P = 0.2 aperiodic events, 10 seeds.
%
% Reads results/csv/rev_summary.csv (one row per scheme x seed) and saves,
% per manuscript metric, a grouped bar chart (mean +/- std over seeds) as a
% native MATLAB .fig plus PDF/PNG previews in results/figures_matlab/.
% Open any .fig later with OPENFIG and edit data, style, and layout freely.
%
% Run from the analysis/matlab directory:
%   >> make_rev_figs

csvFile = fullfile('..', '..', 'results', 'csv', 'rev_summary.csv');
outDir = fullfile('..', '..', 'results', 'figures_matlab');
if ~exist(outDir, 'dir'); mkdir(outDir); end

T = readtable(csvFile);

schemes = {'Legacy', 'Legacy DSME', [0 114 178]/255; ...
           'TPS',    'TPS',         [230 159 0]/255; ...
           'TaTSA',  'TaTSA (proposed)', [0 158 115]/255};

metrics = { ...
    'unused_gts',   'Number of unused GTSs',                              1; ...
    'dropped_ap',   'Number of dropped packets',                          1; ...
    'delay_ms_ap',  'Average queuing delay (s)',                          1e-3; ...
    'ptr_ap',       'Packet transmission ratio',                          1; ...
    'thr_ap_bps',   'Aggregate throughput of aperiodic traffic (bps)',    1; ...
    'collisions',   'Total number of collisions (x1000)',                 1e-3; ...
    'gts_requests', 'Number of DSME GTS Request attempts (x1000)',        1e-3};

for m = 1:size(metrics, 1)
    fig = figure('Color', 'w', 'Units', 'inches', 'Position', [1 1 4.6 3.6]);
    ax = axes(fig); hold(ax, 'on');
    for s = 1:size(schemes, 1)
        vals = T.(metrics{m, 1})(strcmp(T.scheme, schemes{s, 1})) * metrics{m, 3};
        bar(ax, s, mean(vals), 0.62, 'FaceColor', schemes{s, 3}, ...
            'EdgeColor', 'k', 'LineWidth', 0.7);
        errorbar(ax, s, mean(vals), std(vals), 'k', 'LineWidth', 1.0, ...
            'CapSize', 8);
    end
    set(ax, 'XTick', 1:size(schemes, 1), 'XTickLabel', schemes(:, 2), ...
        'FontName', 'Times New Roman', 'FontSize', 11, 'Box', 'on', ...
        'YGrid', 'on', 'GridLineStyle', ':');
    ylabel(ax, metrics{m, 2}, 'FontSize', 12);
    base = fullfile(outDir, sprintf('fig_rev_%s', metrics{m, 1}));
    savefig(fig, [base '.fig']);
    exportgraphics(fig, [base '.pdf'], 'ContentType', 'vector');
    exportgraphics(fig, [base '.png'], 'Resolution', 300);
    close(fig);
    fprintf('wrote %s.fig\n', base);
end

% scalability sweep over the number of pairs (10..40) - reuses the shared
% line-plot helper on the wide CSVs written by analysis/plot_rev.py
csvDir = fullfile('..', '..', 'results', 'csv');
for m = 1:size(metrics, 1)
    csvFile = fullfile(csvDir, sprintf('fig_rev_%s__pairs.csv', metrics{m, 1}));
    if ~exist(csvFile, 'file')
        fprintf('skip (missing): %s\n', csvFile);
        continue
    end
    fig = tatsa_plot_metric(csvFile, 'Number of node pairs', metrics{m, 2});
    base = fullfile(outDir, sprintf('fig_rev_%s__pairs', metrics{m, 1}));
    savefig(fig, [base '.fig']);
    exportgraphics(fig, [base '.pdf'], 'ContentType', 'vector');
    exportgraphics(fig, [base '.png'], 'Resolution', 300);
    close(fig);
    fprintf('wrote %s.fig\n', base);
end
