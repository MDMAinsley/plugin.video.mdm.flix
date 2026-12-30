"""MDM sections for menu-only devices; one bounded provider, no Kodi directory."""
import xbmc
import xbmcgui
from resources.lib.catalogue.live_query import Query
from resources.lib.catalogue.widgets import show as widget
from resources.lib.metadata.listitem import create_folder_item

SECTIONS = (('continue','In Progress'),('next','Next Episodes'),('my_list','My List'),
            ('movie','Popular films'),('cinemas','In cinemas'),('tv','Popular TV'))


class Collector:
    def __init__(self): self.rows=[]
    def add(self,label,action,params=None,artwork=None,info=None,context_menu=None,properties=None):
        self.rows.append(dict(label=label,params=params or {},artwork=artwork,info=info,
                              properties=properties or {}))
    add_folder=add
    add_action=add
    add_playable=add
    def end(self,*args,**kwargs): pass


def show(nav,addon,core,params):
    section=params.get('section','movie')
    if section not in dict(SECTIONS):section='movie'
    def fetch(slot):
        collector=Collector()
        widget(collector,addon,core,dict(row=slot,media_type='tv' if slot=='tv' else 'movie'))
        return collector.rows
    query=Query(fetch,delay=0)
    class Shelves(xbmcgui.WindowXMLDialog):
        closed=False;ready=False
        def onInit(self):
            self.rows=[];self.window_id=xbmcgui.getCurrentWindowDialogId();self.ready=True
            self.select(section)
        def select(self,slot):
            self.getControl(10).setLabel(dict(SECTIONS)[slot])
            self.getControl(20).setLabel('Loading titles...')
            query.edit(slot);query.sent=-1;query.submit(force=True)
            self.setFocusId(100+[x[0] for x in SECTIONS].index(slot))
        def tick(self):
            if not self.ready:return
            if not xbmc.getCondVisibility(f'Window.IsVisible({self.window_id})'):
                self.close();return
            result=query.poll()
            if result is None:return
            _,slot,data,error=result
            if error:
                self.getControl(20).setLabel('Could not load this section. Choose it again to retry.')
                query.sent=-1
                return
            self.rows=(data or [])[:12];items=[]
            for row in self.rows:
                item=create_folder_item(row['label'],artwork=row['artwork'],info=row['info'])
                for key,value in row['properties'].items():item.setProperty(key,value)
                items.append(item)
            self.getControl(500).reset();self.getControl(500).addItems(items)
            self.getControl(20).setLabel('Choose a title' if items else 'No titles in this section yet.')
            if items:self.setFocusId(500)
        def onClick(self,control):
            if 100<=control<106:self.select(SECTIONS[control-100][0])
            elif control==19:self.close()
            elif control==500:
                index=self.getControl(500).getSelectedPosition()
                if not 0<=index<len(self.rows):return
                from resources.lib.title_panel import show as title
                if title(nav,addon,core,self.rows[index]['params']):self.close()
        def onAction(self,action):
            if action.getId() in (9,10,92):self.close()
        def close(self):self.closed=True;super().close()
    dialog=Shelves('MDMShelves.xml',addon.getAddonInfo('path'),'Default','1080i');monitor=xbmc.Monitor()
    try:
        dialog.show()
        while not dialog.closed and not monitor.waitForAbort(.1):dialog.tick()
    finally:
        query.close();dialog.close()
