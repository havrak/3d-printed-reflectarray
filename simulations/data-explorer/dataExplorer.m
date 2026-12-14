% ---- Question A: phase range on the major axis for different pillar heights ----
function dataExplorer()

dirpath = '../data/pillar/later_simulations/elipse_pillar_p_ratio_0.4_per_4_part_4';   % <-- edit
f0      = 30;                   % GHz
lambda0 = 300/f0;               % mm
clearance = 0.2;                % mm - Clearance around geometrical feature

mag_floor_dB = -1.0;             % |S| floor for usable points
slope_max    = 500;              % deg/mm slope guard (resonance)
resid_max    = 0.05;             % eigenbasis validity

cfg = load_touchstone_tree(dirpath, f0);        % new(dirpath, f0);

% swept parameter names, discovered from the data (everything but 'a')
all_params = {'ratio', 'epsilon_r', 'H_pillar', 'P_ratio'};
params = all_params(cellfun(@(p) has_field(cfg, p), all_params));



S = build_struct(cfg, params, lambda0, clearance);
fprintf("dataExplored: starting GUI creation");

% ---- figure + root grid -----------------------------------------
fig = uifigure('Name', 'Question Ay - phase explorer', ...
    'Position', [100 100 1150 820]);        % taller: three stacked plots

root = uigridlayout(fig, [3 2]);
root.ColumnWidth = {300, '1x'};
root.RowHeight   = {'3x', '1x', '1x'};      % phase dominant, two thin strips
root.Padding     = [10 10 10 10];
root.ColumnSpacing = 10;
root.RowSpacing    = 6;

% ---- sidebar (spans all three plot rows) ------------------------
nb = numel(params);
side = uigridlayout(root, [nb + 5, 3]);     % nb params + 4 controls + textarea
side.Layout.Row = [1 3];                    % <-- was [1 2]
side.Layout.Column = 1;
side.ColumnWidth = {70, '1x', 45};
side.RowHeight   = [repmat({70}, 1, nb), {30, 30, 30, 30, '1x'}];
side.Padding     = [0 0 0 0];
side.RowSpacing  = 6;

controls = struct();
for k = 1:nb
    p = params{k};

    lbl = uilabel(side, 'Text', p);
    lbl.Layout.Row = k;  lbl.Layout.Column = 1;

    controls.(p).list = uilistbox(side, ...
        'Items', compose('%g', S.vals.(p)), ...
        'ItemsData', S.vals.(p), ...
        'Multiselect', 'on');
    controls.(p).list.Layout.Row = k;  controls.(p).list.Layout.Column = 2;

    controls.(p).fix = uicheckbox(side, 'Text', 'fix', ...
        'Value', 0, 'ValueChangedFcn', @(~,~) refreshWrapper());
    controls.(p).fix.Layout.Row = k;  controls.(p).fix.Layout.Column = 3;
end

% ---- checkboxes -------------------------------------------------
controls.showMinor = uicheckbox(side, ...
    'Text', 'Show minor axis', ...
    'Value', 1, 'ValueChangedFcn', @(~,~) refreshWrapper());
controls.showMinor.Layout.Row = nb + 1;
controls.showMinor.Layout.Column = [1 3];

controls.zeroPhase = uicheckbox(side, ...
    'Text', 'Zero phase at first point', ...
    'Value', 1, 'ValueChangedFcn', @(~,~) refreshWrapper());
controls.zeroPhase.Layout.Row = nb + 2;
controls.zeroPhase.Layout.Column = [1 3];

% ---- buttons ----------------------------------------------------
btn = uibutton(side, 'Text', 'Refresh / print stats', ...
    'ButtonPushedFcn', @(~,~) refreshWrapper());
btn.Layout.Row = nb + 3;
btn.Layout.Column = [1 3];

btnExport = uibutton(side, 'Text', 'Export figures', ...
    'ButtonPushedFcn', @(~,~) export_figures());
btnExport.Layout.Row = nb + 4;
btnExport.Layout.Column = [1 3];

% ---- text area (absorbs remaining sidebar height) ----------------
txt = uitextarea(side, ...
    'Editable', 'off', ...
    'FontName', 'Consolas', ...
    'FontSize', 10, ...
    'Value', {'(no data yet)'});
txt.Layout.Row = nb + 5;
txt.Layout.Column = [1 3];

