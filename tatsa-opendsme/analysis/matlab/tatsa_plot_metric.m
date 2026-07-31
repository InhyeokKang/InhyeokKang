function fig = tatsa_plot_metric(csvFile, xLabelText, yLabelText)
%TATSA_PLOT_METRIC Plot one comparison figure from an aggregated CSV.
%   FIG = TATSA_PLOT_METRIC(CSVFILE, XLABEL, YLABEL) reads a
%   fig_<metric>__<sweep>.csv produced by analysis/aggregate.py and draws
%   Legacy DSME / TPS / TaTSA with error bars (std over repetitions).
%
%   The returned figure is a plain MATLAB figure: every property (data,
%   colors, markers, axis limits, annotations) can be edited interactively
%   and saved with SAVEFIG.

T = readtable(csvFile);
x = T{:, 1};

% fixed scheme identity (CVD-safe Okabe-Ito subset)
schemes = { ...
    'Legacy', 'Legacy DSME',      [0.000 0.447 0.698], 'o', '--'; ...
    'TPS',    'TPS',              [0.902 0.624 0.000], 's', '-.'; ...
    'TaTSA',  'TaTSA (proposed)', [0.000 0.620 0.451], '^', '-'};

fig = figure('Color', 'w', 'Units', 'centimeters', 'Position', [2 2 12.2 9.2]);
ax = axes(fig); hold(ax, 'on');

for k = 1:size(schemes, 1)
    meanCol = [schemes{k, 1} '_mean'];
    stdCol  = [schemes{k, 1} '_std'];
    if ~ismember(meanCol, T.Properties.VariableNames)
        continue
    end
    y = T.(meanCol);
    if ismember(stdCol, T.Properties.VariableNames)
        e = T.(stdCol);
    else
        e = zeros(size(y));
    end
    errorbar(ax, x, y, e, ...
        'DisplayName', schemes{k, 2}, ...
        'Color', schemes{k, 3}, ...
        'Marker', schemes{k, 4}, ...
        'LineStyle', schemes{k, 5}, ...
        'LineWidth', 1.4, ...
        'MarkerSize', 7, ...
        'MarkerFaceColor', 'w', ...
        'CapSize', 4);
end

xlabel(ax, xLabelText);
ylabel(ax, yLabelText);
xticks(ax, x);
grid(ax, 'on');
ax.GridAlpha = 0.15;
ax.FontName = 'Times New Roman';
ax.FontSize = 11;
ax.Box = 'on';
legend(ax, 'Location', 'best');
end
