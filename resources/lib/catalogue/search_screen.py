"""Film and TV search with a remote keyboard, local completions and idle queries."""
from pathlib import Path
import sqlite3
import xbmc
import xbmcgui
from resources.lib.catalogue.tmdb import TMDB
from resources.lib.catalogue.live_query import Query
from resources.lib.catalogue.search_history import remember, history_path
from resources.lib.catalogue.browse import artwork

LETTERS='abcdefghijklmnopqrstuvwxyz0123456789'

def split_results(data):
    rows={'tv':[],'movie':[]};seen=set()
    for row in (data or {}).get('results',[]):
        if not isinstance(row,dict):continue
        media=row.get('media_type');identifier=row.get('id')
        if media not in rows or type(identifier) is not int or identifier<1 or row.get('adult') is True or (media,identifier) in seen:continue
        seen.add((media,identifier));rows[media].append(row)
    return rows

def complete(text, candidates):
    key=text.casefold().strip()
    return next((v for v in candidates if key and v.casefold().startswith(key) and v.casefold()!=key),'')

def recent(addon):
    if addon.getSetting('device_search_history')=='false':return []
    try:
        path=history_path(addon)
        if not path.is_file():return []
        with sqlite3.connect(path,timeout=.5) as db:return [r[0] for r in db.execute('SELECT term FROM searches ORDER BY id DESC LIMIT 10')]
    except (OSError,sqlite3.Error):return []

def show(nav,addon,core,params):
    client=TMDB(addon,core);query=Query(client.search_all);history=recent(addon)
    class Search(xbmcgui.WindowXMLDialog):
        closed=False;ready=False;choice=None;rendered=''
        def onInit(self):
            self.window_id=xbmcgui.getCurrentWindowDialogId()
            self.rows={'tv':[],'movie':[]};self.titles=list(history);self.suggestion=''
            self.voice_initial=addon.getSetting('device_voice_search')=='true' and xbmc.getCondVisibility('System.Platform.Android')
            self.getControl(16).setVisible(self.voice_initial)
            self.getControl(20).setLabel('Search for a film or TV show')
            self.setFocusId(10 if not xbmc.getCondVisibility('System.Platform.Android') and xbmc.getCondVisibility('System.Platform.Windows | System.Platform.Linux | System.Platform.OSX') else 100);self.ready=True
            self.getControl(10).setText(params.get('query',''))
            self.edit(params.get('query',''))
            if query.text:query.submit(force=True)
        def edit(self,text):
            if query.edit(text):
                self.getControl(20).setLabel('Wait 5 seconds, or choose Search now' if query.text else 'Search for a film or TV show')
                self.getControl(500).reset();self.getControl(501).reset();self.rows={'tv':[],'movie':[]};self.rendered=''
            self.suggestion=complete(text,self.titles)
            self.getControl(12).setLabel(('Complete: '+self.suggestion) if self.suggestion else 'Type to see suggestions')
            self.getControl(12).setEnabled(bool(self.suggestion))
        def tick(self):
            if not self.ready:return
            if not xbmc.getCondVisibility(f'Window.IsVisible({self.window_id})'):self.close();return
            if self.voice_initial:
                self.voice_initial=False;self.onClick(16)
                if self.closed:return
            text=self.getControl(10).getText()
            self.edit(text)
            if query.submit():self.getControl(20).setLabel('Searching...')
            result=query.poll()
            if not result:return
            _,text,data,error=result
            if error:self.getControl(20).setLabel(error);return
            self.rendered=text;self.rows=split_results(data)
            for control,media in ((500,'tv'),(501,'movie')):
                items=[]
                for raw in self.rows[media]:
                    name=raw.get('name') or raw.get('title') or 'Untitled'
                    item=xbmcgui.ListItem(label=name);item.setArt(artwork(raw,addon=addon));items.append(item)
                    if name not in self.titles:self.titles.append(name)
                self.getControl(control).reset();self.getControl(control).addItems(items)
            count=sum(map(len,self.rows.values()))
            if count and len(text.strip())>=2:
                remember(addon,text,'search')
                history[:]=[text]+[t for t in history if t.casefold()!=text.casefold()][:9]
            self.getControl(20).setLabel('Best matches for “'+text+'”' if count else 'No matching films or TV shows. Try another search.')
            self.suggestion=complete(text,self.titles)
            self.getControl(12).setLabel('Complete: '+self.suggestion if self.suggestion else 'No longer title suggestion')
            self.getControl(12).setEnabled(bool(self.suggestion))
        def onClick(self,c):
            text=self.getControl(10).getText()
            if 100<=c<136:self.getControl(10).setText((text+LETTERS[c-100])[:200])
            elif c==136:self.getControl(10).setText(text+' ' if len(text)<200 else text)
            elif c==137:self.getControl(10).setText(text[:-1])
            elif c==138:self.getControl(10).setText('')
            elif c==12 and self.suggestion:self.getControl(10).setText(self.suggestion)
            elif c==14:
                self.edit(text)
                if self.rendered==query.text and self.rows['tv']:self.setFocusId(500)
                elif self.rendered==query.text and self.rows['movie']:self.setFocusId(501)
                else:
                    query.sent=-1;query.submit(force=True);self.getControl(20).setLabel('Searching...')
            elif c==15:
                selected=xbmcgui.Dialog().select('Recent searches',history) if history else -1
                if selected>=0:self.getControl(10).setText(history[selected])
            elif c==16:
                from resources.lib.catalogue.android_search import prompt, RETURN_HOME
                phrase=prompt(addon,'Search films and TV')
                if phrase is RETURN_HOME:self.close();xbmc.executebuiltin('ActivateWindow(home)');return
                if phrase:self.getControl(10).setText(phrase)
            elif c in (500,501):
                rows=self.rows['tv' if c==500 else 'movie'];i=self.getControl(c).getSelectedPosition()
                if not 0<=i<len(rows):return
                raw=rows[i];remember(addon,self.rendered,'search')
                from resources.lib.title_panel import show as title
                outcome=title(nav,addon,core,dict(media_type=raw['media_type'],tmdb_id=raw['id']))
                if outcome:self.close()
            elif c==19:self.close()
        def onAction(self,action):
            if action.getId() in (9,10,92):self.close()
        def close(self):self.closed=True;super().close()
    dialog=Search('MDMSearch.xml',addon.getAddonInfo('path'),'Default','1080i');monitor=xbmc.Monitor()
    try:
        dialog.show()
        while not dialog.closed and not monitor.waitForAbort(.1):dialog.tick()
    finally:query.close();dialog.close()