% ---- three stacked plots ----------------------------------------
ax = uiaxes(root);
ax.Layout.Row = 1;  ax.Layout.Column = 2;
xlabel(ax, 'a (mm)'); ylabel(ax, 'Phase delay (deg)');
title(ax, 'Phase vs a'); grid(ax, 'on'); hold(ax, 'on');

axm = uiaxes(root);
axm.Layout.Row = 2; axm.Layout.Column = 2;
xlabel(axm, 'a (mm)'); ylabel(axm, '|S| (dB)');
title(axm, 'Reflected magnitude'); grid(axm, 'on'); hold(axm, 'on');

axr = uiaxes(root);
axr.Layout.Row = 3; axr.Layout.Column = 2;
xlabel(axr, 'a (mm)'); ylabel(axr, '\Delta\phi = \phi_{minor} - \phi_{major} (deg)');
title(axr, 'Phase difference vs a'); grid(axr, 'on'); hold(axr, 'on');

lastPlot = struct('aa', {}, 'pm', {}, 'pn', {}, 'mm', {}, 'mn', {}, ...
    'rs', {}, 'lbl', {}, 'keep', {});



fprintf("dataExplorer: calling drawnow");
drawnow;
fprintf("dataExplorer: finished drawnow");

refreshWrapper();

% ----------  refresh  --------------------------------
    function refreshWrapper()
        persistent busyRefresh
        if ~isempty(busyRefresh) && busyRefresh
            return
        end
        busyRefresh = true;
        try
            refresh();          % the actual work in a helper
        catch ME
            busyRefresh = false;
            rethrow(ME);
        end
        busyRefresh = false;
    end

    function refresh()
        fprintf('refresh: executing refresh\n');
        update_availability();
        fixed = struct(); free = {};
        for kk = 1:nb
            p   = params{kk};
            sel = get(controls.(p).list, 'Value');   % ItemsData -> numeric
            if isempty(sel)
                sel = get(controls.(p).list, 'ItemsData');
            end
            if get(controls.(p).fix, 'Value')
                fixed.(p) = sel;
            else
                free{end+1} = p; %#ok<AGROW>
            end
        end

        if numel(free) > 1
            title(ax, sprintf('Too many free params (%s). Fix all but one.', ...
                strjoin(free, ', ')));
            return
        end

        mask = true(size(S.a));
        fn = fieldnames(fixed);
        for kk = 1:numel(fn)
            p = fn{kk};
            mask = mask & ismember(S.(p), fixed.(p));
        end

        sel = find(mask);
        if isempty(sel)
            title(ax, 'No configurations match the selection.');
            return
        end

        if isempty(free)
            groups = {sel}; glabel = {''};
        else
            p = free{1};
            gvals = unique(S.(p)(sel));
            groups = cell(1, numel(gvals));
            glabel = cell(1, numel(gvals));
            for g = 1:numel(gvals)
                groups{g} = sel(S.(p)(sel) == gvals(g));
                glabel{g} = sprintf('%s=%g', p, gvals(g));
            end
        end
        fprintf('refresh: starting plotting\n');
        % ----------  draw  ----------
        delete(allchild(ax));
        delete(allchild(axm));
        delete(allchild(axr));
        legend(ax,  'off');
        legend(axm, 'off');
        legend(axr, 'off');

        hold(ax,  'on');
        hold(axm, 'on');
        hold(axr, 'on');

        lastPlot = struct('aa', {}, 'pm', {}, 'pn', {}, 'mm', {}, 'mn', {}, ...
            'rs', {}, 'dp', {}, 'lbl', {}, 'keep', {});
        stats   = [];
        colors  = lines(max(numel(groups), 1));
        xminAll = inf;  xmaxAll = -inf;
        residWorst = -inf;

        yline(axm, mag_floor_dB, '--', 'floor', 'HandleVisibility', 'off');
        yline(axr, 90, '--', 'target 90 deg', 'HandleVisibility', 'off');

        for g = 1:numel(groups)
            idx = groups{g};
            [aa, so] = sort(S.a(idx));
            idx = idx(so);

            phi_major = S.phi_major(idx);
            phi_minor = S.phi_minor(idx);
            mag_major = S.mag_major(idx);
            mag_minor = S.mag_minor(idx);
            resid     = S.resid(idx);


            xminAll = min(xminAll, min(aa));
            xmaxAll = max(xmaxAll, max(aa));

            % wrapped copy for the mask / arc statistics (wrap-safe)
            phi_major_w = mod(phi_major, 360);

            % unwrapped copy for display
            pm_u = unwrap(deg2rad(phi_major)) * 180/pi;
            pn_u = unwrap(deg2rad(phi_minor)) * 180/pi;
            if get(controls.zeroPhase, 'Value')
                pm_u = pm_u - pm_u(1);
                pn_u = pn_u - pn_u(1);
            end

            keep = usable_mask(aa, phi_major_w, mag_major, resid, ...
                mag_floor_dB, slope_max, resid_max);

            mag_major_dB = 20*log10(max(mag_major, eps));
            mag_minor_dB = 20*log10(max(mag_minor, eps));
            resid_dB     = 20*log10(max(resid,     eps));

            single = (numel(groups) == 1) && get(controls.showMinor, 'Value');

            % ---- phase ----
            plot(ax, aa, pm_u, '-o', 'Color', colors(g,:), ...
                'LineWidth', 1.3, 'DisplayName', glabel{g});
            if single
                plot(ax, aa, pn_u, '-s', 'Color', [0.6 0.6 0.6], ...
                    'LineWidth', 1.1, 'DisplayName', 'minor');
            end
            plot(ax, aa(keep), pm_u(keep), 'o', 'MarkerSize', 8, ...
                'MarkerEdgeColor', 'r', 'HandleVisibility', 'off');

            % ---- magnitude ----
            plot(axm, aa, mag_major_dB, '-o', 'Color', colors(g,:), ...
                'LineWidth', 1.2, 'DisplayName', glabel{g});
            if single
                plot(axm, aa, mag_minor_dB, '-s', 'Color', [0.6 0.6 0.6], ...
                    'LineWidth', 1.1, 'DisplayName', 'minor');
            end

            % ---- phase difference vs a ----
            % Shared x-axis with the panels above, so the geometry where the
            % quadrature condition occurs is read off directly.  Note dphi is
            % not monotonic in 'a' (it peaks then falls), which the locus
            % representation would have hidden by retracing itself.
            dphi_mod = mod(phi_minor - phi_major, 360);
            plot(axr, aa, dphi_mod, '-d', 'Color', colors(g,:), ...
                'LineWidth', 1.2, 'DisplayName', glabel{g});
            plot(axr, aa(keep), dphi_mod(keep), 'o', 'MarkerSize', 7, ...
                'MarkerEdgeColor', 'r', 'HandleVisibility', 'off');

            % ---- export cache ----
            lastPlot(g).aa   = aa;
            lastPlot(g).pm   = pm_u;
            lastPlot(g).pn   = pn_u;
            lastPlot(g).mm   = mag_major_dB;
            lastPlot(g).mn   = mag_minor_dB;
            lastPlot(g).rs   = resid_dB;
            lastPlot(g).dp   = dphi_mod;
            lastPlot(g).keep = keep;
            lastPlot(g).lbl  = glabel{g};

            % track the worst eigenbasis residual for the text-area warning
            residWorst = max(residWorst, 20*log10(max(max(resid), eps)));

            [arc, lo, hi, run_txt] = largest_usable_run(aa, phi_major_w, keep);
            stats(end+1, :) = [g, arc, lo, hi, ...
                mean(mod(phi_minor(keep) - phi_major(keep), 360))]; %#ok<AGROW>
        end

        % ---- decorations, applied once after all groups ----
        if isfinite(xminAll) && isfinite(xmaxAll)
            xlim(ax,  [xminAll xmaxAll]);
            xlim(axm, [xminAll xmaxAll]);
            xlim(axr, [xminAll xmaxAll]);
        end
        ylim(axr, [0 360]);

        lg = legend(ax,  'Location', 'southwest'); lg.Interpreter = 'none';
        %lg = legend(axm, 'Location', 'southwest'); lg.Interpreter = 'none';
        %lg = legend(axr, 'Location', 'northwest'); lg.Interpreter = 'none';

        title(ax, 'Phase vs a  (red circles = usable points)');

        % ----------  statistics (text area + console)  ----------

        fprintf('refresh: writing stats\n');
        statsConsoleText = {};
        statsConsoleText{end+1} = '===== selection =====';

        fn = fieldnames(fixed);
        for kk = 1:numel(fn)
            statsConsoleText{end+1} = sprintf('fixed %-10s = %s', ...
                fn{kk}, mat2str(fixed.(fn{kk})));
        end
        if ~isempty(free)
            statsConsoleText{end+1} = sprintf('free  %s', free{1});
        else
            statsConsoleText{end+1} = 'all fixed (single curve)';
        end
        statsConsoleText{end+1} = '';

        statsConsoleText{end+1} = sprintf('%-16s %8s  %-13s %8s', ...
            'group','arc','span','dphi');
        statsConsoleText{end+1} = repmat('-', 1, 50);

        if ~isempty(stats)
            statsSorted = sortrows(stats, -2);        % longest arc first
            for r = 1:size(statsSorted,1)
                g = statsSorted(r,1);
                if g >= 1 && g <= numel(glabel)
                    lbl = glabel{g};
                else
                    lbl = sprintf('group %g', g);
                end
                statsConsoleText{end+1} = sprintf('%-16s %8.1f  %-13s %8.1f', ...
                    lbl, statsSorted(r,2), ...
                    sprintf('%.0f-%.0f', statsSorted(r,3), statsSorted(r,4)), ...
                    statsSorted(r,5));
            end

            if size(statsSorted,1) > 1
                gb = statsSorted(1,1);
                if gb >= 1 && gb <= numel(glabel)
                    lbl = glabel{gb};
                else
                    lbl = sprintf('group %g', gb);
                end
                statsConsoleText{end+1} = '';
                statsConsoleText{end+1} = sprintf('Longest usable arc: %.1f deg  (%s)', ...
                    statsSorted(1,2), lbl);
                statsConsoleText{end+1} = sprintf('Pass A (>= 300 deg): %d', ...
                    statsSorted(1,2) >= 300);
            end
        else
            statsConsoleText{end+1} = '(no usable data)';
        end

        % ---- eigenbasis validation warning ----
        % principal_phases() only separates the two axes cleanly when the
        % rotated 2x2 matrix diagonalises; a large residual means the 45 deg
        % basis is wrong for these points and their phases should be distrusted.
        resid_warn_dB = -60; 
        if residWorst > resid_warn_dB
            statsConsoleText{end+1} = '';
            statsConsoleText{end+1} = sprintf( ...
                'WARNING: eigenbasis residual reaches %.0f dB (limit %.0f dB)', ...
                residWorst, resid_warn_dB);
            statsConsoleText{end+1} = '  Phases at those points are unreliable.';
        end

        txt.Value = statsConsoleText;

        for k = 1:numel(statsConsoleText)
            fprintf('%s\n', statsConsoleText{k});
        end
        fprintf('refresh: Imposing limits\n');
        xl = xlim(ax);
        xlim(axm, xl);
        % drawnow;
        fprintf('refresh: finished refresh\n');
    end

    function export_figures()
        figW = 800;  figH = 600;      % export size variables
        res  = 300;

        % ---------- export the phase + magnitude figure ----------
        f = figure('Visible', 'off', 'Units', 'pixels', ...
            'Position', [100 100 figW figH], 'Color', 'w');

        % re-draw the current phase data on the temp figure
        axE = subplot(2,1,1);
        hold(axE, 'on'); grid(axE, 'on');
        plot_phase_into(axE);          % helper that replays the curves
        ylabel(axE, 'Phase delay (deg)');
        title(axE, 'Phase vs a');

        axM = subplot(2,1,2);
        hold(axM, 'on'); grid(axM, 'on');
        plot_mag_into(axM);            % helper that replays magnitudes
        xlabel(axM, 'a (mm)');
        ylabel(axM, '|S| (dB)');

        % legend east of the plot
        lg = legend(axE, 'Location', 'eastoutside');
        lg.Interpreter = 'none';

        set(gca, 'FontSize', 18);
        axis(axE, 'tight'); axis(axM, 'tight');

        exportgraphics(f, 'phase_export.eps', 'Resolution', res, ...
            'ContentType', 'vector');
        close(f);

        fprintf('Exported phase_export.eps (%dx%d, %d dpi)\n', ...
            figW, figH, res);


        function plot_phase_into(axE)
            colors = lines(max(numel(lastPlot), 1));
            for g = 1:numel(lastPlot)
                plot(axE, lastPlot(g).aa, lastPlot(g).pm, '-o', ...
                    'Color', colors(g,:), 'LineWidth', 1.5, ...
                    'DisplayName', lastPlot(g).lbl);
                % usable points
                plot(axE, lastPlot(g).aa(lastPlot(g).keep), ...
                    lastPlot(g).pm(lastPlot(g).keep), 'o', ...
                    'MarkerSize', 9, 'MarkerEdgeColor', 'r');
            end
        end

        function plot_mag_into(axM)
            colors = lines(max(numel(lastPlot), 1));
            for g = 1:numel(lastPlot)
                plot(axM, lastPlot(g).aa, lastPlot(g).mm, '-o', ...
                    'Color', colors(g,:), 'LineWidth', 1.5, ...
                    'DisplayName', lastPlot(g).lbl);
            end
            yline(axM, mag_floor_dB, '--');
        end
    end

    function update_availability()
        % which params are currently fixed, and to what
        fixedNames = {};
        fixedVals  = {};
        for kk = 1:nb
            p = params{kk};
            if get(controls.(p).fix, 'Value')
                sel = get(controls.(p).list, 'Value');
                if ~isempty(sel)
                    fixedNames{end+1} = p;      %#ok<AGROW>
                    fixedVals{end+1}  = sel;    %#ok<AGROW>
                end
            end
        end

        for kk = 1:nb
            p = params{kk};
            isFixed = strcmp(p, fixedNames);

            % constraints = all fixed params EXCEPT p itself
            mask = true(size(S.a));
            for c = 1:numel(fixedNames)
                if ~strcmp(fixedNames{c}, p)
                    mask = mask & ismember(S.(fixedNames{c}), fixedVals{c});
                end
            end

            avail = unique(S.(p)(mask));

            % remember the current selection, keep only still-valid entries
            cur = get(controls.(p).list, 'Value');
            if isempty(cur), cur = get(controls.(p).list, 'ItemsData'); end
            cur = cur(ismember(cur, avail));
            if isempty(cur) && ~isempty(avail)
                cur = avail(1);   % fall back to first available
            end

            % repopulate the listbox
            controls.(p).list.Items     = compose('%g', avail);
            controls.(p).list.ItemsData = avail;
            if ~isempty(cur)
                controls.(p).list.Value = cur;
            end
        end
    end
