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
    return dict(media=media,identifier=identifier,row=row,target=target,title=row['title'],plot=row['plot'],image=artwork(raw,addon=addon).get('fanart') or artwork(raw,addon=addon).get('poster'),subtitle='  ·  '.join(v for v in meta if v),seasons=[s for s in (raw.get('seasons') or []) if isinstance(s,dict) and type(s.get('season_number')) is int and s['season_number']>=0])


def command(model, action):
    if action in ('autoplay','sources'):
        if not model['target']:return None
        params=dict(model['target'], action=action, resume_mode='resume')
        return ('PlayMedia' if action=='autoplay' else 'ActivateWindow'),params
    if action=='episodes':return 'ActivateWindow',dict(action='tv_seasons',tmdb_id=model['identifier'],progress_labels='1')
    if action=='related':return 'RunPlugin',dict(action='title_related',media_type=model['media'],tmdb_id=model['identifier'])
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
        choice=None;closed=False;episode_query=None;episode_rows=[]
        def onInit(self):
            self.window_id=xbmcgui.getCurrentWindowDialogId()
            self.getControl(10).setText(model['title']);self.getControl(11).setText(model['plot'])
            home.setProperty('mdm_title_image',model['image'] or '')
            self.getControl(13).setLabel(model['subtitle'])
            self.getControl(101).setEnabled(bool(model['target']));self.getControl(102).setEnabled(bool(model['target']))
            self.getControl(204).setVisible(model['media']=='tv')
            self.getControl(300).setVisible(model['media']=='tv')
            self.getControl(301).setVisible(model['media']=='tv')
            self.getControl(302).setVisible(model['media']=='tv')
            if model['media']=='tv':
                from resources.lib.catalogue.live_query import Query
                self.episode_query=Query(lambda season: episode_rows(addon,core,model,int(season)),delay=0)
                initial=(model['target'] or {}).get('season',next((s['season_number'] for s in model['seasons'] if s['season_number']>0),1))
                self.season(initial)
            self.refresh_personal()
            key=home.getProperty('mdm_trailer_key')
            icon='up-firetv.png' if key=='firetv' else 'up-keyboard.png'
            home.setProperty('mdm_title_up_icon',str(Path(__file__).resolve().parents[1]/'skins/Default/media'/icon))
            home.setProperty('mdm_title_preview',json.dumps(dict(media=model['media'],id=model['identifier'],dialog=xbmcgui.getCurrentWindowDialogId(),nonce=uuid4().hex)))
            self.setFocusId(101 if model['target'] else 204)
        def pause_preview(self):
            home.clearProperty('mdm_title_preview')
            if quiesce():return True
            self.restore_preview()
            xbmcgui.Dialog().notification('MDM Flix','The trailer is closing. Please try again.')
            return False
        def restore_preview(self):
            home.setProperty('mdm_title_image',model['image'] or '')
            home.setProperty('mdm_title_from_home',origin_home)
            key=home.getProperty('mdm_trailer_key')
            icon='up-firetv.png' if key=='firetv' else 'up-keyboard.png'
            home.setProperty('mdm_title_up_icon',str(Path(__file__).resolve().parents[1]/'skins/Default/media'/icon))
            home.setProperty('mdm_title_preview',json.dumps(dict(media=model['media'],id=model['identifier'],dialog=self.window_id,nonce=uuid4().hex)))
        def refresh_personal(self):
            try:
                saved,rating=personal.value(model['media'],model['identifier'])
                backend=('MDBList · Sync pending' if personal.pending() else 'MDBList') if personal.account() else 'Local library'
            except (MDBError,LibraryError,OSError,sqlite3.Error):
                saved,rating=False,0;backend='Library temporarily unavailable'
            self.getControl(201).setLabel('My List · Added' if saved else '+ My List')
            self.getControl(202).setLabel(f'Rate · {rating}/10' if rating else 'Rate')
            self.getControl(14).setLabel(backend+(f'  ·  Your rating: {rating}/10' if rating else ''))
        def onClick(self, control):
            actions={101:'autoplay',102:'sources',104:'trailer'}
            if control in actions:self.choice=actions[control];self.close();return
            if control==205:
                if not self.pause_preview():return
                from resources.lib.catalogue.title_children import related
                outcome=related(nav,addon,core,dict(media_type=model['media'],tmdb_id=model['identifier']),model['title'])
                if outcome:self.choice='navigated';self.close()
                else:self.restore_preview();self.setFocusId(205)
                return
            if control==105:self.close();return
            if control==204:self.setFocusId(300);return
            if control==300:
                rows=model['seasons'];index=xbmcgui.Dialog().select('Season',[r.get('name') or ('Season '+str(r['season_number'])) for r in rows])
                if index>=0:self.season(rows[index]['season_number'])
                return
            if control==301:
                index=self.getControl(301).getSelectedPosition()
                if not 0<=index<len(self.episode_rows):return
                episode=self.episode_rows[index]
                if not self.pause_preview():return
                from resources.lib.catalogue.title_children import episode as episode_details
                choice=episode_details(addon,model['title'],self.selected_season,episode,model['identifier'])
                if choice:
                    model['target']=dict(media_type='episode',tmdb_id=model['identifier'],season=self.selected_season,episode=episode['episode'])
                    self.choice=choice;self.close()
                else:
                    self.restore_preview();self.setFocusId(301)
                return
            if control==203:self.other_lists();return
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
                elif control==202:
                    selected=xbmcgui.Dialog().select('Your rating',['Clear rating']+[f'{i}/10' for i in range(1,11)])
                    if selected<0:return
                    message=personal.edit(model['row'],'rating',selected)
                else:return
                self.refresh_personal();xbmcgui.Dialog().notification('MDM Flix',message)
            except (MDBError,LibraryError,OSError,sqlite3.Error):xbmcgui.Dialog().notification('MDM Flix','Could not save. Check your MDBList connection and try again.')
        def season(self,number):
            self.selected_season=number;self.episode_rows=[]
            self.getControl(300).setLabel('Specials' if number==0 else 'Season '+str(number))
            self.getControl(301).reset();self.getControl(302).setLabel('Loading episodes...')
            self.episode_query.edit(str(number));self.episode_query.sent=-1;self.episode_query.submit(force=True)
        def tick(self):
            if hasattr(self,'window_id') and not xbmc.getCondVisibility(f'Window.IsVisible({self.window_id})'):self.close();return
            if not self.episode_query:return
            result=self.episode_query.poll()
            if not result:return
            _,_,rows,error=result
            if error:self.getControl(302).setLabel('Could not load episodes. Choose the season to retry.');return
            self.episode_rows=rows;items=[]
            for row in rows:
                item=xbmcgui.ListItem(label=row['label'],label2=row['detail']);item.setArt({'thumb':row['image']});item.setProperty('progress',str(row['progress']));items.append(item)
            self.getControl(301).reset();self.getControl(301).addItems(items)
            target=model.get('target') or {}
            if target.get('season')==self.selected_season:
                index=next((i for i,row in enumerate(rows) if row['episode']==target.get('episode')),0)
                self.getControl(301).selectItem(index)
            self.getControl(302).setLabel('Episodes' if items else 'No episodes available yet')
        def other_lists(self):
            from resources.lib.library_store import Library
            library=Library(addon);rows=[r for r in library.lists() if r['id']!=1]
            if not rows:
                xbmcgui.Dialog().ok('Other lists on this device','Create a list in My Library first. My List uses your selected Local or MDBList watchlist.');return
            i=xbmcgui.Dialog().select('Add to a list on this device',[r['name'] for r in rows])
            if i>=0:library.add(model['row'],rows[i]['id']);xbmcgui.Dialog().notification('MDM Flix','Added to '+rows[i]['name'])
        def close(self):
            self.closed=True
            if self.episode_query:self.episode_query.close()
            super().close()
        def onAction(self, action):
            if action.getId()==117 and self.getFocusId()==201:self.other_lists();return
            if action.getId() in (9,10,92):self.close()
            elif action.getId()==3 and self.getFocusId() in (101,102,104) and home.getProperty('mdm_preview_active'):
                from resources.lib.catalogue.trailer_preview import request_fullscreen
                request_fullscreen();self.choice='promoted';self.close()
    dialog=Panel('MDMTitleDetails.xml',str(Path(__file__).resolve().parents[2]),'Default','1080i')
    home.setProperty('mdm_title_from_home','true' if xbmcgui.getCurrentWindowId()==10000 and home.getProperty('mdm_home_mode')=='Full' else 'false')
    origin_home=home.getProperty('mdm_title_from_home')
    try:
        dialog.show();monitor=xbmc.Monitor()
        while not dialog.closed and not monitor.waitForAbort(.1):dialog.tick()
    finally:
        dialog.close()
        home.clearProperty('mdm_title_preview')
        home.clearProperty('mdm_title_from_home')
        home.clearProperty('mdm_title_image')
        home.clearProperty('mdm_title_up_icon')
    if dialog.choice in (None,'promoted','navigated'):return dialog.choice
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
    return action


