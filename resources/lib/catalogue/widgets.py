"""Quiet, bounded home rows. No playback/provider calls or pagination."""
from urllib.parse import urlencode
from resources.lib.catalogue.home_presentation import presentation
from resources.lib.catalogue.tmdb import TMDB, CatalogueError, number
from resources.lib.catalogue.browse import info, artwork
from resources.lib.catalogue.artwork_recovery import enrich, request

ROW_LIMIT = 12


def title_link(**identity):
    return {'mdm_home_title': 'plugin://plugin.video.mdm.flix/?' + urlencode(dict(identity, action='home_title'))}


def show_continue(nav, addon, core, row_kind='resume', limit=ROW_LIMIT):
    from resources.lib.playback.progress import ProgressError
    from resources.lib.playback.progress_ui import continuation_label, continued, identity_params, play_entry, title_metadata
    from resources.lib.playback.viewing import Viewing

    pending=[]
    next_pending=[]
    if addon.getSetting('progress_enabled') != 'false':
        try:
            for row in continued(Viewing(addon), addon, core, limit=limit,row_kind=row_kind,pending=next_pending):
                item = row['item']
                label = continuation_label(row).removesuffix(' · Next episode') if row_kind=='next' else continuation_label(row)
                metadata = title_metadata(addon, core, item, row, cache_only=True, pending=pending)
                details = dict(metadata.get('info') or {})
                details.update(title=item['title'], duration=row.get('duration', 0))
                if item['media_type'] == 'episode':
                    details.update(tvshowtitle=item.get('tvshowtitle', ''), season=item['season'], episode=item['episode'])
                if row.get('position', 0) > 0 and row.get('duration', 0) > 0:
                    details['resume_point'] = (row['position'], row['duration'])
                metadata['info'] = details
                properties = dict(title_link(**identity_params(item)), **presentation(item, row))
                properties['mdm_home_title_fallback'] = '' if metadata.get('artwork', {}).get('clearlogo') else properties['mdm_home_title_text']
                play_entry(nav, addon, label, item, 'resume', properties=properties, **metadata)
        except ProgressError:
            pass
    request('next' if row_kind=='next' else 'continue',pending)
    if row_kind=='next':
        from resources.lib.catalogue.artwork_recovery import request_next
        request_next(next_pending)
    nav.end('videos', cache=False)


def show_home_list(nav, addon, core, limit=ROW_LIMIT):
    from resources.lib.personal_sync import Personal
    from resources.lib.library_ui import card_metadata
    from resources.lib.catalogue.cards import add_title
    rows=Personal(addon).rows()
    if rows is not None:
        pending=[]
        for row in rows[:limit]:
            add_title(nav,addon,row['title'],row['media'],row['tmdb_id'],properties=dict(title_link(media_type=row['media'],tmdb_id=row['tmdb_id']),mdm_home_title_text=row['title']),**card_metadata(row,addon,core,pending))
        request('my_list',pending)
        nav.end('videos',cache=False)
        return

    from resources.lib.catalogue.cards import add_title
    from resources.lib.library_store import Library, LibraryError
    from resources.lib.library_ui import card_metadata

    pending=[]
    try:
        library = Library(addon)
        for row in library.rows(library.home_list()['id'], limit=limit):
            add_title(nav, addon, row['title'], row['media'], row['tmdb_id'],
                      properties=dict(title_link(media_type=row['media'], tmdb_id=row['tmdb_id']), mdm_home_title_text=row['title']),
                      **card_metadata(row, addon, core, pending))
    except (LibraryError, CatalogueError):
        pass
    request('my_list',pending)
    nav.end('videos', cache=False)


def _show(nav, addon, core, params):
    row = params.get('row')
    limit = 8 if params.get('limit') == '8' else ROW_LIMIT
    if row == 'continue':
        return show_continue(nav, addon, core, limit=limit)
    if row == 'next':
        return show_continue(nav, addon, core, 'next', limit=limit)
    if row == 'my_list':
        return show_home_list(nav, addon, core, limit=limit)

    media = "movie" if row in ("christmas", "cinemas") else params.get("media_type", "movie")
    if media not in ("movie", "tv"):
        nav.end()
        return
    client = TMDB(addon, core)
    if not client.configured or core is None:
        nav.end("movies" if media == "movie" else "tvshows")
        return
    pending=[]
    try:
        kind = "christmas" if row == "christmas" else "now_playing" if row == "cinemas" else "popular"
        data = client.listing(media, kind, 1)
        count = 0
        # Limit raw processing as well as rendered entries, even if a fixture/API
        # returns an unexpectedly huge page. The TMDB request uses Core's cache.
        for raw in data["results"][:40]:
            if not isinstance(raw, dict) or raw.get("adult") is True:
                continue
            try:
                identifier = number(raw.get("id"), 1)
            except CatalogueError:
                continue
            metadata = info(raw, "movie" if media == "movie" else "tvshow")
            images, needed = enrich(addon,core,media,identifier,artwork(raw,addon=addon))
            if needed:
                pending.append(needed)
            from resources.lib.catalogue.cards import add_title
            add_title(nav, addon, metadata["title"], media, identifier,
                      artwork=images, info=metadata,
                      properties=dict(title_link(media_type=media, tmdb_id=identifier), mdm_home_title_text=metadata["title"], mdm_home_subtitle=str(metadata.get("year") or "")))
            count += 1
            if count == limit:
                break
    except CatalogueError:
        pass  # Empty row; home settings/navigation remains available, no modal.
    request(row if row in ("christmas", "cinemas") else media,pending)
    nav.end("movies" if media == "movie" else "tvshows")


def show(nav, addon, core, params):
    from resources.lib.catalogue.home_loading import complete
    try:
        return _show(nav, addon, core, params)
    finally:
        complete(params)
