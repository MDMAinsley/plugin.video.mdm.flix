import importlib.util,sys,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
class CatalogueError(Exception):pass
class ProgressError(Exception):pass
class LibraryError(Exception):pass
class MDBError(Exception):pass
class Window:
 def __init__(self):self.props={}
 def getProperty(self,k):return self.props.get(k,'')
 def setProperty(self,k,v):self.props[k]=v
 def clearProperty(self,k):self.props.pop(k,None)
window=Window();player=Mock();player.isPlaying.return_value=False;player.isPlayingVideo.return_value=False
xbmc=types.SimpleNamespace(executeJSONRPC=Mock(return_value='{"result":false}'),Player=lambda:player,getCondVisibility=Mock(return_value=False),getInfoLabel=Mock(return_value=''),executebuiltin=Mock())
gui=types.SimpleNamespace(Window=lambda _:window,getCurrentWindowId=Mock(return_value=10000),getCurrentWindowDialogId=Mock(return_value=9999))
client=Mock()
mods={'xbmc':xbmc,'xbmcgui':gui,'resources.lib.catalogue.tmdb':types.SimpleNamespace(TMDB=lambda *a:client,CatalogueError=CatalogueError,number=lambda v,*a:int(v)),
 'resources.lib.catalogue.browse':types.SimpleNamespace(artwork=lambda raw,**kw:{'fanart':'image'}),
 'resources.lib.library_store':types.SimpleNamespace(metadata=lambda raw,m,i:dict(media=m,tmdb_id=i,title=raw.get('title') or raw.get('name'),plot='Plot'),LibraryError=LibraryError),
 'resources.lib.personal_sync':types.SimpleNamespace(Personal=Mock()),
 'resources.lib.playback.progress_ui':types.SimpleNamespace(continued=Mock(return_value=[]),identity_params=lambda item:dict(item)),
 'resources.lib.playback.viewing':types.SimpleNamespace(Viewing=Mock()),'resources.lib.playback.progress':types.SimpleNamespace(ProgressError=ProgressError),
 'resources.lib.mdblist_client':types.SimpleNamespace(MDBError=MDBError),
 'resources.lib.catalogue.trailers':types.SimpleNamespace(HOME_RAILS=(5100,),BUSY='busy',pending_request=lambda _:False,mark_loading=lambda w,t:w.setProperty('mdm_trailer_loading',t),clear_loading=lambda w,t:w.clearProperty('mdm_trailer_loading'),cancel_loading=lambda w,t:w.clearProperty('mdm_trailer_loading'))}
with patch.dict(sys.modules,mods):
 def load(name,path):
  spec=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
 panel=load('title_panel','resources/lib/title_panel.py')
 preview=load('trailer_preview','resources/lib/catalogue/trailer_preview.py')
class TitleTests(unittest.TestCase):
 def setUp(self):client.reset_mock();mods['resources.lib.playback.progress_ui'].continued.reset_mock(return_value=True);mods['resources.lib.playback.progress_ui'].continued.return_value=[]
 def test_play_and_select_are_explicit_and_share_resume_identity(self):
  client.details.return_value=dict(id=1,title='Film',runtime=166,release_date='2024-01-01')
  model=panel.build(None,None,dict(media_type='movie',tmdb_id=1))
  self.assertIn('2h 46m',model['subtitle'])
  for action,kind in [('autoplay','PlayMedia'),('sources','ActivateWindow')]:
   result=panel.command(model,action);self.assertEqual(result[0],kind);self.assertEqual(result[1],dict(media_type='movie',tmdb_id=1,action=action,resume_mode='resume'))
 def test_continue_watching_plays_the_exact_saved_episode(self):
  client.details.return_value=dict(id=1,name='Show');panel.continued.return_value=[{'item':dict(media_type='episode',tmdb_id=1,season=2,episode=7)}]
  model=panel.build(None,None,dict(media_type='tv',tmdb_id=1))
  self.assertEqual(model['target']['episode'],7);self.assertIn('S2 E7',model['subtitle']);client.season.assert_not_called()
 def test_unstarted_show_uses_first_aired_episode_not_future(self):
  client.details.return_value=dict(id=1,name='Show',seasons=[dict(season_number=0),dict(season_number=1)])
  client.season.return_value={'episodes':[dict(episode_number=1,air_date='2020-01-01'),dict(episode_number=2,air_date='2999-01-01')]}
  model=panel.build(None,None,dict(media_type='tv',tmdb_id=1));self.assertEqual(model['target'],dict(media_type='episode',tmdb_id=1,season=1,episode=1))
 def test_unreleased_show_has_episodes_but_no_false_play_target(self):
  client.details.return_value=dict(id=1,name='Show',seasons=[])
  model=panel.build(None,None,dict(media_type='tv',tmdb_id=1));self.assertIsNone(panel.command(model,'autoplay'));self.assertEqual(panel.command(model,'episodes')[1]['tmdb_id'],1)
