import importlib.util,json,sys,types,unittest
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
class Window:
 def __init__(self):self.props={}
 def getProperty(self,key):return self.props.get(key,'')
 def setProperty(self,key,value):self.props[key]=value
 def clearProperty(self,key):self.props.pop(key,None)
class Player:
 def __init__(self):self.playing=False;self.path='';self.time=0;self.stops=0
 def isPlaying(self):return self.playing
 def isPlayingVideo(self):return self.playing
 def getTime(self):return self.time
 def getPlayingItem(self):return types.SimpleNamespace(getProperty=lambda key:self.path if key=='original_listitem_url' else '',getPath=lambda:self.path)
 def stop(self):self.stops+=1;self.playing=False
window=Window();player=Player();dialog=Mock();opens=[]
def rpc(raw):
 request=json.loads(raw)
 if request['method']=='Player.Open':opens.append(request);return '{"result":"OK"}'
 return '{"result":{"muted":true}}'
xbmc=types.SimpleNamespace(Player=lambda:player,executeJSONRPC=Mock(side_effect=rpc),executebuiltin=Mock(),getCondVisibility=Mock(return_value=False),getInfoLabel=Mock(return_value=''))
gui=types.SimpleNamespace(Window=lambda _:window,Dialog=lambda:dialog,getCurrentWindowDialogId=Mock(return_value=9999))
class CatalogueError(Exception):pass
client=Mock()
mods={'xbmc':xbmc,'xbmcgui':gui,'resources.lib.catalogue.tmdb':types.SimpleNamespace(TMDB=lambda *args:client,CatalogueError=CatalogueError,number=lambda value,*args:int(value))}
with patch.dict(sys.modules,mods):
 from resources.lib.catalogue import trailers,trailer_preview as preview
