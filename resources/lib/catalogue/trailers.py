"""On-demand title trailers, separate from feature playback and tracking."""
import json
import re
import time
from collections import deque
from urllib.parse import urlencode
from uuid import uuid4

import xbmc
import xbmcgui

from resources.lib.catalogue.tmdb import TMDB, CatalogueError, number

YOUTUBE = 'plugin.video.youtube'
VIDEO_KEY = re.compile(r'[A-Za-z0-9_-]{11}')
REQUEST_ID = re.compile(r'[0-9a-f]{32}')
PLAY_REQUEST = 'mdm.flix.trailer.play_request'
BUSY = 'Container.IsUpdating | System.HasActiveModalDialog'
HOME_RAILS = (5300, 5500, 5400, 5700, 5100, 5200)


def candidates(data, identifier, language):
    if type(data.get('id')) is not int or data['id'] != identifier:
        raise CatalogueError('The trailer listing does not match this title.')
    rows = []
    for row in data['results'][:200]:
        if (isinstance(row, dict) and row.get('site') == 'YouTube'
                and row.get('type') == 'Trailer' and row.get('official') is True
                and isinstance(row.get('key'), str) and VIDEO_KEY.fullmatch(row['key'])
                and row.get('iso_639_1') in (language[:2], 'en', None)):
            rows.append(row)
    # Newest first within each preference. Never use arbitrary returned URLs.
    rows.sort(key=lambda row: str(row.get('published_at', ''))[:32], reverse=True)
    rows.sort(key=lambda row: row.get('iso_639_1') != language[:2])
    return rows


def find(addon, core, media, identifier, cancelled=lambda: False):
    if media not in ('movie', 'tv'):
        raise CatalogueError('Unknown trailer title type.')
    identifier = number(identifier, 1)
    client = TMDB(addon, core)
    languages = list(dict.fromkeys((client.language, 'en-US')))
    for language in languages:
        if cancelled():
            return None
        data = client.request(f'{media}/{identifier}/videos', {'language': language}, field='results', ttl=3600, refresh=True)
        rows = candidates(data, identifier, client.language)
        if cancelled():
            return None
        if rows:
            return rows[0]
    return None


def youtube_state():
    try:
        response = json.loads(xbmc.executeJSONRPC(json.dumps(dict(
            jsonrpc='2.0', id=1, method='Addons.GetAddonDetails',
            params={'addonid': YOUTUBE, 'properties': ['enabled']}))))
        return response['result']['addon']['enabled']
    except (ValueError, KeyError, TypeError):
        return None


def ready():
    state = youtube_state()
    if state is True:
        return True
    dialog = xbmcgui.Dialog()
    if state is False:
        if not dialog.yesno('Watch Trailer', 'Enable the YouTube add-on to play trailers?',
                            yeslabel='Enable YouTube', nolabel='Later'):
            return False
        xbmc.executeJSONRPC(json.dumps(dict(jsonrpc='2.0', id=1, method='Addons.SetAddonEnabled',
                                            params={'addonid': YOUTUBE, 'enabled': True})))
    else:
        if not dialog.yesno('Watch Trailer', 'Trailers play through Kodi’s YouTube add-on. Install it now?',
                            yeslabel='Install YouTube', nolabel='Later'):
            return False
        xbmc.executebuiltin('InstallAddon(plugin.video.youtube)', True)
    dialog.ok('Watch Trailer', 'Once YouTube is ready, choose Watch Trailer again.')
    return False


def video_url(key, **params):
    return 'plugin://plugin.video.youtube/play/?' + urlencode(dict(video_id=key, incognito='true', resume='false', mdm_request=uuid4().hex, **params))


LOADING = 'mdm_trailer_loading'

def mark_loading(window, token):
    window.setProperty(LOADING, token)


def clear_loading(window, token):
    if token and window.getProperty(LOADING) == token:
        window.clearProperty(LOADING)


def cancel_loading(window, token):
    # Close only the player-busy dialog owned by this expired attempt, never
    # an account prompt, error, source selector or unrelated feature playback.
    if token and window.getProperty(LOADING) == token:
        dialog = xbmcgui.getCurrentWindowDialogId()
        if dialog in (10138, 10160):
            xbmc.executebuiltin('Dialog.Close({},true)'.format(dialog))
        clear_loading(window, token)


def view_context():
    window_id = xbmcgui.getCurrentWindowId()
    if window_id == 10000:
        for rail in HOME_RAILS:
            if xbmc.getCondVisibility(f'Control.HasFocus({rail})'):
                return [window_id, rail, xbmc.getInfoLabel(f'Container({rail}).ListItem.Property(mdm_home_title)')]
    return [window_id, xbmc.getInfoLabel('Container.FolderPath')]


