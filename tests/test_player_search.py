import sys,types,unittest,importlib.util,time,threading,json
from pathlib import Path
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[1]
if not (ROOT/'resources').exists():ROOT=Path('E:/lewis/Documents/MDM_Kodi_Addons/src/plugin.video.mdm.flix')
sys.path.insert(0,str(ROOT))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
query=load('livequery','resources/lib/catalogue/live_query.py')
class Window:
 def __init__(self):self.props={}
 def getProperty(self,k):return self.props.get(k,'')
 def clearProperty(self,k):self.props.pop(k,None)
window=Window();xbmc=types.SimpleNamespace(executeJSONRPC=Mock(return_value='{"result":false}'))
mods={'xbmc':xbmc,'xbmcgui':types.SimpleNamespace(Window=lambda _:window),
 'resources.lib.catalogue.tmdb':types.SimpleNamespace(TMDB=Mock()),
 'resources.lib.catalogue.search_history':types.SimpleNamespace(remember=Mock(),history_path=Mock()),
 'resources.lib.catalogue.browse':types.SimpleNamespace(artwork=Mock())}
with patch.dict(sys.modules,mods):
 audio=load('reviewaudio','resources/lib/playback/audio.py');search=load('reviewsearch','resources/lib/catalogue/search_screen.py')
def result(q):
 for _ in range(100):
  r=q.poll()
  if r:return r
  time.sleep(.005)
 raise AssertionError('Worker did not produce a current result')
class QueryTests(unittest.TestCase):
 def setUp(self):self.queries=[]
 def make(self,f,delay=5):
  q=query.Query(f,delay);self.queries.append(q);return q
 def tearDown(self):
  for q in self.queries:q.close()
 def test_five_second_idle_and_new_edit_resets_timer(self):
  f=Mock(return_value={});q=self.make(f);q.edit('o',now=0)
  self.assertFalse(q.submit(now=4.99));q.edit('office',now=4)
  self.assertFalse(q.submit(now=8.99));self.assertTrue(q.submit(now=9));result(q);f.assert_called_once_with('office')
 def test_force_search_is_immediate_but_not_duplicate(self):
  f=Mock(return_value={});q=self.make(f);q.edit('office',now=5)
  self.assertTrue(q.submit(now=5,force=True));result(q);self.assertFalse(q.submit(now=20));self.assertEqual(f.call_count,1)
 def test_stale_slow_result_cannot_replace_newer_query(self):
  entered=threading.Event();release=threading.Event()
  def fetch(text):
   if text=='old':entered.set();release.wait(1)
   return text
  q=self.make(fetch);q.edit('old');q.submit(force=True);self.assertTrue(entered.wait(1))
  q.edit('new');q.submit(force=True);release.set();r=result(q);self.assertEqual((r[1],r[2]),('new','new'))
 def test_only_latest_queued_edit_is_requested(self):
  entered=threading.Event();release=threading.Event();calls=[]
  def fetch(text):
   calls.append(text)
   if text=='one':entered.set();release.wait(1)
   return text
  q=self.make(fetch);q.edit('one');q.submit(force=True);entered.wait(1)
  for text in ('two','three','four'):q.edit(text);q.submit(force=True)
  release.set();r=result(q);self.assertEqual(r[2],'four');self.assertEqual(calls,['one','four'])
 def test_return_to_query_uses_cached_results(self):
  f=Mock(side_effect=lambda t:t);q=self.make(f)
  for t in ('office','modern','office'):q.edit(t);q.submit(force=True);result(q)
  self.assertEqual(f.call_count,2)
 def test_empty_query_never_searches(self):
  f=Mock();q=self.make(f);q.edit('   ');self.assertFalse(q.submit(force=True));f.assert_not_called()
 def test_close_discards_inflight_result(self):
  entered=threading.Event();release=threading.Event()
  def fetch(t):entered.set();release.wait(1);return t
  q=self.make(fetch);q.edit('title');q.submit(force=True);entered.wait(1);q.close();release.set();q.worker.join(1);self.assertIsNone(q.poll());self.assertFalse(q.worker.is_alive())
 def test_network_error_is_retryable(self):
  f=Mock(side_effect=[OSError('offline'),{}]);q=self.make(f);q.edit('title');q.submit(force=True)
  self.assertIsNotNone(result(q)[3]);q.sent=-1;q.submit(force=True);self.assertIsNone(result(q)[3])
class SearchTests(unittest.TestCase):
 def test_only_two_media_types_and_relevance_order_is_preserved(self):
  rows=search.split_results(dict(results=[dict(id=1,media_type='person'),dict(id=4,media_type='movie'),dict(id=2,media_type='tv'),dict(id=1,media_type='movie'),dict(id=2,media_type='tv'),dict(id=5,media_type='tv',adult=True)]))
  self.assertEqual([r['id'] for r in rows['tv']],[2]);self.assertEqual([r['id'] for r in rows['movie']],[4,1])
 def test_completion_uses_known_prefix_not_unrelated_titles(self):
  self.assertEqual(search.complete('how i',['The Office','How I Met Your Mother']),'How I Met Your Mother');self.assertEqual(search.complete('office',['The Office']),'')
 def test_corrupt_results_are_skipped(self):
  self.assertEqual(search.split_results(dict(results=[None,dict(id=True,media_type='tv'),dict(id=0,media_type='movie')])),{'tv':[],'movie':[]})
class AudioTests(unittest.TestCase):
 def setUp(self):window.props={};xbmc.executeJSONRPC.reset_mock()
 def item(self,path='',token=''):
  return types.SimpleNamespace(getPath=lambda:path,getProperty=lambda k:token if k=='mdm.flix.preview' else '')
 def test_owned_preview_stays_muted(self):
  window.props[audio.OWNER]='owned';p=Mock();p.getPlayingItem.return_value=self.item(token='owned');audio.started(p);xbmc.executeJSONRPC.assert_not_called()
 def test_original_youtube_url_preserves_automatic_preview(self):
  self.assertTrue(audio.automatic_preview(self.item('plugin://plugin.video.youtube/play/?mdm_preview=owned'),'owned'))
 def test_manual_trailer_unmutes_and_clears_stale_owner(self):
  window.props[audio.OWNER]='stale';p=Mock();p.getPlayingItem.return_value=self.item('plugin://plugin.video.youtube/play/?video_id=foo');audio.started(p)
  sent=json.loads(xbmc.executeJSONRPC.call_args.args[0]);self.assertEqual(sent['params'],{'mute':False});self.assertNotIn(audio.OWNER,window.props)
 def test_feature_unmutes_even_without_a_previous_preview(self):
  p=Mock();p.getPlayingItem.return_value=self.item('/normal.mkv');audio.started(p);self.assertEqual(json.loads(xbmc.executeJSONRPC.call_args.args[0])['method'],'Application.SetMute')
 def test_unowned_or_other_plugin_cannot_claim_preview(self):
  self.assertFalse(audio.automatic_preview(self.item('plugin://other/play/?mdm_preview=owned'),'owned'));self.assertFalse(audio.automatic_preview(self.item(token='owned'),''))
if __name__=='__main__':unittest.main()
