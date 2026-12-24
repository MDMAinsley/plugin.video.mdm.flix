"""Recover the focused title's TMDB wordmark without blocking a home row."""
import time
from urllib.parse import parse_qs, urlsplit
import xbmc
import xbmcgui
from resources.lib.catalogue.tmdb import TMDB, CatalogueError

RAILS = (5300, 5500, 5400, 5700, 5100, 5200)


def choose_logo(data, identifier):
    if not isinstance(data, dict) or data.get('id') != identifier:
        return ''
    logos = data.get('logos')
    if not isinstance(logos, list):
        return ''
    candidates = [logo for logo in logos[:100] if isinstance(logo, dict)
                  and logo.get('iso_639_1') in ('en', None)
                  and TMDB.image(logo.get('file_path'))]
    candidates.sort(key=lambda logo: logo.get('iso_639_1') != 'en')
    if not candidates:
        return ''
    path = candidates[0]['file_path']
    # TMDB serves PNG renditions of SVG assets. Kodi 21's texture decoder
    # cannot reliably decode remote SVGs, so use the documented raster path.
    if path.lower().endswith('.svg'):
        path = path[:-4] + '.png'
    return TMDB.image(path, 'w500')


class TitleLogos:
    def __init__(self, addon, core):
        self.addon, self.core = addon, core
        self.window = xbmcgui.Window(10000)
        self.focus = None
        self.since = 0
        self.delivered = set()

    def current(self):
        if (not xbmc.getCondVisibility('Window.IsActive(home)')
                or self.window.getProperty('mdm_home_mode') != 'Full'):
            return None
        rail = self.window.getFocusId()
        if rail not in RAILS:
            return None
        link = xbmc.getInfoLabel(f'Container({rail}).ListItem.Property(mdm_home_title)')
        url = urlsplit(link)
        query = parse_qs(url.query)
        identifier = query.get('tmdb_id', [''])[0]
        media = query.get('media_type', [''])[0]
        if (url.netloc != 'plugin.video.mdm.flix' or query.get('action') != ['home_title']
                or not identifier.isdigit() or not 0 < int(identifier) < 2147483647
                or media not in ('movie', 'tv', 'episode')):
            return None
        return link, 'movie' if media == 'movie' else 'tv', int(identifier)

    def tick(self):
        focus = self.current()
        if focus != self.focus:
            self.focus, self.since = focus, time.monotonic()
        if not focus or self.core is None:
            return
        link, media, identifier = focus
        key = f'plugin.video.mdm.flix:logo:v2:{media}:{identifier}'
        cached = self.core.cache.get_cache(key)
        if not isinstance(cached, dict):
            # Rapid navigation should never enqueue artwork for every title.
            if time.monotonic() - self.since < 2:
                return
            client = TMDB(self.addon, self.core)
            if not client.configured:
                return
            ttl = 86400
            try:
                data = client.request(f'{media}/{identifier}/images', {'include_image_language': 'en,null'}, ttl=604800)
                cached = {'url': choose_logo(data, identifier)}
                if cached['url']:
                    ttl = 604800
            except CatalogueError:
                cached, ttl = {'url': ''}, 300
            self.core.cache.set_cache(key, cached, ttl=ttl)
        # A response arriving after the user moved cannot label the new card.
        if self.current() == focus and cached.get('url') and key not in self.delivered:
            self.delivered.add(key)
            # Publish through the item's own artwork, never a shared window
            # image. The logo and its title then share one immutable card.
            rail = self.window.getFocusId()
            if not xbmc.getInfoLabel(f'Container({rail}).ListItem.Art(clearlogo)'):
                from resources.lib.home_rows import invalidate
                invalidate('continue')
                invalidate('my_list')
                self.window.setProperty('mdm_artwork_revision', str(time.monotonic_ns()))
