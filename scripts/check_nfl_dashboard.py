"""Validate NFL coverage, immutable-forecast timing and additive model output."""
import json
import math
from datetime import datetime
from pathlib import Path
from nfl_market_history import eligible_observations


def validate(data):
    assert data['season']==2026
    assert len(data['teams'])==32 and len({t['abbr'] for t in data['teams']})==32
    assert sorted(t['rank'] for t in data['teams'])==list(range(1,33))
    # Raw model stays centered; editorial reviews do not move unrelated teams.
    assert abs(sum(t['strength']-t.get('rating_review_points',0.) for t in data['teams']))<1e-7
    for t in data['teams']:
        assert math.isfinite(t['strength']) and 0<=t['efficiency']<=100
        assert abs(t['strength']-sum(t[k] for k in ['offense_points','defense_points','st_points','qb_points']))<1e-7
        assert 1<=t['efficiency_rank']<=32
        assert any(q['id']==t['expected_qb']['id'] for q in t['qb_options'])
        if 'qb_override' in t:
            assert t['qb_override']['qb_id']==t['expected_qb']['id'] and t['qb_override']['week']==data['projection_week']
        if 'rating_review_points' in t:
            assert math.isfinite(t['rating_review_points']) and t['rating_reviews']
            assert abs(t['strength']-t['unreviewed_strength']-t['rating_review_points'])<1e-7
            assert abs(sum(r['effective_points'] for r in t['rating_reviews'])-t['rating_review_points'])<1e-7
            assert abs(t['components']['review_defense']-t['rating_review_points'])<1e-7
            assert all(r['team']==t['abbr'] and r['game_id'] in {g['game_id'] for g in data['games'] if g['status']=='Final'} for r in t['rating_reviews'])
    formed=[t for t in data['teams'] if t.get('recent_form')]
    if formed:
        assert len(formed)==32 and sorted(t['recent_rank'] for t in formed)==list(range(1,33))
        assert abs(sum(t['recent_form']['points'] for t in formed))<1e-6
        for t in formed:
            form=t['recent_form']
            assert (t['recent_rank'],t['recent_shift'])==(form['rank'],form['shift'])
            assert math.isfinite(form['points']) and form['games']+form['earlier_games']==t['games']
            assert abs(form['points']-form['earlier_points']-form['shift'])<1e-7
            assert abs(form['shift']-sum(form[k] for k in ['offense_shift','defense_shift','st_shift']))<1e-7
            assert sum(q['games'] for q in form['starters'])<=form['games']
    if 'rating_week_complete' in data:
        assert data['rating_week_completed_games']<=data['rating_week_scheduled_games']
        assert data['rating_week_complete']==(data['rating_week_completed_games']==data['rating_week_scheduled_games'])
        assert len(data['rating_pending_games'])==data['rating_week_scheduled_games']-data['rating_week_completed_games']
    games=data['games']
    assert len({g['game_id'] for g in games})==len(games)
    assert sum(g['status']=='Final' and g['week']<=data['rating_week'] for g in games)==data['rating_games']
    for g in games:
        assert g['game_id'].startswith('2026_')
        if g['forecast_home_margin'] is not None:assert math.isfinite(g['forecast_home_margin'])
        if g['forecast_kind']=='saved':
            assert datetime.fromisoformat(g['forecast_generated_at'])<datetime.fromisoformat(g['kickoff_utc'])
            assert g['forecast_rating_week']<g['week']
        if 'display_home_margin' in g and g['forecast_home_margin'] is not None:
            assert abs(g['display_home_margin']-g['forecast_home_margin']-g['lineup_adjustment'])<1e-7
            if g['status']!='Final':assert not g['lineup_changed'] and g['lineup_adjustment']==0
        if g['status']=='Final':assert g['actual_home_margin']==g['home_score']-g['away_score']
        if 'strength_scale' in g:
            assert math.isfinite(g['strength_scale']) and 0<g['strength_scale']<=2
            assert g['rest_risk']==(g['week']==18)
            assert all(d['team'] in (g['home'],g['away']) for d in g['rest_decisions'])
        if 'market_history' in g:
            assert g['market_history']==eligible_observations(g,g['market_history'])
    public=json.dumps(data)
    assert '0.3-beta' not in public and 'beta 0.3' not in public.lower()


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    data=json.loads((root/'_data/nfl_dashboard.json').read_text())
    validate(data)
    assert data==json.loads((root/'assets/data/nfl-dashboard.json').read_text())
    print('NFL coverage, additive points, pregame timing, public labels and data copies verified.')
