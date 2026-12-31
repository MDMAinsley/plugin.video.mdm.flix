import importlib.util
from pathlib import Path
import sys,types,unittest
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[1]
if not (ROOT/'resources/lib/catalogue/title_children.py').exists():ROOT=Path('E:/lewis/Documents/MDM_Kodi_Addons/src/plugin.video.mdm.flix')

class Error(Exception):pass
class Control:
 def __init__(self):self.text='';self.enabled=True
 def setText(self,v):self.text=v
 def setLabel(self,v):self.text=v
 def setImage(self,v):self.image=v
 def setEnabled(self,v):self.enabled=v
class Dialog:
 action='back';last=None
 def __init__(self,*args):self.controls={};Dialog.last=self
 def getControl(self,i):return self.controls.setdefault(i,Control())
 def setFocusId(self,i):self.focus=i
 def close(self):self.closed=True
 def doModal(self):
  self.onInit()
  if Dialog.action=='back':self.onAction(types.SimpleNamespace(getId=lambda:92))
  else:self.onClick(Dialog.action)

class Children(unittest.TestCase):
 def setUp(self):
  modules={'xbmc':types.SimpleNamespace(), 'xbmcgui':types.SimpleNamespace(WindowXMLDialog=Dialog,getCurrentWindowDialogId=lambda:13001),
   'resources.lib.catalogue.tmdb':types.SimpleNamespace(TMDB=Mock(),CatalogueError=Error,number=lambda v,*_:int(v)),
   'resources.lib.catalogue.browse':types.SimpleNamespace(artwork=Mock(),info=Mock()),
   'resources.lib.catalogue.live_query':types.SimpleNamespace(Query=Mock())}
  self.patch=patch.dict(sys.modules,modules);self.patch.start();self.addCleanup(self.patch.stop)
  spec=importlib.util.spec_from_file_location('children_test',ROOT/'resources/lib/catalogue/title_children.py');self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
 def test_recommendations_use_exact_series_identity_not_generic_tv(self):
  c=Mock();c.request.return_value={'results':[{'id':2,'name':'Related'}]}
  self.assertEqual(self.module.recommendations(c,'tv',2316)[0]['id'],2)
  c.request.assert_called_once_with('tv/2316/recommendations',{'page':1},field='results')
 def test_movie_recommendations_remain_movies(self):
  c=Mock();c.request.return_value={'results':[{'id':2,'media_type':'tv'},{'id':3,'media_type':'movie'}]}
  self.assertEqual([r['id'] for r in self.module.recommendations(c,'movie',1)],[3])
 def test_adult_duplicate_self_invalid_and_huge_lists_are_bounded(self):
  c=Mock();c.request.return_value={'results':[{'id':1},{'id':True},{'id':-2},{'id':2,'adult':True},{'id':3},{'id':3}]+[{'id':x} for x in range(4,100)]}
  rows=self.module.recommendations(c,'tv',1)
  self.assertEqual(len(rows),20);self.assertEqual(rows[0]['id'],3);self.assertEqual(len({r['id'] for r in rows}),20)
 def test_empty_recommendations_use_only_same_title_similar_endpoint(self):
  c=Mock();c.request.side_effect=[{'results':[]},{'results':[{'id':8}]}]
  self.assertEqual(self.module.recommendations(c,'tv',1),[{'id':8}])
  self.assertEqual(c.request.call_args.args[0],'tv/1/similar')
 def test_recommendation_error_can_fall_back_to_similar(self):
  c=Mock();c.request.side_effect=[Error(),{'results':[{'id':8}]}]
  self.assertEqual(self.module.recommendations(c,'movie',1),[{'id':8}])
 def test_total_failure_is_not_presented_as_unrelated_popular_results(self):
  c=Mock();c.request.side_effect=Error()
  with self.assertRaises(Error):self.module.recommendations(c,'tv',1)
  self.assertEqual(c.request.call_count,2)
 def row(self,aired=True):return dict(episode=4,name='Episode name',label='4. Episode name',detail='22 min',plot='The selected episode description.',image='still',aired=aired)
 def test_back_from_episode_returns_no_play_action_and_keeps_cached_plot(self):
  Dialog.action='back'
  self.assertIsNone(self.module.episode(Mock(),'Show',2,self.row(),2316))
  self.assertEqual(Dialog.last.getControl(11).text,'The selected episode description.')
  self.assertIn('S2 E4',Dialog.last.getControl(13).text)
 def test_episode_has_explicit_autoplay_and_source_select(self):
  for button,choice in [(101,'autoplay'),(102,'sources')]:
   Dialog.action=button;self.assertEqual(self.module.episode(Mock(),'Show',2,self.row(),2316),choice)
 def test_future_episode_can_be_read_without_becoming_playable(self):
  Dialog.action='back';self.module.episode(Mock(),'Show',2,self.row(False),2316)
  self.assertFalse(Dialog.last.getControl(101).enabled);self.assertFalse(Dialog.last.getControl(102).enabled)
  self.assertEqual(Dialog.last.getControl(11).text,'The selected episode description.')

if __name__=='__main__':unittest.main()
