"""Reconcile explicit Kodi language preferences once per owned playback.

Kodi retains control of special language modes, subtitle visibility, accessibility,
formatting and downloads. Manual track choices are never polled or reset.
"""
import xbmc
from resources.lib.playback.player_menu import rpc


def language(value):
    if not isinstance(value, str) or not value:
        return None
    value = value.strip().lower()
    if value == 'default':
        value = xbmc.getLanguage(xbmc.ISO_639_2)
    elif value in ('original', 'mediadefault', 'forced_only', 'forced only', 'none'):
        return None
    code = xbmc.convertLanguage(value, xbmc.ISO_639_2)
    return code.lower() if isinstance(code, str) and len(code) == 3 and code not in ('und', 'mis', 'mul', 'zxx') else None


def preference(setting):
    result = rpc('Settings.GetSettingValue', setting=setting)
    return language(result.get('value')) if isinstance(result, dict) else None


def matching(rows, current, wanted):
    if not wanted or language(current.get('language')) == wanted:
        return None
    for row in rows:
        if (isinstance(row, dict) and type(row.get('index')) is int
                and row['index'] >= 0 and language(row.get('language')) == wanted):
            return row['index']
    return None


def apply(player, candidate):
    if not candidate or not candidate.get('token'):
        return
    token = candidate['token']
    if getattr(player, '_language_token', None) == token:
        return
    # Claim before JSON-RPC: repeated AV notifications must preserve manual choices.
    player._language_token = token
    try:
        if not player.isPlayingVideo() or player.current_token() != token:
            return
        audio = preference('locale.audiolanguage')
        subtitle = preference('locale.subtitlelanguage')
        if not audio and not subtitle:
            return
        active = rpc('Player.GetActivePlayers') or []
        pid = next((r.get('playerid') for r in active if r.get('type') == 'video'), None)
        if type(pid) is not int:
            return
        props = rpc('Player.GetProperties', playerid=pid, properties=[
            'audiostreams', 'currentaudiostream', 'subtitles', 'currentsubtitle', 'subtitleenabled'])
        if not isinstance(props, dict) or player.current_token() != token:
            return
        index = matching(props.get('audiostreams') or [], props.get('currentaudiostream') or {}, audio)
        if index is not None:
            rpc('Player.SetAudioStream', playerid=pid, stream=index)
        # Retain Kodi's visibility/default decision, including Off and forced-only.
        current = props.get('currentsubtitle') or {}
        if props.get('subtitleenabled') and not current.get('isforced'):
            index = matching(props.get('subtitles') or [], current, subtitle)
            if index is not None and player.current_token() == token:
                rpc('Player.SetSubtitle', playerid=pid, subtitle=index, enable=True)
    except (RuntimeError, ValueError, TypeError, AttributeError):
        # A missing/malformed track or disappearing player must not stop playback.
        return
