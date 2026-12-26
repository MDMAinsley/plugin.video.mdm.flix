"""Netflix-style title sheet. Explicit playback modes, quiet personal actions."""
import json
import sqlite3
from pathlib import Path
import time
from uuid import uuid4
import xbmc
import xbmcgui
from resources.lib.catalogue.tmdb import TMDB, CatalogueError, number
from resources.lib.catalogue.browse import artwork
from resources.lib.library_store import metadata, LibraryError
from resources.lib.personal_sync import Personal
from resources.lib.playback.progress_ui import continued, identity_params
from resources.lib.playback.viewing import Viewing
from resources.lib.playback.progress import ProgressError
from resources.lib.mdblist_client import MDBError


def build(addon, core, params):
    media = 'movie' if params.get('media_type') == 'movie' else 'tv'
    identifier = number(params.get('tmdb_id'), 1)
    client = TMDB(addon, core)
    raw = client.details(media, identifier)
    row = metadata(raw, media, identifier)
    target = {'media_type': media, 'tmdb_id': identifier}
    episode = None
    if media == 'tv':
        if 'season' in params and 'episode' in params:
            episode = dict(media_type='episode', tmdb_id=identifier, season=number(params['season']), episode=number(params['episode'],1))
        else:
            progress = continued(Viewing(addon), addon, core, series=identifier, limit=1)
            if progress:episode = identity_params(progress[0]['item'])
            else:
                seasons = [s['season_number'] for s in (raw.get('seasons') or []) if isinstance(s,dict) and type(s.get('season_number')) is int and s['season_number']>0]
                if seasons:
                    season = min(seasons)
                    rows = client.season(identifier, season).get('episodes') or []
                    first = next((e for e in rows if isinstance(e,dict) and type(e.get('episode_number')) is int and e['episode_number']>0 and isinstance(e.get('air_date'),str) and e['air_date'] and e['air_date']<=time.strftime('%Y-%m-%d')),None)
                    if first:episode=dict(media_type='episode',tmdb_id=identifier,season=season,episode=first['episode_number'])
        target = episode
    date=raw.get('release_date' if media=='movie' else 'first_air_date')
    meta = [date[:4] if isinstance(date,str) else '']
    if media=='movie' and type(raw.get('runtime')) is int and raw['runtime']>0:
        hours,minutes=divmod(raw['runtime'],60);meta.append((f'{hours}h ' if hours else '')+f'{minutes}m')
    if episode:meta.append(f"S{episode['season']} E{episode['episode']}")
    genres=[g.get('name') for g in (raw.get('genres') or []) if isinstance(g,dict) and isinstance(g.get('name'),str)]
    meta.extend(genres[:2])
    return dict(media=media,identifier=identifier,row=row,target=target,title=row['title'],plot=row['plot'],image=artwork(raw,addon=addon).get('fanart') or artwork(raw,addon=addon).get('poster'),subtitle='  ·  '.join(v for v in meta if v))


def command(model, action):
    if action in ('autoplay','sources'):
        if not model['target']:return None
        params=dict(model['target'], action=action, resume_mode='resume')
        return ('PlayMedia' if action=='autoplay' else 'ActivateWindow'),params
    if action=='episodes':return 'ActivateWindow',dict(action='tv_seasons',tmdb_id=model['identifier'],progress_labels='1')
    if action=='related':return 'ActivateWindow',dict(action='title_related',media_type=model['media'],tmdb_id=model['identifier'])
    if action=='trailer':return 'RunPlugin',dict(action='trailer_play',media_type=model['media'],tmdb_id=model['identifier'])
    return None


def quiesce():
    window=xbmcgui.Window(10000)
    if not window.getProperty('mdm_preview_service'):return True
    nonce=uuid4().hex;window.setProperty('mdm_preview_cancel',nonce)
    monitor=xbmc.Monitor();deadline=time.monotonic()+14
    while time.monotonic()<deadline:
        if window.getProperty('mdm_preview_cancelled')==nonce:return True
        if monitor.waitForAbort(.1):return False
    return False