class PreviewTests(unittest.TestCase):
 def setUp(self):
  window.props.clear();xbmc.executebuiltin.reset_mock();player.reset_mock();player.isPlaying.return_value=False;player.isPlayingVideo.return_value=False
  self.preview=preview.HomePreview(None,object());self.preview.load=Mock();self.preview.owns_playback=Mock(return_value=True);self.preview.playback_has_started=Mock(return_value=True)
 def test_card_to_panel_keeps_same_running_trailer(self):
  p=self.preview;p.focus=(5100,'old','movie',1);p.focused_title=lambda:(13000,'new','movie',1);p.path='preview';p.token='token';p.started=True
  p.tick();self.assertEqual(p.path,'preview');self.assertEqual(window.getProperty(preview.ACTIVE),'token');xbmc.executebuiltin.assert_not_called()
 def test_up_promotion_happens_before_dialog_context_disappears(self):
  p=self.preview;p.path='preview';p.token='token';p.focused_title=lambda:None;window.setProperty(preview.FULLSCREEN,'token')
  p.tick();xbmc.executebuiltin.assert_called_once_with('Action(FullScreen)',True);self.assertIsNone(p.path)
 def test_cancel_ack_waits_until_preview_has_been_released(self):
  p=self.preview;p.path='preview';p.token='token';window.setProperty('mdm_preview_cancel','request')
  p.tick();self.assertEqual(window.getProperty('mdm_preview_cancelled'),'request');xbmc.executebuiltin.assert_called_once_with('PlayerControl(Stop)')
class CatalogueActionTests(unittest.TestCase):
 def setUp(self):
  self.modules=patch.dict(sys.modules,dict(mods,**{'resources.lib.library_ui':types.SimpleNamespace(command=lambda *args,**kw:'action')}));self.modules.start()
 def tearDown(self):self.modules.stop()

 def test_movies_and_series_open_sheet_regardless_of_playback_preference(self):
  with patch.dict(sys.modules,dict(mods,**{'resources.lib.library_ui':types.SimpleNamespace(command=lambda *args,**kw:'action')})):
   cards=load('cards_for_title_test','resources/lib/catalogue/cards.py')
  for mode in ('Autoplay','Source select'):
   for media in ('movie','tv'):
    nav=Mock();addon=types.SimpleNamespace(getSetting=lambda key:mode)
    cards.add_title(nav,addon,'Title',media,1)
    self.assertEqual(nav.add_action.call_args.args,('Title','home_title'));nav.add_playable.assert_not_called();nav.add_folder.assert_not_called()
    self.assertIn('mdm_home_title',nav.add_action.call_args.kwargs['properties'])
 def test_episode_rows_keep_native_playback_and_resume(self):
  with patch.dict(sys.modules,dict(mods,**{'resources.lib.library_ui':types.SimpleNamespace(command=lambda *args,**kw:'action')})):
   cards=load('cards_for_episode_test','resources/lib/catalogue/cards.py')
  nav=Mock();addon=types.SimpleNamespace(getSetting=lambda key:'Autoplay')
  cards.add_title(nav,addon,'Episode','tv',1,season=2,episode=3,info={'resume_point':(300,1200)})
  self.assertEqual(nav.add_playable.call_args.args,('Episode','autoplay'));nav.add_action.assert_not_called()
  self.assertEqual(nav.add_playable.call_args.kwargs['params']['kodi_resume'],'1')
 def test_panel_lookup_is_allowed_only_for_the_active_dialog_and_enabled_mode(self):
  window.props.clear();window.setProperty(preview.ENABLED,'true');window.setProperty('mdm_title_preview','{"media":"movie","id":1,"dialog":13000,"nonce":"fixture"}')
  addon=types.SimpleNamespace(getSetting=lambda key:'true');p=preview.HomePreview(addon,object())
  with patch.object(gui,'getCurrentWindowDialogId',return_value=13000):
   self.assertEqual(p.focused_title(),(13000,'fixture','movie',1))
   addon.getSetting=lambda key:'false';self.assertIsNone(p.focused_title())
 def test_preview_waits_five_seconds_before_lookup(self):
  window.props.clear();player.isPlaying.return_value=False;p=preview.HomePreview(None,object());focus=(13000,'fixture','tv',1)
  p.focused_title=lambda:focus;p.load=Mock()
  with patch.object(preview,'monotonic',return_value=0):p.tick()
  with patch.object(preview,'monotonic',return_value=4.99):p.tick()
  p.load.assert_not_called()
  with patch.object(preview,'monotonic',return_value=5):p.tick()
  p.load.assert_called_once_with(focus)
if __name__=='__main__':unittest.main()
