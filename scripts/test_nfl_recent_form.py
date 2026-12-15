"""Recent form must describe recent play without touching DEPI."""
from copy import deepcopy
import unittest
import pandas as pd
from nfl_recent_form import attach_recent_form, recent_form

TEAMS = ['AAA', 'BBB', 'CCC', 'DDD']
UNITS = ['pass_offense', 'pass_defense', 'run_offense', 'run_defense',
         'pass_success_offense', 'pass_success_defense', 'run_success_offense', 'run_success_defense']
COEFFICIENTS = {**{unit: 10. for unit in UNITS}, 'st': 1.}


def season(weeks=8, improved=None, start=4):
    """Round robin; `improved` gains 0.5 EPA per offensive play from week `start`."""
    rounds = [[('AAA', 'BBB'), ('CCC', 'DDD')], [('AAA', 'CCC'), ('DDD', 'BBB')], [('DDD', 'AAA'), ('BBB', 'CCC')]]
    games, plays, special = [], [], []
    for week in range(1, weeks + 1):
        for home, away in rounds[week % 3]:
            game = f'{week}-{away}-{home}'
            games.append({'game_id': game, 'week': week, 'home_team': home, 'away_team': away,
                          'home_qb_name': home + ' QB', 'away_qb_name': away + (' Backup' if week == weeks else ' QB')})
            for offense, defense, venue in [(home, away, 1.), (away, home, -1.)]:
                special.append({'game_id': game, 'team': offense, 'week': week, 'value': 0.})
                for phase in ('dropback', 'designed_run'):
                    epa = .5 if offense == improved and week >= start else 0.
                    plays.append({'week': week, 'posteam': offense, 'defteam': defense, 'phase': phase, 'venue': venue,
                                  'weight': 30., 'stable_epa': epa, 'stable_success': 0.})
    ratings = pd.DataFrame(0., index=TEAMS, columns=UNITS)
    return pd.DataFrame(plays), pd.DataFrame(special), pd.DataFrame(games), ratings


class RecentFormTests(unittest.TestCase):
    def form(self, cutoff=8, ratings=None, **kwargs):
        plays, special, games, neutral = season(**kwargs)
        return recent_form(plays, special, games, neutral if ratings is None else ratings, COEFFICIENTS, cutoff)

    def test_improved_team_leads_with_an_offensive_shift(self):
        form = self.form(improved='AAA')
        self.assertEqual(form['AAA']['rank'], 1)
        self.assertGreater(form['AAA']['offense_shift'], 5.)
        self.assertEqual((form['AAA']['games'], form['AAA']['earlier_games']), (5, 3))
        self.assertAlmostEqual(sum(t['points'] for t in form.values()), 0.)
        for team in form.values():
            self.assertAlmostEqual(team['points'] - team['earlier_points'], team['shift'])

    def test_stronger_opponents_raise_the_credit_for_the_same_play(self):
        plays, special, games, ratings = season()
        ratings.loc['BBB', 'pass_defense'] = .3
        form = recent_form(plays, special, games, ratings, COEFFICIENTS, 8)
        faced = {t: sum(t in (g.home_team, g.away_team) and 'BBB' in (g.home_team, g.away_team)
                        for g in games[games.week > 3].itertuples()) for t in ['AAA', 'CCC', 'DDD']}
        most, least = max(faced, key=faced.get), min(faced, key=faced.get)
        self.assertGreater(faced[most], faced[least])
        self.assertGreater(form[most]['points'], form[least]['points'])

    def test_future_weeks_are_ignored(self):
        longer = self.form(weeks=10, improved='AAA', start=9, cutoff=8)
        self.assertTrue(all(abs(t['shift']) < 1e-9 for t in longer.values()))

    def test_unavailable_until_every_team_has_enough_games(self):
        self.assertEqual(self.form(weeks=7, cutoff=7), {})
        teams = [{'abbr': 'AAA', 'rank': 1, 'strength': 2.}]
        attach_recent_form(teams, {})
        self.assertEqual(teams[0], {'abbr': 'AAA', 'rank': 1, 'strength': 2., 'recent_rank': None,
                                    'recent_shift': None, 'recent_form': None})

    def test_starters_cover_only_the_recent_window(self):
        form = self.form()
        self.assertTrue(all(sum(q['games'] for q in t['starters']) == 5 for t in form.values()))
        self.assertTrue(any(q['name'].endswith('Backup') for t in form.values() for q in t['starters']))

    def test_attaching_form_never_changes_depi(self):
        teams = [{'abbr': t, 'rank': i + 1, 'strength': 3. - i, 'offense_points': 1.} for i, t in enumerate(TEAMS)]
        before = deepcopy(teams)
        attach_recent_form(teams, self.form(improved='DDD'))
        for old, new in zip(before, teams):
            self.assertEqual(old, {k: new[k] for k in old})
        self.assertEqual(teams[3]['recent_rank'], 1)


if __name__ == '__main__':
    unittest.main()