class TrailerSessions(unittest.TestCase):
 def setUp(self):
  window.props.clear();player.__init__();opens.clear();xbmc.executebuiltin.reset_mock();xbmc.getCondVisibility.return_value=False;gui.getCurrentWindowDialogId.return_value=9999
  self.approval=patch.object(trailers,'youtube_state',return_value=True);self.approval.start();self.addCleanup(self.approval.stop)
  self.context=patch.object(trailers,'view_context',return_value=[10000,'fixture']);self.context.start()
  self.clock=patch.object(trailers.time,'monotonic',return_value=100);self.now=self.clock.start();self.play=trailers.TrailerPlayback()
 def tearDown(self):self.clock.stop();self.context.stop()
 def request(self,token='a'*32,key='abcdefghijk'):
  window.setProperty(trailers.PLAY_REQUEST,json.dumps(dict(id=token,key=key,context=[10000,'fixture'],expires=self.now.return_value+8)))
 def open(self,token='a'*32,key='abcdefghijk'):
  self.request(token,key);self.play.tick();self.play.tick()
 def finish(self):
  player.playing=True;player.path=self.play.path;player.time=1;self.play.tick();player.playing=False;self.play.tick()
 def test_same_trailer_after_eof_opens_a_fresh_nonresuming_url(self):
  self.open();first=self.play.path;self.finish();self.assertIsNone(self.play.path)
  self.open('b'*32);second=self.play.path
  self.assertEqual(len(opens),2);self.assertNotEqual(first,second)
  self.assertEqual(parse_qs(urlsplit(second).query)['resume'],['false']);self.assertFalse(opens[-1]['params']['options']['resume'])
  self.assertFalse(window.getProperty(trailers.PLAY_REQUEST))
 def test_different_trailer_after_eof_has_no_stale_request(self):
  self.open();self.finish();self.open('b'*32,'lmnopqrstuv')
  self.assertEqual(parse_qs(urlsplit(self.play.path).query)['video_id'],['lmnopqrstuv']);self.assertEqual(len(opens),2)
 def test_loading_flag_is_cleared_only_when_playback_starts(self):
  self.open();self.assertEqual(window.getProperty(trailers.LOADING),'a'*32)
  player.playing=True;player.path=self.play.path;player.time=0;self.play.tick();self.assertTrue(window.getProperty(trailers.LOADING))
  player.time=1;self.play.tick();self.assertFalse(window.getProperty(trailers.LOADING))
 def test_stalled_attempt_times_out_and_can_be_replayed(self):
  self.open();self.now.return_value=121;gui.getCurrentWindowDialogId.return_value=10138;self.play.tick()
  self.assertIsNone(self.play.path);self.assertFalse(window.getProperty(trailers.LOADING))
  xbmc.executebuiltin.assert_called_once_with('Dialog.Close(10138,true)')
  gui.getCurrentWindowDialogId.return_value=9999;self.open('b'*32);self.assertEqual(len(opens),2)
 def test_unrelated_feature_is_never_stopped_or_opened_over(self):
  player.playing=True;player.path='feature';self.open()
  self.assertEqual(player.stops,0);self.assertEqual(opens,[]);xbmc.executebuiltin.assert_not_called()
 def test_superseding_an_owned_trailer_stops_only_that_session(self):
  self.open();player.playing=True;player.path=self.play.path;player.time=1
  self.request('b'*32);self.play.tick();self.assertEqual(player.stops,1)
  self.play.tick();self.play.tick();self.assertEqual(len(opens),2)
 def test_old_cleanup_cannot_hide_newer_loading_or_close_setup(self):
  trailers.mark_loading(window,'new');trailers.cancel_loading(window,'old');self.assertEqual(window.getProperty(trailers.LOADING),'new')
  gui.getCurrentWindowDialogId.return_value=10100;trailers.cancel_loading(window,'new');xbmc.executebuiltin.assert_not_called()
 def test_expired_request_does_not_remain_pending(self):
  self.request();self.now.return_value=110;self.play.tick();self.assertFalse(window.getProperty(trailers.PLAY_REQUEST))
 def test_trailer_metadata_requests_bypass_only_the_old_video_listing(self):
  client.language='en-GB';client.request.return_value={'id':1,'results':[dict(site='YouTube',type='Trailer',official=True,key='abcdefghijk',iso_639_1='en')]}
  trailers.find(None,None,'movie',1);self.assertTrue(client.request.call_args.kwargs['refresh'])
 def test_unverified_build_cannot_open_an_explicit_queued_trailer(self):
  with patch.object(trailers,'youtube_state',return_value=False):self.open()
  self.assertEqual(opens,[]);self.assertFalse(self.play.path);self.assertEqual(player.stops,0)
  self.assertFalse(window.getProperty(trailers.PLAY_REQUEST))
