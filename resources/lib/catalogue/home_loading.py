"""One Home directory provider at a time, including subsequent refreshes."""
from collections import deque
import re
import time
from urllib.parse import urlencode
import uuid

import xbmc
import xbmcgui

ROWS = (('continue', 5300), ('next', 5500), ('my_list', 5400),
        ('movie', 5100), ('cinemas', 5700), ('tv', 5200))
RAILS = dict(ROWS)
PREFIX = 'mdm_home_row_'


def complete(params):
    slot, token = params.get('row'), params.get('load_token')
    if slot not in RAILS or not isinstance(token, str) or not re.fullmatch('[0-9a-f]{32}', token):
        return
    window = xbmcgui.Window(10000)
    if window.getProperty(PREFIX + slot + '_expected') == token:
        window.setProperty(PREFIX + slot + '_done', token)


class Loader:
    def __init__(self, window=None, clock=time.monotonic):
        self.window = window if window is not None else xbmcgui.Window(10000)
        self.clock = clock
        self.config = None
        self.pending = deque()
        self.active = None
        self.seen = {}
        self.finished = set()

    def enqueue(self, slots):
        for slot in slots:
            if slot not in self.pending and (not self.active or self.active[0] != slot):
                self.pending.append(slot)

    def tick(self):
        window = self.window
        if window.getProperty('mdm_home_rows_contract') != '2':
            return
        # Providers already running may finish, but no new work competes with
        # normal playback, trailer playback or a title/search dialog.
        visible = xbmc.getCondVisibility('Window.IsActive(home)')
        playing = xbmc.getCondVisibility('Player.HasMedia')
        mode = window.getProperty('mdm_home_mode')
        if mode == 'Basic':
            return
        # Moving to a cached populated section is immediate, even while an
        # unrelated row is refreshing. It starts no provider or network work.
        target = window.getProperty('mdm_home_section_target')
        if target in {str(rail) for rail in RAILS.values()} and visible and not playing:
            if xbmc.getCondVisibility(f'Integer.IsGreater(Container({target}).NumItems,0)'):
                xbmc.executebuiltin(f'Control.SetFocus({target})')
                window.clearProperty('mdm_home_section_target')
        if self.active:
            slot, token, started = self.active
            updating = xbmc.getCondVisibility(f'Container({RAILS[slot]}).IsUpdating')
            done = window.getProperty(PREFIX + slot + '_done') == token
            if updating or (not done and self.clock() - started < 60):
                return
            self.active = None
            self.finished.add(slot)
        if not visible or playing:
            return
        config = (mode, window.getProperty('mdm_widget_mode'), window.getProperty('mdm_home_reload_revision'),
                  '8' if window.getProperty('mdm_home_row_limit') == '8' else '12')
        if config != self.config:
            self.config = config
            self.pending.clear()
            self.finished.clear()
            self.enqueue(RAILS)
            self.seen = {key: window.getProperty(key) for key in
                         ('mdm_home_continue_revision', 'mdm_home_my_list_revision', 'mdm_artwork_revision')}
            window.clearProperty('mdm_rows_ready')
        for key, slots in (('mdm_home_continue_revision', ('continue', 'next')),
                           ('mdm_home_my_list_revision', ('my_list',)),
                           ('mdm_artwork_revision', tuple(RAILS))):
            value = window.getProperty(key)
            if value != self.seen.get(key):
                self.seen[key] = value
                self.enqueue(slots)
        target = window.getProperty('mdm_home_section_target')
        requested = next((slot for slot, rail in ROWS if str(rail) == target), None)
        if requested:
            if requested in self.finished:
                if xbmc.getCondVisibility(f'Integer.IsGreater(Container({target}).NumItems,0)'):
                    xbmc.executebuiltin(f'Control.SetFocus({target})')
                else:
                    xbmcgui.Dialog().notification('MDM Flix', 'No titles in this section yet.')
                window.clearProperty('mdm_home_section_target')
            elif requested in self.pending:
                self.pending.remove(requested)
                self.pending.appendleft(requested)
        if not self.pending:
            window.clearProperty('mdm_home_loading')
            window.setProperty('mdm_rows_ready', 'true')
            return
        slot = self.pending.popleft()
        token = uuid.uuid4().hex
        media = 'tv' if slot == 'tv' else 'movie'
        params = dict(action='skin_widget', row=slot, media_type=media,
                      mode=config[1], load_token=token, limit=config[3])
        window.clearProperty(PREFIX + slot + '_done')
        window.setProperty(PREFIX + slot + '_expected', token)
        self.active = (slot, token, self.clock())
        window.setProperty(PREFIX + slot + '_url', 'plugin://plugin.video.mdm.flix/?' + urlencode(params))
        window.setProperty('mdm_home_loading', slot)
