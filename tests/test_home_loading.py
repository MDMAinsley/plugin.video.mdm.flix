import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT/'resources/lib/catalogue/home_loading.py').exists():
    ROOT = Path('E:/lewis/Documents/MDM_Kodi_Addons/src/plugin.video.mdm.flix')


class Window:
    def __init__(self):
        self.values={'mdm_home_rows_contract':'2','mdm_home_mode':'Full','mdm_widget_mode':'autoplay'}
    def getProperty(self,k): return self.values.get(k,'')
    def setProperty(self,k,v): self.values[k]=v
    def clearProperty(self,k): self.values.pop(k,None)


class SerialLoading(unittest.TestCase):
    def setUp(self):
        self.window=Window();self.now=0;self.home=True;self.playing=False;self.updating=set();self.populated=True
        self.xbmc=Mock();self.gui=Mock();self.gui.Window.return_value=self.window
        self.xbmc.getCondVisibility.side_effect=self.condition
        self.modules=patch.dict(sys.modules,{'xbmc':self.xbmc,'xbmcgui':self.gui});self.modules.start();self.addCleanup(self.modules.stop)
        spec=importlib.util.spec_from_file_location('home_loading_test',ROOT/'resources/lib/catalogue/home_loading.py')
        self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
        self.loader=self.module.Loader(self.window,lambda:self.now)

    def condition(self,value):
        if value=='Window.IsActive(home)':return self.home
        if value=='Player.HasMedia':return self.playing
        if '.IsUpdating' in value:return int(value.split('(')[1].split(')')[0]) in self.updating
        if 'NumItems' in value:return self.populated
        return False

    def finish(self):
        slot,token,_=self.loader.active
        self.module.complete({'row':slot,'load_token':token})
        self.loader.tick()

    def loaded(self):
        self.loader.tick()
        while self.loader.active:self.finish()

    def test_first_row_is_only_provider_started(self):
        self.loader.tick()
        for _ in range(20):self.loader.tick()
        urls=[k for k in self.window.values if k.endswith('_url')]
        self.assertEqual(urls,['mdm_home_row_continue_url'])
        self.assertEqual(self.loader.active[0],'continue')

    def test_completion_waits_for_native_container_to_finish(self):
        self.loader.tick();self.updating.add(5300);self.finish()
        self.assertEqual(self.loader.active[0],'continue')
        self.updating.clear();self.loader.tick()
        self.assertEqual(self.loader.active[0],'next')

    def test_all_rows_complete_in_order_and_release_artwork_worker(self):
        self.loader.tick();seen=[]
        while self.loader.active:
            seen.append(self.loader.active[0]);self.finish()
        self.assertEqual(seen,['continue','next','my_list','movie','cinemas','tv'])
        self.assertEqual(self.window.getProperty('mdm_rows_ready'),'true')
        self.assertFalse(self.window.getProperty('mdm_home_loading'))

    def test_playback_and_title_dialog_pause_new_provider_work(self):
        self.playing=True;self.loader.tick();self.assertIsNone(self.loader.active)
        self.playing=False;self.home=False;self.loader.tick();self.assertIsNone(self.loader.active)
        self.home=True;self.loader.tick();self.assertEqual(self.loader.active[0],'continue')

    def test_progress_refresh_serializes_only_personal_rows(self):
        self.loaded();before=self.window.getProperty('mdm_home_row_movie_url')
        self.window.setProperty('mdm_home_continue_revision','new')
        self.loader.tick();self.assertEqual(self.loader.active[0],'continue')
        self.finish();self.assertEqual(self.loader.active[0],'next')
        self.finish();self.assertIsNone(self.loader.active)
        self.assertEqual(self.window.getProperty('mdm_home_row_movie_url'),before)

    def test_late_completion_cannot_finish_a_different_request(self):
        self.loader.tick();slot,token,_=self.loader.active
        self.module.complete({'row':slot,'load_token':'0'*32})
        self.loader.tick();self.assertEqual(self.loader.active[1],token)

    def test_idle_failed_provider_does_not_block_later_rows(self):
        self.loader.tick();self.now=61;self.loader.tick()
        self.assertEqual(self.loader.active[0],'next')

    def test_slow_running_provider_is_never_overlapped_even_after_timeout(self):
        self.loader.tick();self.updating.add(5300);self.now=120;self.loader.tick()
        self.assertEqual(self.loader.active[0],'continue')
        self.assertFalse(self.window.getProperty('mdm_home_row_next_url'))

    def test_tab_target_moves_pending_section_forward_without_interrupting_current(self):
        self.loader.tick();self.populated=False;self.window.setProperty('mdm_home_section_target','5200')
        self.finish();self.assertEqual(self.loader.active[0],'tv')
        self.populated=True;self.finish();self.xbmc.executebuiltin.assert_called_with('Control.SetFocus(5200)')

    def test_cached_section_navigation_is_immediate_during_another_refresh(self):
        self.loader.tick();self.window.setProperty('mdm_home_section_target','5200')
        self.loader.tick()
        self.xbmc.executebuiltin.assert_called_with('Control.SetFocus(5200)')
        self.assertEqual(self.loader.active[0],'continue')
        self.assertFalse(self.window.getProperty('mdm_home_row_next_url'))

    def test_empty_section_stays_home_instead_of_opening_kodi_directory(self):
        self.loaded();self.populated=False;self.window.setProperty('mdm_home_section_target','5500')
        self.loader.tick();self.xbmc.executebuiltin.assert_not_called()
        self.gui.Dialog.return_value.notification.assert_called_once()
        self.assertFalse(self.window.getProperty('mdm_home_section_target'))


if __name__=='__main__':unittest.main()
