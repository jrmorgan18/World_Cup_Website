"""Regression checks for complete-week ratings and honest forecast archiving."""
import unittest
from copy import deepcopy
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import update_nfl_dashboard as dashboard
from update_ravens_dashboard import team_turnovers
from update_nfl_dashboard import (add_forecasts, completed_cutoff, archived_before_game,
    actual_starter_adjustment, reconcile_completed_qbs, model_for_rating,
    model_for_forecast, publication_is_frozen, preserve_previous_published_ranks,
    strength_scale, load_rest_decisions, load_qb_overrides)


class NFLDashboardTests(unittest.TestCase):
    def test_current_pbp_credits_lost_fumbles_to_the_actual_team(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / 'refinement').mkdir()
            core_path = cache / 'pbp-2026.parquet'
            extra_path = cache / 'refinement' / 'pbp-extra-2026.parquet'
            plays = pd.DataFrame({
                'game_id': ['punt-game', 'run-game'],
                'play_id': [42, 42],
                'play_type': ['punt', 'run'],
                'posteam': ['BUF', 'SEA'],
                'defteam': ['BAL', 'SF'],
                'play_deleted': [0, 0],
                'two_point_attempt': [0, 0],
                'interception': [0, 0],
                'fumble_lost': [1, 1],
            })
            plays.to_parquet(core_path, index=False)
            pd.DataFrame({
                'game_id': ['run-game', 'punt-game'],
                'play_id': [42, 42],
                'fumbled_1_team': ['SEA', 'BAL'],
            }).to_parquet(extra_path, index=False)

            loaded = dashboard.load_current_pbp(cache, 2026)
            giveaways, takeaways = team_turnovers(loaded)
            self.assertEqual(giveaways.to_dict(), {'BAL': 1, 'SEA': 1})
            self.assertEqual(takeaways.to_dict(), {'BUF': 1, 'SF': 1})

    def production_config(self):
        return json.loads((Path(__file__).parent/'nfl_model_config.json').read_text())

    def test_refit_activates_after_week_six_and_preserves_legacy_forecasts(self):
        config = self.production_config()
        legacy = config['previous_model']
        self.assertIs(model_for_rating(config,2026,5),legacy)
        self.assertIs(model_for_rating(config,2026,6),config)
        self.assertIs(model_for_rating(config,2027,0),config)
        self.assertIs(model_for_forecast(config,{'rating_week':5},2026,5),legacy)
        self.assertIs(model_for_forecast(config,{'model_id':legacy['model_id']},2026,8),legacy)
        self.assertIs(model_for_forecast(config,{'model_id':config['model_id']},2026,6),config)
        with self.assertRaises(ValueError):
            model_for_forecast(config,{'model_id':'unknown'},2026,6)
        self.assertTrue(publication_is_frozen(config,2026,5,True))
        self.assertTrue(publication_is_frozen(config,2026,6,False))
        self.assertFalse(publication_is_frozen(config,2026,6,True))
        self.assertFalse(publication_is_frozen(config,2026,7,False))

    def test_frozen_refresh_never_writes_published_data_or_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); cache = root/'cache'; cache.mkdir()
            (root/'scripts').mkdir()
            (root/'scripts/nfl_model_config.json').write_text(json.dumps(self.production_config()))
            paths = ['_data/nfl_dashboard.json','_data/nfl_forecast_archive.json',
                'assets/data/nfl-dashboard.json','assets/data/nfl-rankings.csv','assets/data/nfl-results.csv']
            for name in paths:
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(b'published Week 5 bytes\n')
            games=pd.DataFrame([{'season':2026,'game_type':'REG','week':w,
                'home_score':10.,'away_score':3.} for w in range(1,6)])
            games.to_csv(cache/'games.csv',index=False)
            with patch.object(dashboard,'ROOT',root), patch.object(dashboard,'RefinedBuilder') as builder, patch.object(dashboard,'atomic_json') as writer:
                dashboard.build(cache,2026,None)
                games.loc[len(games)]={'season':2026,'game_type':'REG','week':6,'home_score':None,'away_score':None}
                games.loc[len(games)]={'season':2026,'game_type':'REG','week':6,'home_score':13.,'away_score':7.}
                games.to_csv(cache/'games.csv',index=False)
                dashboard.build(cache,2026,6,allow_partial=True)
                builder.assert_not_called();writer.assert_not_called()
            for name in paths:
                self.assertEqual((root/name).read_bytes(),b'published Week 5 bytes\n')

    def test_automatic_refresh_cannot_roll_back_a_newer_published_week(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);cache=root/'cache';cache.mkdir()
            (root/'scripts').mkdir();(root/'_data').mkdir()
            (root/'scripts/nfl_model_config.json').write_text(json.dumps(self.production_config()))
            games=pd.DataFrame([{'season':2026,'game_type':'REG','week':week,
                'home_score':10.,'away_score':3.} for week in range(1,7)])
            games.to_csv(cache/'games.csv',index=False)
            archive=root/'_data/nfl_forecast_archive.json';archive.write_bytes(b'preserved forecasts')
            for complete in [False,True]:
                published=root/'_data/nfl_dashboard.json'
                published.write_text(json.dumps({'season':2026,'rating_week':7,'rating_week_complete':complete}))
                before=published.read_bytes()
                with patch.object(dashboard,'ROOT',root), patch.object(dashboard,'RefinedBuilder') as builder, patch.object(dashboard,'atomic_json') as writer, patch.object(dashboard.pd,'read_parquet') as pbp:
                    dashboard.build(cache,2026,None)
                    builder.assert_not_called();writer.assert_not_called();pbp.assert_not_called()
                self.assertEqual(published.read_bytes(),before)
                self.assertEqual(archive.read_bytes(),b'preserved forecasts')

    def test_refit_scale_is_applied_once_and_home_advantage_is_not_compressed(self):
        config=self.production_config()
        self.assertEqual(config['experiment']['margin_penalty'],360.)
        self.assertEqual(config['point_multiplier'],.85)
        self.assertEqual(config['coefficient_fit_through'],2023)
        self.assertEqual(set(config['coefficients']),set(config['previous_model']['coefficients']))
        self.assertFalse(any(k.startswith('drive') for k in config['coefficients']))
        for name,raw in config['fit']['raw_coefficients'].items():
            expected=raw if name=='home_advantage' else raw*.85
            self.assertAlmostEqual(config['coefficients'][name],expected,places=12)
        game=type('Game',(),{'home_team':'DAL','away_team':'TB','home_qb_id':'dak','away_qb_id':'backup'})()
        snapshot={'skills':pd.DataFrame.from_dict({'dak':{'epa':.2},'baker':{'epa':.3},'backup':{'epa':-.1}},orient='index'),'priors':{}}
        assumed={'DAL':{'id':'dak'},'TB':{'id':'baker'}}
        legacy=model_for_forecast(config,None,2026,5)
        old_adjustment,_=actual_starter_adjustment(game,assumed,snapshot,['qb_epa_delta'],[legacy['coefficients']['qb_epa_delta']])
        new_adjustment,_=actual_starter_adjustment(game,assumed,snapshot,['qb_epa_delta'],[config['coefficients']['qb_epa_delta']])
        self.assertAlmostEqual(old_adjustment,.4*18.959105807753335)
        self.assertNotEqual(old_adjustment,new_adjustment)

    def test_weekly_movement_uses_actual_published_ranks_across_method_change(self):
        previous={'season':2026,'rating_week':5,'teams':[{'abbr':'SEA','rank':10}]}
        teams=[{'abbr':'SEA','rank':7,'previous_week_beta_rank':8,'weekly_rank_change':1}]
        preserve_previous_published_ranks(teams,previous,2026,6)
        self.assertEqual(teams[0]['previous_week_beta_rank'],10)
        self.assertEqual(teams[0]['weekly_rank_change'],3)
        previous={'season':2026,'rating_week':6,'teams':deepcopy(teams)}
        teams[0].update(rank=6,previous_week_beta_rank=8,weekly_rank_change=2)
        preserve_previous_published_ranks(teams,previous,2026,6)
        self.assertEqual(teams[0]['previous_week_beta_rank'],10)
        self.assertEqual(teams[0]['weekly_rank_change'],4)
        unchanged=deepcopy(teams)
        preserve_previous_published_ranks(teams,previous,2026,8)
        self.assertEqual(teams,unchanged)

    def schedule(self):
        return pd.DataFrame([{'game_id':'2026_05_TB_DAL','season':2026,'game_type':'REG','week':5,
            'gameday':'2026-10-08','gametime':'20:15','home_team':'DAL','away_team':'TB',
            'location':'Home','home_score':None,'away_score':None}])

    def teams(self):
        return {'DAL':{'strength':0.,'expected_qb':{'id':'dak','name':'Dak'}},
                'TB':{'strength':-1.,'expected_qb':{'id':'baker','name':'Baker'}}}

    def test_late_season_scale_stretches_only_weeks_14_to_17_after_activation(self):
        config=self.production_config()
        self.assertEqual(strength_scale(config,2026,7,15),1.)
        self.assertEqual(strength_scale(config,2026,8,13),1.)
        self.assertEqual(strength_scale(config,2026,13,14),1.48)
        self.assertEqual(strength_scale(config,2026,16,17),1.48)
        self.assertEqual(strength_scale(config,2026,17,18),1.)
        self.assertEqual(strength_scale({},2026,13,14),1.)
        games=self.schedule().assign(week=15,game_id='2026_15_TB_DAL',gameday='2026-12-20')
        saved=add_forecasts([],games,self.teams(),1.5,14,'2026-12-15T12:00:00+00:00',scale_for=lambda week:1.48)
        self.assertAlmostEqual(saved[0]['home_margin'],1.48*1.+1.5)
        self.assertEqual(saved[0]['strength_scale'],1.48)
        normal=add_forecasts([],self.schedule(),self.teams(),1.5,4,'2026-10-06T12:00:00+00:00')
        self.assertNotIn('strength_scale',normal[0])

    def rest_teams(self):
        teams=self.teams()
        teams['DAL']['qb_options']=[{'id':'dak','name':'Dak','depth_rank':1,'points_change':0.},
                                    {'id':'rush','name':'Rush','depth_rank':2,'points_change':-4.}]
        teams['TB']['qb_options']=[{'id':'baker','name':'Baker','depth_rank':1,'points_change':0.}]
        return teams

    def rest_document(self,**changes):
        item={'season':2026,'week':18,'team':'DAL','summary':'Coach confirmed starters sit.',
              'sources':[{'title':'Team report','url':'https://example.com/report'}],
              'observed_at':'2027-01-08T15:00:00+00:00',**changes}
        return {'decisions':[item]}

    def test_qb_override_is_reviewed_and_expires_with_its_week(self):
        depth=pd.DataFrame({'team':['NE','NE'],'pos_abb':['QB','QB'],'pos_rank':[1,2],
                            'gsis_id':['maye','devito'],'player_name':['Maye','DeVito']})
        item={'season':2026,'week':17,'team':'NE','qb_id':'devito','qb':'DeVito','summary':'Starter is out.',
              'sources':[{'title':'Report','url':'https://example.com/report'}],'observed_at':'2026-12-29T15:00:00+00:00'}
        load=lambda week=17,**changes:load_qb_overrides({'overrides':[{**item,**changes}]},2026,week,depth,'2026-12-29T16:00:00+00:00')
        self.assertEqual(load()['NE']['qb_id'],'devito')
        self.assertEqual(load(18),{})
        for bad in [{'sources':[]},{'summary':''},{'qb_id':'nobody'},{'team':'BUF'},
                    {'observed_at':'2026-12-29T15:00:00'},{'observed_at':'2026-12-30T15:00:00+00:00'}]:
            with self.assertRaises(ValueError,msg=str(bad)):load(**bad)
        with self.assertRaises(ValueError):load_qb_overrides({'overrides':[item,item]},2026,17,depth,'2026-12-29T16:00:00+00:00')

    def test_qb_override_changes_only_the_current_default(self):
        from types import SimpleNamespace
        from strength_beta_lab.refine_strength_beta import expected_qbs
        depth=pd.DataFrame({'team':['NE','BUF'],'pos_abb':['QB','QB'],'pos_rank':[1,1],
                            'gsis_id':['maye','allen'],'player_name':['Maye','Allen'],'dt':['2026-12-01T00:00:00Z']*2})
        builder=SimpleNamespace(week=16,season=2026,depth=depth,depth_all=depth,
            games={2026:pd.DataFrame({'week':[15],'gameday':['2026-12-20']})},
            qb_overrides={'NE':{'qb_id':'devito','qb':'DeVito'}})
        details={'starters':{}}
        self.assertEqual({k:v['id'] for k,v in expected_qbs(builder,details,16).items()},{'NE':'devito','BUF':'allen'})
        self.assertEqual(expected_qbs(builder,details,15)['NE']['id'],'maye')

    def test_reviewed_rest_decision_assumes_backup_for_that_game_only(self):
        teams=self.rest_teams()
        rest=load_rest_decisions(self.rest_document(),2026,18,teams,'2027-01-08T16:00:00+00:00')
        self.assertEqual(rest['DAL']['qb_id'],'rush')
        games=self.schedule().assign(week=18,game_id='2026_18_TB_DAL',gameday='2027-01-10')
        saved=add_forecasts([],games,teams,1.5,17,'2027-01-08T16:00:00+00:00',rest=rest)
        self.assertAlmostEqual(saved[0]['home_margin'],0.-4.+1.+1.5)
        self.assertEqual((saved[0]['home_qb_id'],saved[0]['rest_decision_teams']),('rush',['DAL']))
        self.assertEqual(teams['DAL']['strength'],0.)
        self.assertEqual(load_rest_decisions(self.rest_document(),2026,17,teams,'2027-01-08T16:00:00+00:00'),{})

    def test_rest_decisions_require_sources_timing_and_a_listed_backup(self):
        teams=self.rest_teams(); built='2027-01-08T16:00:00+00:00'
        for bad in [{'sources':[]},{'sources':[{'title':'x','url':'http://example.com'}]},{'summary':''},
                    {'observed_at':'2027-01-08T15:00:00'},{'observed_at':'2027-01-09T15:00:00+00:00'},
                    {'qb_id':'dak'},{'qb_id':'nobody'},{'team':'TB'},{'team':'XYZ'}]:
            with self.assertRaises(ValueError,msg=str(bad)):
                load_rest_decisions(self.rest_document(**bad),2026,18,teams,built)
        doubled=self.rest_document(); doubled['decisions']*=2
        with self.assertRaises(ValueError):load_rest_decisions(doubled,2026,18,teams,built)

    def test_partial_week_does_not_advance_rating_cutoff(self):
        games=pd.DataFrame({'season':[2026]*4,'game_type':['REG']*4,'week':[1,1,2,2],
                            'home_score':[10.,20.,12.,None],'away_score':[3.,15.,6.,None]})
        cutoff,selected=completed_cutoff(games,2026)
        self.assertEqual(cutoff,1);self.assertEqual(len(selected),2)
        with self.assertRaises(ValueError):completed_cutoff(games,2026,2)

    def test_manual_partial_week_uses_only_final_games(self):
        games=pd.DataFrame({'season':[2026]*4,'game_type':['REG']*4,'week':[1,1,2,2],
            'home_score':[10.,20.,12.,None],'away_score':[3.,15.,6.,None]})
        cutoff,selected=completed_cutoff(games,2026,2,allow_partial=True)
        self.assertEqual(cutoff,2);self.assertEqual(len(selected),3)
        games.loc[0,'home_score']=None
        with self.assertRaises(ValueError):completed_cutoff(games,2026,2,allow_partial=True)

    def test_forecasts_are_preserved_and_post_kickoff_updates_are_blocked(self):
        games=self.schedule();teams=self.teams()
        before=add_forecasts([],games,teams,1.5,4,'2026-10-06T12:00:00+00:00')
        frozen=deepcopy(before);teams['DAL']['strength']=5.
        after=add_forecasts(before,games,teams,1.5,4,'2026-10-09T12:00:00+00:00')
        self.assertEqual(before,frozen);self.assertEqual(after,frozen)
        self.assertTrue(archived_before_game(before[0],next(games.itertuples())))

    def test_revised_pregame_forecast_appends_without_rewriting_original(self):
        games=self.schedule();teams=self.teams()
        before=add_forecasts([],games,teams,1.5,4,'2026-10-06T12:00:00+00:00')
        frozen=deepcopy(before);teams['DAL']['strength']=1.
        after=add_forecasts(before,games,teams,1.5,4,'2026-10-07T12:00:00+00:00')
        self.assertEqual(before,frozen);self.assertEqual(after[0],frozen[0]);self.assertEqual(len(after),2)
        repeated=add_forecasts(after,games,teams,1.5,4,'2026-10-07T13:00:00+00:00')
        self.assertEqual(repeated,after)

    def test_completed_qb_is_verified_against_pbp_without_picking_later_relief_qb(self):
        games=pd.DataFrame([{'game_id':'g','home_team':'SEA','away_team':'SF','home_score':29,'away_score':32,
            'home_qb_id':'lock','home_qb_name':'Drew Lock','away_qb_id':'purdy','away_qb_name':'Brock Purdy'}])
        plays=pd.DataFrame([{'game_id':'g','posteam':'SEA','qb_dropback':1,'passer_player_id':q,'play_id':n}
            for q,n in [('receiver',1),('darnold',2),('lock',3),('lock',4)]])
        corrected,changes=reconcile_completed_qbs(games,plays,{'lock':'Drew Lock','darnold':'Sam Darnold','purdy':'Brock Purdy'})
        self.assertEqual(corrected.iloc[0].home_qb_id,'darnold')
        self.assertEqual(corrected.iloc[0].home_qb_name,'Sam Darnold')
        self.assertEqual(len(changes),1);self.assertEqual(games.iloc[0].home_qb_id,'lock')
        self.assertEqual(actual_starter_adjustment(next(corrected.itertuples()),{'SEA':{'id':'darnold'},'SF':{'id':'purdy'}},{'skills':pd.DataFrame(),'priors':{}},['qb_epa_delta'],[10.]),(0.,False))
        games.loc[0,'home_score']=None
        unchanged,changes=reconcile_completed_qbs(games,plays,{'lock':'Drew Lock','darnold':'Sam Darnold'})
        self.assertEqual(unchanged.iloc[0].home_qb_id,'lock');self.assertFalse(changes)

    def test_actual_starter_replacement_uses_cutoff_skills_and_home_away_signs(self):
        from types import SimpleNamespace
        game=SimpleNamespace(home_team='DAL',away_team='TB',home_qb_id='dak',away_qb_id='backup')
        snapshot={'skills':pd.DataFrame.from_dict({'dak':{'epa':.2,'cpoe':0.,'rush':0.},
            'baker':{'epa':.3,'cpoe':0.,'rush':0.},'backup':{'epa':-.1,'cpoe':0.,'rush':0.}},orient='index'),'priors':{}}
        assumed={'DAL':{'id':'dak'},'TB':{'id':'baker'}}
        adjustment,changed=actual_starter_adjustment(game,assumed,snapshot,['qb_epa_delta'],[10.])
        self.assertTrue(changed);self.assertAlmostEqual(adjustment,4.)
        game.home_qb_id='backup';game.away_qb_id='baker'
        adjustment,changed=actual_starter_adjustment(game,assumed,snapshot,['qb_epa_delta'],[10.])
        self.assertTrue(changed);self.assertAlmostEqual(adjustment,-3.)
        game.home_qb_id='dak'
        self.assertEqual(actual_starter_adjustment(game,assumed,snapshot,['qb_epa_delta'],[10.]),(0.,False))

    def test_eastern_kickoff_is_compared_in_utc(self):
        game=next(self.schedule().itertuples())
        self.assertTrue(archived_before_game({'generated_at':'2026-10-09T00:14:59+00:00','rating_week':4},game))
        self.assertFalse(archived_before_game({'generated_at':'2026-10-09T00:15:00+00:00','rating_week':4},game))


if __name__=='__main__':unittest.main()
