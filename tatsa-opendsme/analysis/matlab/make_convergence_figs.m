%MAKE_CONVERGENCE_FIGS Q-learning convergence figures (reward / BE / epsilon).
%
% Reads results/csv/convergence_vectors.csv (exported from the OMNeT++
% vector files by analysis/export_convergence.sh) and saves editable .fig
% files showing the trajectory of the coordinator's Q-learning agent over
% the beacon intervals of the TaTSA-Convergence runs.

csvDir = fullfile('..', '..', 'results', 'csv');
outDir = fullfile('..', '..', 'results', 'figures_matlab');
if ~exist(outDir, 'dir'); mkdir(outDir); end

csvFile = fullfile(csvDir, 'convergence_vectors.csv');
if ~exist(csvFile, 'file')
    fprintf('skip convergence (missing %s)\n', csvFile);
    return
end
T = readtable(csvFile);

specs = { ...
    'tatsaReward',  'fig_conv_reward',  'Reward per beacon interval',  true; ...
    'tatsaBE',      'fig_conv_be',      'Selected backoff exponent (BE)', false; ...
    'tatsaEpsilon', 'fig_conv_epsilon', 'Exploration rate \epsilon',   false};

green = [0.000 0.620 0.451];
blue  = [0.000 0.447 0.698];

for i = 1:size(specs, 1)
    S = T(strcmp(T.vector, specs{i, 1}), :);
    if isempty(S); continue; end

    fig = figure('Color', 'w', 'Units', 'centimeters', 'Position', [2 2 12.2 8]);
    ax = axes(fig); hold(ax, 'on');

    runs = unique(S.run);
    for r = 1:numel(runs)
        G = sortrows(S(strcmp(S.run, runs{r}), :), 'time');
        if numel(runs) > 1; a = 0.35; else; a = 1.0; end
        if strcmp(specs{i, 1}, 'tatsaBE')
            stairs(ax, G.time, G.value, 'Color', [green a], 'LineWidth', 1.1);
        else
            plot(ax, G.time, G.value, 'Color', [green a], 'LineWidth', 1.0);
        end
    end

    if specs{i, 4} % overlay across-run moving average
        M = groupsummary(S, 'time', 'mean', 'value');
        M = sortrows(M, 'time');
        y = movmean(M.mean_value, 10);
        plot(ax, M.time, y, 'Color', blue, 'LineWidth', 2, ...
            'DisplayName', 'moving average (10 BIs)');
        legend(ax, 'Location', 'best');
    end

    xlabel(ax, 'Simulation time (s)');
    ylabel(ax, specs{i, 3});
    grid(ax, 'on');
    ax.GridAlpha = 0.15;
    ax.FontName = 'Times New Roman';
    ax.FontSize = 11;
    ax.Box = 'on';

    base = fullfile(outDir, specs{i, 2});
    savefig(fig, [base '.fig']);
    exportgraphics(fig, [base '.pdf'], 'ContentType', 'vector');
    exportgraphics(fig, [base '.png'], 'Resolution', 300);
    close(fig);
    fprintf('wrote %s.fig\n', base);
end
