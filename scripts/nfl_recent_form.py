"""Descriptive last-five-games form, published beside DEPI and never used by it.

Each game's passing and designed-rushing efficiency is adjusted for venue and for
the opponent's current DEPI unit ratings, then converted to points with the frozen
DEPI coefficients. Recent games are compared with the same team's earlier games.
There is no preseason prior, recency decay or shrinkage inside either window, so
values are more extreme than DEPI points and must not be compared with them.

A 2019-2026 study found no forecast gain from adding this signal to DEPI, so it
must not enter strengths, ranks or spreads. See NFL_MODEL.md.
"""
import numpy as np
import pandas as pd

RECENT_GAMES = 5
MIN_EARLIER_GAMES = 3
PHASES = {'dropback': 'pass', 'designed_run': 'run'}
METRICS = [('stable_epa', ''), ('stable_success', '_success')]


def adjusted_plays(plays, ratings):
    """Opponent- and venue-adjusted weighted sums per team, week and unit."""
    frames = []
    for phase, unit in PHASES.items():
        rows = plays[plays.phase == phase].copy()
        venue = rows.venue - np.average(rows.venue, weights=rows.weight)
        for column, suffix in METRICS:
            offense = rows.posteam.map(ratings[f'{unit}{suffix}_offense'])
            defense = rows.defteam.map(ratings[f'{unit}{suffix}_defense'])
            unexplained = rows[column] - offense + defense
            average = np.average(unexplained, weights=rows.weight)
            spread = (rows.weight * venue ** 2).sum()
            effect = (rows.weight * venue * (unexplained - average)).sum() / spread if spread > 0 else 0.
            neutral = rows[column] - average - effect * venue
            rows['offense' + suffix] = (neutral + defense) * rows.weight
            rows['defense' + suffix] = (offense - neutral) * rows.weight
        for side, name in [('posteam', 'offense'), ('defteam', 'defense')]:
            grouped = rows.groupby([side, 'week'])[[name, name + '_success', 'weight']].sum().reset_index()
            grouped.columns = ['team', 'week', 'epa', 'success', 'weight']
            frames.append(grouped.assign(unit=f'{unit}_{name}', side=name))
    return pd.concat(frames, ignore_index=True)


def window_points(adjusted, special, coefficients, keep, teams):
    """League-centered offense, defense and special-teams points for (team, week) pairs."""
    points = pd.DataFrame(0., index=teams, columns=['offense', 'defense', 'st'])
    selected = adjusted[[key in keep for key in zip(adjusted.team, adjusted.week)]]
    for (unit, side), rows in selected.groupby(['unit', 'side']):
        total = rows.groupby('team')[['epa', 'success', 'weight']].sum().reindex(teams)
        success = coefficients[unit.replace('_', '_success_')]
        points[side] += (coefficients[unit] * total.epa + success * total.success) / total.weight
    kicks = special[[key in keep for key in zip(special.team, special.week)]]
    points['st'] = coefficients['st'] * kicks.groupby('team').value.mean().reindex(teams)
    return points - points.mean()


def recent_form(plays, special_values, games, ratings, coefficients, cutoff,
                window=RECENT_GAMES, minimum_earlier=MIN_EARLIER_GAMES):
    """Return {team: form} through `cutoff`, or {} until every team has enough games."""
    teams = list(ratings.index)
    plays, games = plays[plays.week <= cutoff], games[games.week <= cutoff]
    sides = pd.concat([games[['game_id', 'week', side + '_team', side + '_qb_name']].set_axis(
        ['game_id', 'week', 'team', 'qb'], axis=1) for side in ('home', 'away')]).sort_values('week')
    weeks = {team: list(sides[sides.team == team].week) for team in teams}
    if min(map(len, weeks.values())) < window + minimum_earlier:
        return {}
    special = sides.merge(special_values[['game_id', 'team', 'value']], how='left', on=['game_id', 'team'])
    special['value'] = special.value.fillna(0.)
    adjusted = adjusted_plays(plays, ratings)
    recent = window_points(adjusted, special, coefficients, {(t, w) for t in teams for w in weeks[t][-window:]}, teams)
    earlier = window_points(adjusted, special, coefficients, {(t, w) for t in teams for w in weeks[t][:-window]}, teams)
    if not np.isfinite(recent.to_numpy()).all() or not np.isfinite(earlier.to_numpy()).all():
        raise ValueError('Recent form is missing plays for a completed game')
    change = recent - earlier
    ranks = recent.sum(axis=1).rank(method='first', ascending=False).astype(int)
    result = {}
    for team in teams:
        starters = sides[(sides.team == team) & sides.week.isin(weeks[team][-window:])].qb.dropna()
        result[team] = {'rank': int(ranks[team]), 'points': float(recent.loc[team].sum()),
                        'shift': float(change.loc[team].sum()), 'earlier_points': float(earlier.loc[team].sum()),
                        'games': window, 'earlier_games': len(weeks[team]) - window,
                        'offense_shift': float(change.offense[team]), 'defense_shift': float(change.defense[team]),
                        'st_shift': float(change.st[team]),
                        'starters': [{'name': str(name), 'games': int((starters == name).sum())}
                                     for name in dict.fromkeys(starters)]}
    return result


def attach_recent_form(teams, form):
    """Add display fields only; DEPI points, ranks and forecasts are left untouched."""
    for team in teams:
        values = form.get(team['abbr'])
        team['recent_rank'] = values['rank'] if values else None
        team['recent_shift'] = values['shift'] if values else None
        team['recent_form'] = values
