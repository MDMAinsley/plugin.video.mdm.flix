"""Network-free display metadata owned by the actual MDM playback identity."""
import xbmcgui

PROPERTIES=('mdm_player_title','mdm_player_episode','mdm_player_heading','mdm_playing_episode')

def native_tags(listitem,item):
    try:
        tag=listitem.getVideoInfoTag()
        tag.setTitle(item['title'])
        tag.setMediaType('episode' if item['media_type']=='episode' else 'movie')
        if item['media_type']=='episode':
            tag.setTvShowTitle(item.get('tvshowtitle',''))
            tag.setSeason(item['season']);tag.setEpisode(item['episode'])
        if item.get('plot'):tag.setPlot(item['plot'])
        if item.get('year'):tag.setYear(item['year'])
    except (RuntimeError,AttributeError,TypeError):pass

def labels(item):
    if item['media_type']=='episode':
        title=item.get('tvshowtitle') or item['title']
        detail=f"S{item['season']:02d} E{item['episode']:02d}"
        if item['title']!=title:detail+=' · '+item['title']
        return title,detail
    return item['title'],''

def clear():
    home=xbmcgui.Window(10000)
    for key in PROPERTIES:home.clearProperty(key)

def publish(candidate):
    clear()
    if not candidate:return
    item=candidate['item'];title,detail=labels(item);home=xbmcgui.Window(10000)
    home.setProperty('mdm_player_title',title)
    home.setProperty('mdm_player_episode',detail)
    home.setProperty('mdm_player_heading',title+(' · '+detail if detail else ''))
    home.setProperty('mdm_playing_episode','true' if item['media_type']=='episode' else 'false')