def related(nav, addon, core, params):
    from resources.lib.catalogue.title_children import related as show_related
    return show_related(nav,addon,core,params)


def episode_rows(addon,core,model,season):
    from resources.lib.catalogue.tmdb import TMDB
    client=TMDB(addon,core);data=client.season(model['identifier'],season)
    records={}
    if addon.getSetting('progress_enabled')!='false':
        try:
            records={r['item']['episode']:r for r in Viewing(addon).merged() if r['item']['media_type']=='episode' and r['item']['tmdb_id']==model['identifier'] and r['item']['season']==season}
        except (ProgressError,MDBError):pass
    today=time.strftime('%Y-%m-%d');rows=[]
    for raw in data.get('episodes',[]):
        if not isinstance(raw,dict) or type(raw.get('episode_number')) is not int:continue
        n=raw['episode_number'];record=records.get(n) or {};duration=record.get('duration',0);position=record.get('position',0)
        progress=100 if record.get('watched') else min(99,int(position*100/duration)) if duration else 0
        detail=(str(raw['runtime'])+' min' if type(raw.get('runtime')) is int else '')
        if record.get('watched'):detail+=' · Watched'
        elif position>=30:detail+=' · '+str(int(position//60))+':'+str(int(position%60)).zfill(2)
        aired=isinstance(raw.get('air_date'),str) and bool(raw['air_date']) and raw['air_date']<=today
        if not aired:detail+=' · Not yet aired'
        image=TMDB.image(raw.get('still_path'),'w500') or model['image']
        rows.append(dict(name=str(raw.get('name') or 'Episode '+str(n)),plot=str(raw.get('overview') or ''),episode=n,label=str(n)+'. '+str(raw.get('name') or 'Episode '+str(n)),detail=detail.strip(' ·'),image=image,progress=progress,aired=aired))
    return rows
