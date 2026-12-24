import importlib.util,sys,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
BASE=Path(__file__).resolve().parents[1]/'resources/lib/catalogue'
class Failure(Exception):pass
class Logos(unittest.TestCase):
 def setUp(self):
  self.xbmc=Mock();self.gui=Mock();self.client=Mock(configured=True)
  self.tmdb=Mock(return_value=self.client)
  self.tmdb.image.side_effect=lambda value,size='w500':'https://image.tmdb.org/t/p/'+size+value if isinstance(value,str) and value.startswith('/') else ''
  module=types.ModuleType('resources.lib.catalogue.tmdb');module.TMDB=self.tmdb;module.CatalogueError=Failure
  self.invalidate=Mock();rows=types.ModuleType('resources.lib.home_rows');rows.invalidate=self.invalidate
  p=patch.dict(sys.modules,{'xbmc':self.xbmc,'xbmcgui':self.gui,'resources.lib.catalogue.tmdb':module,'resources.lib.home_rows':rows});p.start();self.addCleanup(p.stop)
  spec=importlib.util.spec_from_file_location('title_logos_under_test',BASE/'title_logos.py');self.m=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.m)
  self.core=Mock();self.core.cache.get_cache.return_value=None
  self.worker=self.m.TitleLogos(Mock(),self.core)
  self.xbmc.getInfoLabel.return_value=''
  self.focus=('plugin://plugin.video.mdm.flix/?action=home_title&media_type=episode&tmdb_id=1434&season=2&episode=1','tv',1434)
  self.worker.current=Mock(return_value=self.focus)
 def test_logo_belongs_to_the_requested_title_and_prefers_english(self):
  data=dict(id=1434,logos=[dict(file_path='/other.png',iso_639_1='fr'),dict(file_path='/plain.png',iso_639_1=None),dict(file_path='/english.png',iso_639_1='en')])
  self.assertTrue(self.m.choose_logo(data,1434).endswith('/english.png'))
  self.assertEqual(self.m.choose_logo(data,1),'')
 def test_rapid_browsing_does_not_make_image_requests(self):
  self.worker.tick();self.client.request.assert_not_called()
 def test_cached_logo_does_not_require_network(self):
  self.core.cache.get_cache.return_value={'url':'cached-logo'}
  self.worker.tick();self.client.request.assert_not_called()
  self.invalidate.assert_any_call('continue')
  self.invalidate.assert_any_call('my_list')
  self.worker.tick();self.assertEqual(self.invalidate.call_count,2)
 def test_response_after_focus_changes_is_not_published(self):
  self.worker.focus=self.focus;self.worker.since=-100
  self.client.request.return_value=dict(id=1434,logos=[dict(file_path='/title.png',iso_639_1='en')])
  self.worker.current.side_effect=[self.focus,('another','movie',1)]
  self.worker.tick();self.gui.Window.return_value.setProperty.assert_not_called()
 def test_missing_logo_is_cached_and_uses_text_fallback(self):
  self.worker.focus=self.focus;self.worker.since=-100
  self.client.request.return_value=dict(id=1434,logos=[])
  self.worker.tick()
  self.core.cache.set_cache.assert_called_once_with('plugin.video.mdm.flix:logo:v2:tv:1434',{'url':''},ttl=86400)
  self.invalidate.assert_not_called()
 def test_temporary_error_can_retry_without_repeated_requests(self):
  self.worker.focus=self.focus;self.worker.since=-100;self.client.request.side_effect=Failure()
  self.worker.tick();self.assertEqual(self.core.cache.set_cache.call_args.kwargs['ttl'],300)
 def test_svg_wordmarks_use_kodi_compatible_png_rendition(self):
  self.assertTrue(self.m.choose_logo(dict(id=1,logos=[dict(file_path='/wordmark.svg',iso_639_1='en')]),1).endswith('/wordmark.png'))
if __name__=='__main__':unittest.main()
