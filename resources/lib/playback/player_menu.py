"""Playback actions from the MDM bottom bar; never invent stream identifiers."""
import json
import xbmc
import xbmcgui

def rpc(method,**params):
    try:
        row=json.loads(xbmc.executeJSONRPC(json.dumps(dict(jsonrpc='2.0',id=1,method=method,params=params))))
        return row.get('result')
    except (ValueError,TypeError,RuntimeError):return None

def identity():
    from resources.lib.playback.tracking import PROPERTY
    try:
        player=xbmc.Player()
        if not player.isPlayingVideo():return None
        data=json.loads(player.getPlayingItem().getProperty(PROPERTY));item=data['item']
        if item.get('media_type')!='episode':return None
        if any(type(item.get(k)) is not int for k in ('tmdb_id','season','episode')):return None
        return data
    except (RuntimeError,ValueError,KeyError,TypeError):return None

def show(addon,core,action):
    if action=='player_audio':return audio(addon)
    data=identity()
    if not data:
        xbmcgui.Dialog().notification('MDM Flix','Episode options are available during an MDM episode.');return
    if action=='player_episodes':
        from resources.lib.title_panel import show as title
        from resources.lib.navigation import Navigator
        title(Navigator(-1,'plugin://plugin.video.mdm.flix/'),addon,core,dict(data['item'],media_type='tv'))
    else:
        from resources.lib.playback.episode_ui import play_next
        play_next(addon,core,dict(data['item'],token=data['token'],next_autoplay='1'))

def audio(addon):
    active=rpc('Player.GetActivePlayers') or []
    pid=next((r['playerid'] for r in active if r.get('type')=='video'),None)
    if pid is None:return
    player=xbmc.Player()
    try:opened_file=player.getPlayingFile()
    except RuntimeError:return
    def same():
        try:return player.isPlayingVideo() and player.getPlayingFile()==opened_file
        except RuntimeError:return False
    props=rpc('Player.GetProperties',playerid=pid,properties=['audiostreams','currentaudiostream','subtitles','currentsubtitle','subtitleenabled'])
    if not isinstance(props,dict):return
    class Options(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.streams=props.get('audiostreams') or [];self.subs=props.get('subtitles') or []
            current=(props.get('currentaudiostream') or {}).get('index');sub=(props.get('currentsubtitle') or {}).get('index') if props.get('subtitleenabled') else None
            for cid,rows,selected in ((100,self.streams,current),(101,self.subs,sub)):
                items=[]
                if cid==101:items.append(xbmcgui.ListItem(label='Off (selected)' if sub is None else 'Off'))
                for row in rows:
                    name=' · '.join(str(row.get(k)) for k in ('language','name','codec') if row.get(k)) or 'Track '+str(row['index']+1)
                    if row.get('channels'):name+=' · '+str(row['channels'])+' ch'
                    items.append(xbmcgui.ListItem(label=name+(' (selected)' if row['index']==selected else '')))
                self.getControl(cid).addItems(items)
            self.getControl(100).setEnabled(bool(self.streams));self.setFocusId(100 if self.streams else 101)
        def onClick(self,c):
            if c==105:self.close();return
            if c==106:
                self.close();xbmc.executebuiltin('ActivateWindow(playersettings,language)');return
            if not same():self.close();return
            if c==104:
                self.close();xbmc.executebuiltin('ActivateWindow(subtitlesearch)');return
            i=self.getControl(c).getSelectedPosition() if c in (100,101) else -1
            if c==100 and 0<=i<len(self.streams):rpc('Player.SetAudioStream',playerid=pid,stream=self.streams[i]['index'])
            elif c==101 and i==0:rpc('Player.SetSubtitle',playerid=pid,subtitle='off')
            elif c==101 and 0<i<=len(self.subs):rpc('Player.SetSubtitle',playerid=pid,subtitle=self.subs[i-1]['index'],enable=True)
            else:return
            self.close()
        def onAction(self,a):
            if a.getId() in (9,10,92):self.close()
    dialog=Options('MDMPlayerAudio.xml',addon.getAddonInfo('path'),'Default','1080i');dialog.doModal()
