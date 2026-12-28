%% make_figures.m
% Builds Figs. 10-17 of the TaTSA manuscript from the simulation results.
%
%   1) run the simulation (Python):   python3 run_campaign.py --runs 100 --out results
%   2) export the averages:          python3 export_figdata.py results
%   3) run this script in MATLAB from this folder.
%
% Output: figures/Figure_10_a.fig ... Figure_17_c.fig (editable MATLAB figures)
%         figures/Figure_10_a.tif ... (300 dpi)
% All numbers come from results/figdata.mat; edit the STYLE block to change the appearance.

clearvars; close all;
here = fileparts(mfilename('fullpath')); if isempty(here), here = pwd; end
S = load(fullfile(here, 'results', 'figdata.mat'));
outDir = fullfile(here, 'figures'); if ~exist(outDir, 'dir'), mkdir(outDir); end
isOctave = exist('OCTAVE_VERSION', 'builtin') ~= 0;

%% ======================== STYLE ========================================================
st.font      = 'Times New Roman';
st.fontSize  = 12;
st.lineWidth = 1.2;
st.markSize  = 6;
st.size      = [100 100 560 430];      % Figs. 10-14 and 17 (pixels)
st.sizeWide  = [100 100 1050 365];     % Figs. 15-16
st.dpi       = 300;
% Exp. 1 order: DSME, i-DSME, STREAM-E, TaTSA
c1 = [0.33 0.33 0.33; 0.85 0.33 0.10; 0.47 0.67 0.19; 0.00 0.45 0.74];
m1 = {'o', 's', '^', 'p'};
n1 = {'DSME', 'i-DSME', 'STREAM-E', 'TaTSA'};
% Exp. 2 order: TaTSA, DSME, I-ABA, Per-node Q-Learning
c2 = [0.00 0.45 0.74; 0.33 0.33 0.33; 0.85 0.33 0.10; 0.47 0.67 0.19];
m2 = {'*', 'o', 's', '^'};
n2 = {'TaTSA', 'DSME', 'I-ABA', 'Per-node Q-Learning'};
panel = {'a', 'b', 'c'};
pairs = S.pairs(:)';
Ts = S.T(:)';

%% ======================== Figs. 10-14 (Experiment 1) ===================================
spec = { ...
  % field          fig  y label                          legend    y limit
  'unusedGTS',     10, 'Number of unused GTSs',          'north',  [];
  'dropped',       11, 'Number of dropped packets',      'north',  [];
  'delay',         12, 'Average queueing delay (ms)',    'north',  [];
  'ptr',           13, 'Packet transmission ratio',      'south',  [0 1];
  'throughput',    14, 'Aggregate throughput (kbps)',    'south',  []};
for r = 1:size(spec, 1)
  Y = S.(spec{r, 1});                                   % scheme x T x pairs
  for j = 1:numel(Ts)
    f = figure('Color', 'w', 'Position', st.size);
    hold on;
    for i = 1:4
      plot(pairs, squeeze(Y(i, j, :)), ['-' m1{i}], 'Color', c1(i, :), ...
           'MarkerFaceColor', c1(i, :), 'LineWidth', st.lineWidth, 'MarkerSize', st.markSize);
    end
    hold off; grid on; box on;
    xlim([95 135]); set(gca, 'XTick', pairs);
    if isempty(spec{r, 5})
      yl = ylim; ylim([0 max(yl(2), 1)]);
    else
      ylim(spec{r, 5});
    end
    xlabel('Number of node pairs'); ylabel(spec{r, 3});
    lg = legend(n1, 'Location', spec{r, 4});
    try, set(lg, 'NumColumns', 2); catch, end
    style_axes(st);
    save_fig(f, outDir, sprintf('Figure_%d_%s', spec{r, 2}, panel{j}), st, isOctave);
  end
end

%% ======================== Figs. 15-16 (Experiment 2, per MD) ===========================
spec2 = {'initialBE', 15, 'Initial BE'; 'collisionRate', 16, 'Collision rate'};
for r = 1:size(spec2, 1)
  Y = S.(spec2{r, 1});                                  % scheme x T x MD
  md = 1:size(Y, 3);
  for j = 1:numel(Ts)
    f = figure('Color', 'w', 'Position', st.sizeWide);
    hold on;
    for i = 1:4
      plot(md, squeeze(Y(i, j, :)), ['-' m2{i}], 'Color', c2(i, :), ...
           'MarkerFaceColor', c2(i, :), 'LineWidth', 1.0, 'MarkerSize', 4);
    end
    hold off; grid on; box on;
    xlim([0 numel(md)]);
    if r == 1
      lo = min(Y(:)); hi = max(Y(:)); ylim([floor(lo * 2) / 2 - 0.2, ceil(hi * 2) / 2 + 0.2]);
    else
      ylim([0 max(0.5, ceil(max(Y(:)) * 10) / 10)]);
    end
    xlabel('\itMD\rm index'); ylabel(spec2{r, 3});
    title(sprintf('T = %d \\itMD', Ts(j)), 'FontWeight', 'normal');
    legend(n2, 'Location', 'northwest');
    style_axes(st);
    save_fig(f, outDir, sprintf('Figure_%d_%s', spec2{r, 2}, panel{j}), st, isOctave);
  end
end

%% ======================== Fig. 17 (requests and Tx attempts) ===========================
for j = 1:numel(Ts)
  f = figure('Color', 'w', 'Position', st.size);
  b = bar([S.requests(:, j) S.txAttempts(:, j)], 'grouped');
  set(b(1), 'FaceColor', [0.00 0.45 0.74]); set(b(2), 'FaceColor', [0.85 0.33 0.10]);
  grid on; box on;
  set(gca, 'XTick', 1:4, 'XTickLabel', n2);
  ylabel('Number of GTS allocation requests');
  legend({'Requests', 'Tx attempts'}, 'Location', 'northeast');
  title(sprintf('T = %d \\itMD', Ts(j)), 'FontWeight', 'normal');
  yl = ylim; ylim([0 yl(2) * 1.1]);
  style_axes(st);
  save_fig(f, outDir, sprintf('Figure_17_%s', panel{j}), st, isOctave);
end

fprintf('Figures written to %s\n', outDir);

%% ======================== helpers ======================================================
function style_axes(st)
  set(gca, 'FontName', st.font, 'FontSize', st.fontSize, 'LineWidth', 0.6);
  set(findall(gcf, '-property', 'FontName'), 'FontName', st.font);
end

function save_fig(f, outDir, name, st, isOctave)
  if ~isOctave
    savefig(f, fullfile(outDir, [name '.fig']));
    print(f, fullfile(outDir, [name '.tif']), '-dtiff', sprintf('-r%d', st.dpi));
  else
    print(f, fullfile(outDir, [name '.png']), '-dpng', '-r96');
  end
  close(f);
end
