"""Only owned automatic previews may start muted; all deliberate video is audible."""
import json
from urllib.parse import parse_qs, urlsplit
import xbmc
import xbmcgui

OWNER = 'mdm_preview_audio_owner'

def unmute():
    try:
        result = json.loads(xbmc.executeJSONRPC(json.dumps(dict(jsonrpc='2.0', id=1,
            method='Application.SetMute', params=dict(mute=False)))))
        return result.get('result') is False
    except (RuntimeError, ValueError, TypeError):return False

def automatic_preview(item, owner):
    if not owner:return False
    try:
        if item.getProperty('mdm.flix.preview') == owner:return True
        for path in (item.getProperty('original_listitem_url'), item.getPath()):
            url=urlsplit(path)
            if (url.scheme == 'plugin' and url.netloc == 'plugin.video.youtube'
                    and parse_qs(url.query).get('mdm_preview') == [owner]):return True
    except (RuntimeError, ValueError, AttributeError):pass
    return False

def started(player):
    try:
        if not player.isPlayingVideo():return
        home=xbmcgui.Window(10000)
        if not automatic_preview(player.getPlayingItem(), home.getProperty(OWNER)):
            home.clearProperty(OWNER)
            unmute()
    except (RuntimeError, AttributeError):pass
