import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]

class Languages(unittest.TestCase):
    def setUp(self):
        self.settings={'locale.audiolanguage':'English','locale.subtitlelanguage':'English'}
        self.props=dict(audiostreams=[dict(index=0,language='fra'),dict(index=1,language='eng')],
                        currentaudiostream=dict(index=0,language='fra'),
                        subtitles=[dict(index=0,language='fra'),dict(index=1,language='eng')],
                        currentsubtitle=dict(index=0,language='fra'),subtitleenabled=True)
        self.actions=[]
        def rpc(method,**params):
            if method=='Settings.GetSettingValue':return dict(value=self.settings.get(params['setting']))
            if method=='Player.GetActivePlayers':return [dict(type='video',playerid=1)]
            if method=='Player.GetProperties':return self.props
            self.actions.append((method,params));return 'OK'
        codes={'english':'eng','eng':'eng','en':'eng','french':'fra','fra':'fra','fre':'fra','fr':'fra','german':'deu'}
        self.xbmc=types.SimpleNamespace(ISO_639_2=2,convertLanguage=lambda x,_:codes.get(x,''),getLanguage=lambda _:'eng')
        self.rpc=Mock(side_effect=rpc)
        modules={'xbmc':self.xbmc,'resources.lib.playback.player_menu':types.SimpleNamespace(rpc=self.rpc)}
        self.patch=patch.dict(sys.modules,modules);self.patch.start();self.addCleanup(self.patch.stop)
        spec=importlib.util.spec_from_file_location('languages_test',ROOT/'resources/lib/playback/language_preferences.py')
        self.m=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.m)
        self.player=types.SimpleNamespace(isPlayingVideo=lambda:True,current_token=lambda:'owned')
    def apply(self):self.m.apply(self.player,dict(token='owned'))
    def test_french_default_changes_to_explicit_english_audio_and_visible_subtitles(self):
        self.apply()
        self.assertEqual(self.actions,[('Player.SetAudioStream',dict(playerid=1,stream=1)),
                                       ('Player.SetSubtitle',dict(playerid=1,subtitle=1,enable=True))])
    def test_matching_track_keeps_native_codec_accessibility_and_default_choice(self):
        self.props['currentaudiostream']=dict(index=3,language='eng')
        self.props['currentsubtitle']=dict(index=1,language='eng')
        self.apply();self.assertEqual(self.actions,[])
    def test_audio_only_correction_does_not_enable_disabled_subtitles(self):
        self.props['subtitleenabled']=False;self.apply()
        self.assertEqual([m for m,_ in self.actions],['Player.SetAudioStream'])
    def test_special_modes_are_left_to_kodi(self):
        for value in ('original','mediadefault','forced_only','none'):
            self.assertIsNone(self.m.language(value))
        self.settings={'locale.audiolanguage':'mediadefault','locale.subtitlelanguage':'forced_only'}
        self.apply();self.assertEqual(self.actions,[])
    def test_ui_language_mode_resolves_through_kodi(self):
        self.settings['locale.audiolanguage']='default';self.apply()
        self.assertEqual(self.actions[0][1]['stream'],1)
    def test_missing_preferred_language_does_not_pick_arbitrary_track(self):
        self.settings={k:'German' for k in self.settings};self.apply();self.assertEqual(self.actions,[])
    def test_repeated_av_event_never_resets_manual_track_choice(self):
        self.apply();self.actions.clear();self.apply();self.assertEqual(self.actions,[])
    def test_non_mdm_content_and_previews_are_untouched(self):
        self.m.apply(self.player,None);self.rpc.assert_not_called()
    def test_handoff_during_preference_reads_does_not_change_new_video(self):
        self.player.current_token=Mock(side_effect=['owned','new-video']);self.apply();self.assertEqual(self.actions,[])
    def test_forced_subtitle_is_preserved(self):
        self.props['currentsubtitle']['isforced']=True;self.apply()
        self.assertEqual([m for m,_ in self.actions],['Player.SetAudioStream'])
    def test_settings_rpc_failure_is_harmless(self):
        self.rpc.return_value=None;self.rpc.side_effect=None;self.apply();self.assertEqual(self.actions,[])
    def test_language_aliases_and_untagged_streams(self):
        self.assertEqual(self.m.language('en'),'eng');self.assertEqual(self.m.language('fre'),'fra')
        self.assertIsNone(self.m.language(''));self.assertIsNone(self.m.language(None))

if __name__=='__main__':unittest.main()