end

function tf = has_field(cfg, name)
tf = isfield(cfg, name) && any(~isnan([cfg.(name)]));
end

function S = build_struct(cfg, params, lam0, clearance)

% ---- fit check on the raw config list ----
a_all    = [cfg.a].';
ratio_all= [cfg.ratio].';
if isfield(cfg, 'P_ratio') && any(~isnan([cfg.P_ratio]))
    P_all = [cfg.P_ratio].' * lam0;
else
    P_all = repmat(lam0/2, numel(cfg), 1);
end

b_all    = a_all ./ ratio_all;
half_ext = sqrt((a_all.^2 + b_all.^2) / 2);   % 45-deg bounding box
fits     = half_ext <= (P_all/2 - clearance);

fprintf('build_struct: %d of %d configs fail the fit check (removed)\n', ...
    nnz(~fits), numel(fits));

cfg = cfg(fits);                  % <-- drop violating configs here

% ---- everything below operates on the filtered list ----
S.a = [cfg.a].';
for k = 1:numel(params)
    S.(params{k}) = [cfg.(params{k})].';
end

S.theta_star = zeros(numel(cfg),1);
S.phi_major = zeros(numel(cfg),1);
S.phi_minor = zeros(numel(cfg),1);
S.resid     = zeros(numel(cfg),1);
S.mag_major = zeros(numel(cfg),1);
S.mag_minor = zeros(numel(cfg),1);
fprintf('build_struct: executing matrix rotation\n');
for i = 1:numel(cfg)
    [theta_star, pm, pn, mm, mn, rs] = principal_phases(cfg(i).S11, cfg(i).S22, cfg(i).S12, cfg(i).S21);
    S.theta_star(i) = theta_star;
    S.phi_major(i) = pm;
    S.phi_minor(i) = pn;
    S.resid(i)     = rs;
    S.mag_major(i) = mm;
    S.mag_minor(i) = mn;
    % disp(theta_star); % for our UC this should be at 45 degrees
end

% ---- rebuild available values from the surviving configs ----
S.vals = struct();
for k = 1:numel(params)
    S.vals.(params{k}) = unique(S.(params{k}));
end
fprintf('build_struct: struct created\n');
end