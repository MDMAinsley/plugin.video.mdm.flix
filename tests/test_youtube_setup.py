import importlib.util,json,sys,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]

class Addon:
    def __init__(self,values):self.values=dict(values);self.writes=[];self.fail=None
    def getSetting(self,key):return self.values.get(key,'')
    def setSetting(self,key,value):
        self.writes.append((key,value))
        if key==self.fail:self.fail=None;return
        self.values[key]=value
class Window:
    def __init__(self):self.values={'mdm_home_mode':'Basic'}
    def getProperty(self,key):return self.values.get(key,'')
    def setProperty(self,key,value):self.values[key]=value

class Setup(unittest.TestCase):
    def setUp(self):
        self.window=Window();self.dialog=Mock();self.dialog.yesno.return_value=True
        self.flix=Addon({'device_quality_max':'1080p'})
        self.youtube=Addon({'kodion.setup_wizard':'true','kodion.setup_wizard.forced_runs':'0',
            'kodion.video.quality.isa':'false','kodion.mpd.videos':'false','kodion.mpd.stream.select':'4',
            'kodion.video.quality.ask':'true','kodion.subtitle.download':'true','youtube.http.idle_sleep':'false',
            'youtube.http.stream_redirect':'false','kodion.mpd.quality.selection':'3',
            'account_token':'private-fixture','personal_api_key':'private-fixture'})
        self.row={'version':'7.4.4a+mdm.2','enabled':True};self.error=None;self.rpc_calls=[]
        def rpc(raw):
            data=json.loads(raw);self.rpc_calls.append(data)
            if data['method']=='Addons.SetAddonEnabled':self.row['enabled']=True;return '{"result":"OK"}'
            return json.dumps({'error':self.error} if self.error else {'result':{'addon':self.row}})
        self.player=Mock();self.player.isPlaying.return_value=False
        self.xbmc=types.SimpleNamespace(executeJSONRPC=Mock(side_effect=rpc),executebuiltin=Mock(),Player=lambda:self.player,
            getCondVisibility=Mock(return_value=False),getSkinDir=lambda:'skin.mdm.skin',getInfoLabel=lambda _: 'plugin://plugin.video.mdm.flix/')
        gui=types.SimpleNamespace(Window=lambda _:self.window,Dialog=lambda:self.dialog,getCurrentWindowId=lambda:10000)
        addons=types.SimpleNamespace(Addon=lambda name:self.youtube if name=='plugin.video.youtube' else self.flix)
        with patch.dict(sys.modules,{'xbmc':self.xbmc,'xbmcgui':gui,'xbmcaddon':addons}):
            spec=importlib.util.spec_from_file_location('youtube_setup_fixture',ROOT/'resources/lib/catalogue/youtube_setup.py')
            self.m=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.m)

    def configured(self):
        self.youtube.values['kodion.setup_wizard']='false'
        self.youtube.values['kodion.setup_wizard.forced_runs']=str(self.m.WIZARD_RUN)

    def test_first_install_requires_the_tested_build(self):
        node=ET.parse(ROOT/'addon.xml').getroot().find('./requires/import[@addon="plugin.video.youtube"]')
        self.assertEqual(node.get('version'),self.m.MINIMUM);self.assertNotEqual(node.get('optional'),'true')

    def test_unverified_older_and_newer_builds_cannot_be_configured(self):
        for version in ['7.4.4','7.4.4a+mdm.1','7.4.5','99.0.0']:
            self.row['version']=version
            self.assertEqual(self.m.check()['code'],'unverified');self.assertFalse(self.m.apply_preset(self.flix))
        self.assertEqual(self.youtube.writes,[])

    def test_setup_preserves_account_values_and_finishes_wizard_once(self):
        self.assertTrue(self.m.apply_preset(self.flix))
        self.assertEqual(self.m.check()['code'],'ready')
        self.assertEqual(self.youtube.values['account_token'],'private-fixture')
        self.assertEqual(self.youtube.values['personal_api_key'],'private-fixture')
        self.assertEqual(self.youtube.values['kodion.mpd.quality.selection'],'4')
        self.assertEqual(self.youtube.values['youtube.http.stream_redirect'],'false')

    def test_existing_configured_users_are_not_reset_or_prompted(self):
        self.configured();before=dict(self.youtube.values)
        self.assertTrue(self.m.apply_preset(self.flix));self.assertTrue(self.m.offer(self.flix,automatic=True))
        self.assertEqual(self.youtube.values,before);self.assertEqual(self.youtube.writes,[]);self.dialog.yesno.assert_not_called()

    def test_failed_setting_write_rolls_back_the_playback_preset(self):
        before=dict(self.youtube.values);self.youtube.fail='kodion.setup_wizard'
        self.assertFalse(self.m.apply_preset(self.flix));self.assertEqual(self.youtube.values,before)

    def test_720p_device_profile_keeps_its_trailer_limit(self):
        self.flix.values['device_quality_max']='720p'
        self.assertTrue(self.m.apply_preset(self.flix));self.assertEqual(self.youtube.values['kodion.mpd.quality.selection'],'3')

    def test_later_keeps_youtube_untouched_and_does_not_repeat_automatic_offer(self):
        self.dialog.yesno.return_value=False
        self.assertFalse(self.m.offer(self.flix,automatic=True));self.assertFalse(self.m.offer(self.flix,automatic=True))
        self.assertEqual(self.dialog.yesno.call_count,1);self.assertEqual(self.youtube.writes,[])

    def test_disabled_confirmed_build_can_enable_and_configure_in_one_flow(self):
        self.row['enabled']=False
        self.assertTrue(self.m.offer(self.flix));self.assertEqual(self.m.check()['code'],'ready')
        self.assertTrue(any(r['method']=='Addons.SetAddonEnabled' for r in self.rpc_calls))

    def test_unverified_build_is_not_silently_enabled_or_replaced(self):
        self.row.update(version='7.4.5',enabled=False);self.dialog.yesno.return_value=False
        self.assertFalse(self.m.offer(self.flix));self.assertFalse(any(r['method']=='Addons.SetAddonEnabled' for r in self.rpc_calls))
        self.xbmc.executebuiltin.assert_not_called()

    def test_update_in_progress_is_not_misreported_as_missing(self):
        self.error={'code':-32603};self.assertEqual(self.m.check()['code'],'unavailable')
        self.assertFalse(self.m.offer(self.flix,automatic=True));self.dialog.yesno.assert_not_called()

    def test_idle_watcher_never_interrupts_video_or_modal_dialog(self):
        with patch.object(self.m.time,'monotonic',return_value=100):watch=self.m.WatchSetup(self.flix)
        self.player.isPlaying.return_value=True
        with patch.object(self.m.time,'monotonic',return_value=120):watch.tick()
        self.player.isPlaying.return_value=False;self.xbmc.getCondVisibility.return_value=True
        with patch.object(self.m.time,'monotonic',return_value=140):watch.tick()
        self.xbmc.executebuiltin.assert_not_called()

    def test_basic_setup_is_offered_once_and_full_mode_can_offer_after_later(self):
        with patch.object(self.m.time,'monotonic',return_value=100):watch=self.m.WatchSetup(self.flix)
        with patch.object(self.m.time,'monotonic',return_value=120):watch.tick()
        with patch.object(self.m.time,'monotonic',return_value=140):watch.tick()
        self.assertEqual(self.xbmc.executebuiltin.call_count,1)
        self.window.values['mdm_home_mode']='Full'
        with patch.object(self.m.time,'monotonic',return_value=160):watch.tick()
        self.assertEqual(self.xbmc.executebuiltin.call_count,2)

if __name__=='__main__':unittest.main()