class PreviewRecovery(unittest.TestCase):
 def setUp(self):
  self.approval=patch.object(trailers,'youtube_state',return_value=True);self.approval.start();self.addCleanup(self.approval.stop)
  window.props.clear();player.__init__();self.p=preview.HomePreview(None,object());self.p.focus=(13000,'old','movie',1);self.p.focused_title=lambda:self.p.focus;self.p.start=Mock()
 def test_version_change_before_preview_start_cannot_mute_or_open_playback(self):
  with patch.object(trailers,'youtube_state',return_value=False), patch.object(preview,'rpc') as audio:
   preview.HomePreview.start(self.p,{'key':'abcdefghijk'},100)
  audio.assert_not_called();self.assertIsNone(self.p.path)
 def test_stale_lookup_cannot_clear_the_current_loading_job(self):
  p=self.p;p.generation=2;p.loading=True;p.loading_generation=2;p.lookup_deadline=1000;p.attempted=True;p.results.put((1,{'key':'abcdefghijk'}))
  with patch.object(preview,'monotonic',return_value=100):p.tick()
  self.assertTrue(p.loading);self.assertEqual(p.loading_generation,2);p.start.assert_not_called()
 def test_leaving_a_title_detaches_the_previous_lookup(self):
  p=self.p;p.generation=1;p.loading=True;p.loading_generation=1;p.lookup_deadline=1000;p.attempted=True;p.focused_title=lambda:(13000,'new','movie',2)
  with patch.object(preview,'monotonic',return_value=100):p.tick()
  self.assertFalse(p.loading);self.assertIsNone(p.loading_generation);self.assertFalse(p.attempted)
 def test_hung_lookup_is_bounded_and_late_completion_is_ignored(self):
  p=self.p;p.loading=True;p.loading_generation=p.generation=1;p.lookup_deadline=90;p.attempted=True
  with patch.object(preview,'monotonic',return_value=100):p.tick()
  p.results.put((1,{'key':'abcdefghijk'}))
  with patch.object(preview,'monotonic',return_value=101):p.tick()
  self.assertFalse(p.loading);p.start.assert_not_called()
 def test_natural_eof_releases_without_blacklisting_the_completed_path(self):
  p=self.p;p.path='completed';p.token='token';p.started=True;p.attempted=True
  with patch.object(preview,'monotonic',return_value=100):p.tick()
  self.assertIsNone(p.path);self.assertEqual(list(p.cancelled_paths),[])
 def test_up_unmutes_even_when_preview_did_not_own_the_previous_mute(self):
  p=self.p;p.path='preview';p.token='token';p.restore_audio=False;p.owns_playback=Mock(return_value=True)
  window.setProperty(preview.FULLSCREEN,'token')
  with patch.object(preview,'rpc',return_value=False) as audio:p.tick()
  audio.assert_called_once_with('Application.SetMute',mute=False)
  self.assertIsNone(p.path);self.assertFalse(window.getProperty(preview.FULLSCREEN))
 def test_up_unmutes_once_after_a_preview_that_applied_mute(self):
  p=self.p;p.path='preview';p.token='token';p.restore_audio=True;p.owns_playback=Mock(return_value=True)
  window.setProperty(preview.FULLSCREEN,'token')
  with patch.object(preview,'rpc',return_value=False) as audio:p.tick()
  audio.assert_called_once_with('Application.SetMute',mute=False)
  self.assertFalse(p.restore_audio)
 def test_dismissing_an_already_muted_preview_preserves_original_mute(self):
  p=self.p;p.restore_audio=False
  with patch.object(preview,'rpc') as audio:p.release()
  audio.assert_not_called()
 def test_home_hover_without_an_open_panel_never_selects_a_trailer(self):
  p=self.p;p.addon=types.SimpleNamespace(getSetting=lambda key:'true')
  window.setProperty(preview.ENABLED,'true')
  window.getFocusId=lambda:5100
  xbmc.getInfoLabel.return_value='plugin://plugin.video.mdm.flix/?action=home_title&media_type=movie&tmdb_id=1'
  # Use the real selector rather than this fixture's fixed-title override.
  self.assertIsNone(preview.HomePreview.focused_title(p))
 def test_closing_title_panel_removes_preview_eligibility(self):
  p=self.p;p.addon=types.SimpleNamespace(getSetting=lambda key:'true')
  window.setProperty(preview.ENABLED,'true');window.setProperty('mdm_title_preview','{"media":"movie","id":1,"dialog":13000,"nonce":"panel"}')
  gui.getCurrentWindowDialogId.return_value=13000
  self.assertEqual(preview.HomePreview.focused_title(p),(13000,'panel','movie',1))
  window.clearProperty('mdm_title_preview')
  self.assertIsNone(preview.HomePreview.focused_title(p))
  gui.getCurrentWindowDialogId.return_value=9999
 def test_up_request_unmutes_before_the_title_dialog_closes(self):
  window.setProperty(preview.ACTIVE,'token')
  with patch.object(preview,'rpc',return_value=False) as audio:preview.request_fullscreen()
  audio.assert_called_once_with('Application.SetMute',mute=False)
  self.assertEqual(window.getProperty(preview.FULLSCREEN),'token')
if __name__=='__main__':unittest.main()
