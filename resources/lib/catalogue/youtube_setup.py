"""Confirmed YouTube builds and one-time, account-preserving trailer setup."""
import json
import re
import time
from urllib.parse import parse_qsl, urlsplit
import xbmc
import xbmcaddon
import xbmcgui

YOUTUBE = 'plugin.video.youtube'
FLIX = 'plugin.video.mdm.flix'
APPROVED = frozenset({'7.4.4a+mdm.2'})
MINIMUM = '7.4.4a+mdm.2'
WIZARD_RUN = 1767970800
OFFERED = 'youtube_trailer_setup_offered'
STATUS = 'mdm_trailer_status'
TITLE = 'MDM trailer setup'
PRESET = {
    'kodion.video.quality.isa': 'true',
    'kodion.mpd.videos': 'true',
    'kodion.mpd.stream.select': '3',
    'kodion.video.quality.ask': 'false',
    'kodion.subtitle.download': 'false',
    'youtube.http.idle_sleep': 'true',
    'youtube.http.stream_redirect': 'false',
    'kodion.setup_wizard.forced_runs': str(WIZARD_RUN),
    'kodion.setup_wizard': 'false',
}


def rpc(method, **params):
    try:
        result = json.loads(xbmc.executeJSONRPC(json.dumps(dict(jsonrpc='2.0', id=1, method=method, params=params))))
        return result if isinstance(result, dict) else {}
    except (RuntimeError, ValueError, TypeError):
        return {}


def check():
    state = dict(code='unavailable', version='unknown', installed=False, enabled=False, approved=False)
    reply = rpc('Addons.GetAddonDetails', addonid=YOUTUBE, properties=['version', 'enabled'])
    row = reply.get('result', {}).get('addon') if isinstance(reply.get('result'), dict) else None
    if not isinstance(row, dict):
        error = reply.get('error')
        if isinstance(error, dict) and error.get('code') == -32602:state['code'] = 'missing'
        return state
    version = row.get('version')
    if isinstance(version, str) and re.fullmatch(r'[0-9][A-Za-z0-9.+_-]{0,63}', version):state['version'] = version
    state.update(installed=True, enabled=row.get('enabled') is True, approved=state['version'] in APPROVED)
    if not state['approved']:state['code'] = 'unverified';return state
    if not state['enabled']:state['code'] = 'disabled';return state
    try:
        youtube = xbmcaddon.Addon(YOUTUBE)
        configured = (youtube.getSetting('kodion.setup_wizard').lower() == 'false'
                      and int(youtube.getSetting('kodion.setup_wizard.forced_runs')) >= WIZARD_RUN)
    except (RuntimeError, ValueError, TypeError):
        configured = False
    state['code'] = 'ready' if configured else 'setup'
    return state


def apply_preset(addon):
    # Only confirmed builds are ever configured. Account/token/history files
    # and settings are deliberately outside this narrow playback preset.
    state = check()
    if state['code'] == 'ready':return True
    if state['code'] != 'setup':return False
    youtube = xbmcaddon.Addon(YOUTUBE)
    desired = dict(PRESET)
    desired['kodion.mpd.quality.selection'] = '3' if addon.getSetting('device_quality_max') == '720p' else '4'
    previous = {}
    written = []
    try:
        previous = {key: youtube.getSetting(key) for key in desired}
        if any(not isinstance(value, str) or not value for value in previous.values()):return False
        for key, value in desired.items():
            written.append(key)
            youtube.setSetting(key, value)
            if youtube.getSetting(key).lower() != value.lower():raise RuntimeError('setting_not_saved')
        if check()['code'] != 'ready':raise RuntimeError('setup_incomplete')
        return True
    except (RuntimeError, ValueError, TypeError):
        for key in reversed(written):
            try:youtube.setSetting(key, previous[key])
            except (RuntimeError, ValueError, TypeError):pass
        return False


def stamp(state):
    mode = xbmcgui.Window(10000).getProperty('mdm_home_mode') or 'Flix'
    return ':'.join((state['code'], state['version'], mode))


