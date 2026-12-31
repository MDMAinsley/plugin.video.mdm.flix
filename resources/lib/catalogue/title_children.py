"""Nested MDM recommendations and episode information; Back preserves the parent."""
import xbmc
import xbmcgui
from resources.lib.catalogue.tmdb import TMDB, CatalogueError, number
from resources.lib.catalogue.browse import artwork, info
from resources.lib.catalogue.live_query import Query


def recommendations(client, media, identifier):
    if media not in ('movie', 'tv'):
        raise CatalogueError('Invalid recommendation type.')
    identifier = number(identifier, 1)
    succeeded = False
    failure = None
    for kind in ('recommendations', 'similar'):
        try:
            data = client.request(f'{media}/{identifier}/{kind}', {'page': 1}, field='results')
            succeeded = True
        except CatalogueError as error:
            failure = error
            continue
        rows = []
        seen = {identifier}
        for raw in data.get('results', [])[:40]:
            if not isinstance(raw, dict) or raw.get('adult') is True:
                continue
            value = raw.get('id')
            if type(value) is not int or value <= 0 or value in seen or raw.get('media_type', media) != media:
                continue
            seen.add(value)
            rows.append(raw)
            if len(rows) == 20:
                break
        if rows:
            return rows
    if not succeeded and failure:
        raise failure
    return []


def related(nav, addon, core, params, origin_title=''):
    media = params.get('media_type', 'tv')
    identifier = number(params.get('tmdb_id'), 1)
    client = TMDB(addon, core)
    query = Query(lambda _: recommendations(client, media, identifier), delay=0)
    class Related(xbmcgui.WindowXMLDialog):
        closed = False
        ready = False
        outcome = None
        def onInit(self):
            self.window_id = xbmcgui.getCurrentWindowDialogId()
            self.rows = []
            self.getControl(10).setLabel('More Like ' + origin_title if origin_title else 'More Like This')
            self.getControl(20).setLabel('Finding related titles...')
            self.setFocusId(19)
            self.ready = True
            query.edit('related'); query.submit(force=True)
        def tick(self):
            if not self.ready:
                return
            if not xbmc.getCondVisibility(f'Window.IsVisible({self.window_id})'):
                self.close(); return
            result = query.poll()
            if result is None:
                return
            _, _, rows, error = result
            self.rows = rows or []
            if error:
                self.getControl(20).setLabel('Related titles are unavailable. Back returns to the title.'); return
            items = []
            for raw in self.rows:
                details = info(raw, 'movie' if media == 'movie' else 'tvshow')
                item = xbmcgui.ListItem(label=details['title'])
                item.setArt(artwork(raw, addon=addon)); items.append(item)
            self.getControl(500).reset(); self.getControl(500).addItems(items)
            self.getControl(20).setLabel('Choose a title · Back to return' if items else 'No related titles available for this title yet.')
            if items:
                self.setFocusId(500)
        def onClick(self, control):
            if control == 19:
                self.close()
            elif control == 500:
                index = self.getControl(500).getSelectedPosition()
                if not 0 <= index < len(self.rows):
                    return
                from resources.lib.title_panel import show
                result = show(nav, addon, core, dict(media_type=media, tmdb_id=self.rows[index]['id']))
                if result:
                    self.outcome = result; self.close()
                else:
                    self.setFocusId(500)
        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()
        def close(self):
            self.closed = True; super().close()
    dialog = Related('MDMRelated.xml', addon.getAddonInfo('path'), 'Default', '1080i')
    monitor = xbmc.Monitor()
    try:
        dialog.show()
        while not dialog.closed and not monitor.waitForAbort(.1):
            dialog.tick()
        return dialog.outcome
    finally:
        query.close(); dialog.close()


def episode(addon, show_title, season, row, identifier):
    """Use the already loaded season row; opening this window makes no request."""
    class Episode(xbmcgui.WindowXMLDialog):
        choice = None
        def onInit(self):
            self.getControl(10).setText(row.get('name') or row['label'])
            self.getControl(13).setLabel(f"{show_title} · S{season} E{row['episode']} · {row['detail']}")
            self.getControl(11).setText(row.get('plot') or 'No description is available for this episode.')
            self.getControl(12).setImage(row.get('image') or '')
            for control in (101, 102):
                self.getControl(control).setEnabled(bool(row.get('aired')))
            self.setFocusId(101 if row.get('aired') else 105)
        def onClick(self, control):
            if control in (101, 102) and row.get('aired'):
                self.choice = 'autoplay' if control == 101 else 'sources'; self.close()
            elif control == 105:
                self.close()
        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()
    dialog = Episode('MDMEpisodeDetails.xml', addon.getAddonInfo('path'), 'Default', '1080i')
    try:
        dialog.doModal()
        return dialog.choice
    finally:
        dialog.close()