def pending_request(window):
    try:
        return json.loads(window.getProperty(PLAY_REQUEST))['expires'] > time.monotonic()
    except (ValueError, TypeError, KeyError):
        return False


def show(nav, addon, core, params):
    """Queue playback while keeping the originating Kodi window visible."""
    from resources.lib.playback.progress_ui import title_identity
    from resources.lib.playback.progress import ProgressError

    window=xbmcgui.Window(10000)
    window.clearProperty(PLAY_REQUEST)
    context = view_context()
    dialog = xbmcgui.Dialog()
    try:
        item = title_identity(params)
        media = 'movie' if item['media_type'] == 'movie' else 'tv'
        monitor = xbmc.Monitor()
        video = find(addon, core, media, item['tmdb_id'], monitor.abortRequested)
        if monitor.abortRequested():
            return
        if video is None:
            dialog.notification('Watch Trailer', 'No official trailer is listed for this title.')
            return
        if not ready() or context != view_context():
            return
    except (CatalogueError, ProgressError):
        dialog.notification('Watch Trailer', 'The trailer listing could not be loaded.')
        return
    xbmcgui.Window(10000).setProperty(PLAY_REQUEST, json.dumps({
        'id': uuid4().hex, 'key': video['key'], 'expires': time.monotonic() + 8,
        'context': context,
    }))


class TrailerPlayback:
    """A fresh, bounded native-player session for each explicit trailer request."""

    def __init__(self):
        self.window = xbmcgui.Window(10000)
        self.player = xbmc.Player()
        self.finished = deque(maxlen=32)
        self.pending = None
        self.settled = False
        self.path = self.session = None
        self.started = False
        self.deadline = 0
        self.window.clearProperty(LOADING)

    def owns_playback(self):
        if not self.path or not self.player.isPlayingVideo():
            return False
        try:
            item=self.player.getPlayingItem()
            return (item.getProperty('original_listitem_url') or item.getPath()) == self.path
        except RuntimeError:
            return False

    def release(self):
        clear_loading(self.window,self.session)
        self.path=self.session=None
        self.started=False
        self.deadline=0

    def drop_request(self, token):
        try:
            if json.loads(self.window.getProperty(PLAY_REQUEST))['id']==token:
                self.window.clearProperty(PLAY_REQUEST)
        except (ValueError,KeyError,TypeError):
            pass

    def maintain(self):
        if not self.path:return
        if self.owns_playback():
            try:self.started=self.started or self.player.getTime()>0
            except RuntimeError:pass
            if self.started:clear_loading(self.window,self.session)
        elif self.started:
            self.release()
        if self.path and time.monotonic()>=self.deadline and not self.started:
            cancel_loading(self.window,self.session)
            self.release()

    def tick(self, preview=None):
        self.maintain()
        try:
            request = json.loads(self.window.getProperty(PLAY_REQUEST))
            token, key, expires = request['id'], request['key'], request['expires']
            if not isinstance(token,str) or not isinstance(key,str) or not REQUEST_ID.fullmatch(token) or not VIDEO_KEY.fullmatch(key):
                return
            if token in self.finished:
                self.drop_request(token);return
            if time.monotonic() >= expires or request['context'] != view_context():
                self.finished.append(token);self.drop_request(token);return
            if self.pending != token:
                self.pending, self.settled = token, False
                if self.path:
                    if self.owns_playback():
                        self.player.stop()
                    else:
                        cancel_loading(self.window,self.session)
                    self.release()
                    return
            if xbmc.getCondVisibility(BUSY):
                self.settled = False;return
            if not self.settled:
                self.settled = True;return
            if preview is not None and not preview.interrupt():
                return
            # HasMedia may retain the previous item after EOF. Only a player
            # actually running media prevents this new request from opening.
            if self.player.isPlaying():
                self.finished.append(token);self.drop_request(token)
                xbmcgui.Dialog().notification('Watch Trailer','Stop the current video before playing a trailer.')
                return
            self.finished.append(token);self.drop_request(token)
            self.session=token
            self.path=video_url(key)
            self.started=False;self.deadline=time.monotonic()+20
            mark_loading(self.window,token)
            response=json.loads(xbmc.executeJSONRPC(json.dumps(dict(jsonrpc='2.0',id=1,method='Player.Open',
                           params=dict(item=dict(file=self.path),options=dict(resume=False))))))
            if 'error' in response:self.release()
        except (ValueError,TypeError,KeyError,RuntimeError):
            return

    def close(self):
        cancel_loading(self.window,self.session)
        self.release()