def open_repository():
    repo = 'repository.mdm.repo.dev' if xbmc.getCondVisibility('System.AddonIsEnabled(repository.mdm.repo.dev)') else 'repository.mdm.repo'
    xbmc.executebuiltin('ActivateWindow(addonbrowser,addons://' + repo + '/xbmc.addon.video/,return)')


def offer(addon=None, automatic=False):
    addon = addon or xbmcaddon.Addon(FLIX)
    state = check()
    if automatic and (state['code'] in ('ready', 'unavailable') or addon.getSetting(OFFERED) == stamp(state)):
        return state['code'] == 'ready'
    dialog = xbmcgui.Dialog()
    if state['code'] == 'unavailable':
        dialog.notification(TITLE, 'YouTube is temporarily unavailable. Try again after Kodi finishes updating.')
        return False
    addon.setSetting(OFFERED, stamp(state))
    if state['code'] in ('missing', 'unverified'):
        if dialog.yesno(TITLE, 'Flix trailers use the tested YouTube (MDM Patched) build. '
                        'Open the MDM repository and select version ' + MINIMUM + '? Your existing YouTube sign-in can be kept.',
                        yeslabel='Open MDM repository', nolabel='Later'):
            open_repository()
        return False
    if state['code'] == 'disabled':
        if not dialog.yesno(TITLE, 'Enable YouTube (MDM Patched) for trailer playback?', yeslabel='Enable', nolabel='Later'):
            return False
        rpc('Addons.SetAddonEnabled', addonid=YOUTUBE, enabled=True)
        state = check()
        if state['code'] not in ('ready', 'setup'):
            dialog.notification(TITLE, 'YouTube could not be enabled. Check Kodi Add-ons.')
            return False
    if state['code'] == 'ready':
        if not automatic:
            dialog.ok(TITLE, 'YouTube (MDM Patched) ' + state['version'] + ' is configured. '
                      'Automatic trailer previews run in Full mode; Watch Trailer remains available on demand.')
        return True
    if not dialog.yesno(TITLE, 'Set up recommended Kodi trailer playback once? '
                        'This enables automatic quality selection up to 1080p (720p on limited profiles). '
                        'Your YouTube account and sign-in are kept.', yeslabel='Set up trailers', nolabel='Later'):
        return False
    if not apply_preset(addon):
        dialog.notification(TITLE, 'Setup could not be saved. Please try again later.')
        return False
    xbmcgui.Window(10000).setProperty(STATUS, 'ready')
    dialog.notification(TITLE, 'Trailer playback configured.')
    return True


def ensure_ready():
    return check()['code'] == 'ready' or offer()


class WatchSetup:
    """Offer setup only on an idle MDM Home/Flix menu, never over playback."""
    def __init__(self, addon):
        self.addon = addon
        self.next_check = time.monotonic() + 8
        self.offered = None

    def tick(self):
        now = time.monotonic()
        if now < self.next_check:return
        self.next_check = now + 10
        if xbmc.Player().isPlaying() or xbmc.getCondVisibility('System.HasActiveModalDialog | Container.IsUpdating'):return
        window = xbmcgui.getCurrentWindowId()
        mdm_home = window == 10000 and xbmc.getSkinDir() == 'skin.mdm.skin'
        folder = xbmc.getInfoLabel('Container.FolderPath') or ''
        action = dict(parse_qsl(urlsplit(folder).query)).get('action', 'home')
        flix_menu = (window == 10025 and folder.startswith('plugin://' + FLIX + '/')
                     and action in ('home', 'tools'))
        if not (mdm_home or flix_menu):return
        state = check()
        xbmcgui.Window(10000).setProperty(STATUS, state['code'])
        if state['code'] in ('ready', 'unavailable'):return
        current = stamp(state)
        if current == self.offered or current == self.addon.getSetting(OFFERED):return
        self.offered = current
        xbmc.executebuiltin('RunPlugin(plugin://' + FLIX + '/?action=trailer_setup&automatic=1)')