def show(nav, addon, core, params):
    try:model=build(addon,core,params)
    except (CatalogueError,LibraryError,ProgressError,MDBError):
        xbmcgui.Dialog().notification('MDM Flix','This title could not be loaded. Please try again.');return
    personal=Personal(addon);home=xbmcgui.Window(10000)
    class Panel(xbmcgui.WindowXMLDialog):
        choice=None
        def onInit(self):
            self.getControl(10).setText(model['title']);self.getControl(11).setText(model['plot'])
            home.setProperty('mdm_title_image',model['image'] or '')
            self.getControl(13).setLabel(model['subtitle'])
            self.getControl(101).setEnabled(bool(model['target']));self.getControl(102).setEnabled(bool(model['target']))
            self.getControl(204).setVisible(model['media']=='tv')
            self.refresh_personal()
            key=home.getProperty('mdm_trailer_key')
            icon='up-firetv.png' if key=='firetv' else 'up-keyboard.png'
            home.setProperty('mdm_title_up_icon',str(Path(__file__).resolve().parents[1]/'skins/Default/media'/icon))
            home.setProperty('mdm_title_preview',json.dumps(dict(media=model['media'],id=model['identifier'],dialog=xbmcgui.getCurrentWindowDialogId(),nonce=uuid4().hex)))
            self.setFocusId(101 if model['target'] else 204)
        def refresh_personal(self):
            try:
                saved,rating=personal.value(model['media'],model['identifier'])
                backend=('MDBList · Sync pending' if personal.pending() else 'MDBList') if personal.account() else 'Local library'
            except (MDBError,LibraryError,OSError,sqlite3.Error):
                saved,rating=False,0;backend='Library temporarily unavailable'
            self.getControl(201).setLabel('✓ My List' if saved else '+ My List')
            self.getControl(202).setLabel('Liked' if rating==10 else 'Like (10/10)')
            self.getControl(14).setLabel(backend+(f'  ·  Your rating: {rating}/10' if rating else ''))
        def onClick(self, control):
            actions={101:'autoplay',102:'sources',104:'trailer',204:'episodes',205:'related'}
            if control in actions:self.choice=actions[control];self.close();return
            if control==105:self.close();return
            if control==206:
                if model['target']:
                    choice=xbmcgui.Dialog().select('More options',['Rescrape & Select','Rescrape & Auto','Local lists…'])
                    if choice in (0,1):self.choice='rescrape_select' if choice==0 else 'rescrape_auto';self.close();return
                    if choice==2:
                        from resources.lib.library_ui import action
                        action(addon,core,dict(action='library_manage',media_type=model['media'],tmdb_id=model['identifier']))
                return
            try:
                saved,rating=personal.value(model['media'],model['identifier'])
                if control==201:message=personal.edit(model['row'],'watchlist',int(not saved))
                elif control==202:message=personal.edit(model['row'],'rating',0 if rating==10 else 10)
                elif control==203:
                    selected=xbmcgui.Dialog().select('Your rating',['Clear rating']+[f'{i}/10' for i in range(1,11)])
                    if selected<0:return
                    message=personal.edit(model['row'],'rating',selected)
                else:return
                self.refresh_personal();xbmcgui.Dialog().notification('MDM Flix',message)
            except (MDBError,LibraryError,OSError,sqlite3.Error):xbmcgui.Dialog().notification('MDM Flix','Could not save. Check your MDBList connection and try again.')
        def onAction(self, action):
            if action.getId() in (9,10,92):self.close()
            elif action.getId()==3 and self.getFocusId() in (101,102,104) and home.getProperty('mdm_preview_active'):
                from resources.lib.catalogue.trailer_preview import request_fullscreen
                request_fullscreen();self.choice='promoted';self.close()
    dialog=Panel('MDMTitlePanel.xml',str(Path(__file__).resolve().parents[2]),'Default','1080i')
    home.setProperty('mdm_title_from_home','true' if xbmcgui.getCurrentWindowId()==10000 and home.getProperty('mdm_home_mode')=='Full' else 'false')
    try:dialog.doModal()
    finally:
        home.clearProperty('mdm_title_preview')
        home.clearProperty('mdm_title_from_home')
        home.clearProperty('mdm_title_image')
        home.clearProperty('mdm_title_up_icon')
    if dialog.choice in (None,'promoted'):return
    if not quiesce():
        xbmcgui.Dialog().notification('MDM Flix','The trailer is closing. Please try Play again.');return
    choice=dialog.choice
    action='autoplay' if choice=='rescrape_auto' else 'sources' if choice=='rescrape_select' else choice
    selection=command(model,action)
    if not selection:return
    kind,target=selection
    if choice.startswith('rescrape'):target['refresh']='1'
    url=nav.build_url(**target)
    xbmc.executebuiltin(f'ActivateWindow(Videos,{url},return)' if kind=='ActivateWindow' else f'{kind}({url})')


def related(nav, addon, core, params):
    from resources.lib.catalogue.browse import info,artwork
    from resources.lib.catalogue.cards import add_title
    client=TMDB(addon,core);media='movie' if params.get('media_type')=='movie' else 'tv';identifier=number(params.get('tmdb_id'),1)
    try:
        data=client.request(f'{media}/{identifier}/recommendations',{'page':number(params.get('page',1),1,500)},field='results')
        for raw in data['results'][:20]:
            if isinstance(raw,dict) and raw.get('adult') is not True and type(raw.get('id')) is int:
                details=info(raw,'movie' if media=='movie' else 'tvshow');add_title(nav,addon,details['title'],media,raw['id'],artwork=artwork(raw,addon=addon),info=details)
        page=number(params.get('page',1),1,500)
        if page<min(data.get('total_pages',1),500):nav.add_folder('More titles','title_related',params=dict(media_type=media,tmdb_id=identifier,page=page+1))
    except CatalogueError:xbmcgui.Dialog().notification('MDM Flix','Similar titles are unavailable. Please try again.')
    nav.end('movies' if media=='movie' else 'tvshows')
