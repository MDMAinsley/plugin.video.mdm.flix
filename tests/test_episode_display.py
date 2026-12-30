import importlib.util,sys,types,unittest,xml.etree.ElementTree as E
from pathlib import Path
from unittest.mock import patch
F=Path(__file__).resolve().parents[1];R=F.parent
class Window:
    def __init__(self):self.props={}
    def setProperty(self,k,v):self.props[k]=v
    def clearProperty(self,k):self.props.pop(k,None)
window=Window()
with patch.dict(sys.modules,{'xbmcgui':types.SimpleNamespace(Window=lambda _:window)}):
    spec=importlib.util.spec_from_file_location('episode_display',F/'resources/lib/playback/display.py');display=importlib.util.module_from_spec(spec);spec.loader.exec_module(display)
class Tag:
    def __init__(self):self.values={}
    def setTitle(self,v):self.values['title']=v
    def setMediaType(self,v):self.values['type']=v
    def setTvShowTitle(self,v):self.values['show']=v
    def setSeason(self,v):self.values['season']=v
    def setEpisode(self,v):self.values['episode']=v
    def setPlot(self,v):self.values['plot']=v
    def setYear(self,v):self.values['year']=v
class Display(unittest.TestCase):
    def setUp(self):window.props={};self.item=dict(media_type='episode',title='A New Low',tvshowtitle='Miranda',season=2,episode=4,plot='Plot',year=2010)
    def test_episode_header_comes_from_identity_not_stream_filename(self):
        display.publish(dict(item=self.item));self.assertEqual(window.props['mdm_player_title'],'Miranda');self.assertEqual(window.props['mdm_player_episode'],'S02 E04 · A New Low')
    def test_specials_keep_season_zero(self):
        self.item['season']=0;self.assertTrue(display.labels(self.item)[1].startswith('S00 E04'))
    def test_native_episode_tags_are_attached(self):
        tag=Tag();display.native_tags(types.SimpleNamespace(getVideoInfoTag=lambda:tag),self.item)
        self.assertEqual(tag.values,dict(title='A New Low',type='episode',show='Miranda',season=2,episode=4,plot='Plot',year=2010))
    def test_movie_cannot_inherit_previous_episode(self):
        display.publish(dict(item=self.item));display.publish(dict(item=dict(media_type='movie',title='A Film')))
        self.assertEqual(window.props['mdm_player_episode'],'');self.assertEqual(window.props['mdm_player_heading'],'A Film');self.assertEqual(window.props['mdm_playing_episode'],'false')
    def test_unowned_playback_clears_all_owned_headings(self):
        display.publish(dict(item=self.item));display.publish(None);self.assertEqual(window.props,{})
    def test_stop_clears_properties(self):
        display.publish(dict(item=self.item));display.clear();self.assertEqual(window.props,{})
    def test_missing_show_name_keeps_episode_identity_without_duplicating_title(self):
        self.item['tvshowtitle']='';self.assertEqual(display.labels(self.item),('A New Low','S02 E04'))
class Layout(unittest.TestCase):
    def test_episode_rows_are_horizontal_and_fit_five_cards(self):
        for folder in (F/'resources/skins/Default/1080i',R/'skin.mdm.skin/xml'):
            root=E.parse(folder/'MDMTitleDetails.xml').getroot();row=root.find('.//control[@id="301"]')
            self.assertEqual(row.findtext('orientation'),'horizontal');self.assertGreaterEqual(int(row.findtext('width'))//int(row.find('itemlayout').get('width')),5)
            self.assertEqual(row.findtext('onup'),'300');self.assertEqual(row.findtext('ondown'),'104')
    def test_season_arrow_is_an_image_not_font_dependent(self):
        for folder in (F/'resources/skins/Default/1080i',R/'skin.mdm.skin/xml'):
            root=E.parse(folder/'MDMTitleDetails.xml').getroot()
            self.assertTrue(any(e.text=='buttons/spinctrl/arrow-light-down.png' for e in root.iter('texture')))
        self.assertNotIn("str(number)+'  v'",(F/'resources/lib/title_panel.py').read_text(encoding='utf-8'))
    def test_top_left_variables_have_owned_metadata_fallback_first(self):
        root=E.parse(R/'skin.mdm.skin/xml/Variables.xml').getroot()
        self.assertIn('mdm_player_title',root.find('./variable[@name="NowPlayingBreadcrumbsVar"]/value').text)
        self.assertIn('mdm_player_episode',root.find('./variable[@name="OSDSubLabelVar"]/value').text)
if __name__=='__main__':unittest.main()
