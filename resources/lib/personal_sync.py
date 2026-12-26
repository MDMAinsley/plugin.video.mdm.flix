"""Account-scoped watchlist/rating snapshots and durable desired-state edits."""
import json
from pathlib import Path
import sqlite3
import time
from contextlib import contextmanager, closing
from threading import Thread
import xbmcvfs
from resources.lib.mdblist_account import State
from resources.lib.mdblist_client import MDBError
from resources.lib.library_store import Library, LibraryError, identity


class Personal:
    def __init__(self, addon):
        self.addon, self.state = addon, State(addon)
        profile=xbmcvfs.translatePath(addon.getAddonInfo('profile'))
        if not profile:raise MDBError('storage_unavailable')
        self.path = Path(profile) / 'personal_sync.sqlite'

    def account(self):
        row = self.state.connection()
        return row if row and row.get('sync_id') else None

    @contextmanager
    def db(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS snapshots(account TEXT PRIMARY KEY, data TEXT, saved REAL)')
            db.execute('CREATE TABLE IF NOT EXISTS edits(account TEXT,kind TEXT,media TEXT,id INTEGER,value INTEGER,seq INTEGER,due REAL, PRIMARY KEY(account,kind,media,id))')
            db.execute('CREATE TABLE IF NOT EXISTS metadata(media TEXT,id INTEGER,data TEXT,PRIMARY KEY(media,id))')
            yield db

    def snapshot(self, account):
        with self.db() as db:
            row = db.execute('SELECT data FROM snapshots WHERE account=?', (account,)).fetchone()
            data = json.loads(row[0]) if row else {'watchlist': [], 'ratings': {}}
            edits = db.execute('SELECT kind,media,id,value FROM edits WHERE account=?', (account,)).fetchall()
        for kind, media, identifier, value in edits:
            key = f'{media}:{identifier}'
            if kind == 'rating':
                data['ratings'][key] = value
            elif not value:
                data['watchlist'] = [r for r in data['watchlist'] if (r['media'], r['tmdb_id']) != (media, identifier)]
        return data

    def pending(self):
        account=self.account()
        if not account:return 0
        with self.db() as db:
            return db.execute('SELECT count(*) FROM edits WHERE account=?',(account['id'],)).fetchone()[0]

    def rows(self):
        account = self.account()
        if not account:
            return None
        rows = self.snapshot(account['id'])['watchlist']
        with self.db() as db:
            additions = db.execute("SELECT media,id FROM edits WHERE account=? AND kind='watchlist' AND value=1", (account['id'],)).fetchall()
        for media, identifier in additions:
            if not any((r['media'], r['tmdb_id']) == (media, identifier) for r in rows):
                with self.db() as db:
                    cached=db.execute('SELECT data FROM metadata WHERE media=? AND id=?',(media,identifier)).fetchone()
                row=json.loads(cached[0]) if cached else None
                if row:
                    rows.insert(0, row)
        return rows

    def value(self, media, identifier):
        identity(media, identifier)
        account = self.account()
        if not account:
            local = Library(self.addon)
            return any(r['id']==1 for r in local.memberships(media, identifier)), (local.get(media, identifier) or {}).get('personal_rating', 0)
        data = self.snapshot(account['id'])
        rows = self.rows()
        return any((r['media'], r['tmdb_id']) == (media, identifier) for r in rows), data['ratings'].get(f'{media}:{identifier}', 0)

    def edit(self, row, kind, value):
        media, identifier = identity(row['media'], row['tmdb_id'])
        if kind not in ('watchlist', 'rating') or type(value) is not int or not 0 <= value <= (1 if kind == 'watchlist' else 10):
            raise MDBError('invalid_request')
        account = self.account()
        local = Library(self.addon)
        if not account:
            if kind == 'rating':local.rate(row, value)
            elif value:local.add(row)
            else:local.remove(1, media, identifier)
            self.invalidate()
            return 'Saved on this device.'
        if not account.get('write_access'):
            raise MDBError('write_permission')
        # Metadata only; local memberships never silently become remote edits.
        with self.state.guard(account), self.db() as db:
            db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?,?)',(media,identifier,json.dumps(row)))
            db.execute('INSERT OR REPLACE INTO edits VALUES(?,?,?,?,?,?,?)',
                       (account['id'], kind, media, identifier, value, time.time_ns(), 0))
        self.invalidate()
        return 'Saved. Queued for MDBList verification.'

    @staticmethod
    def invalidate():
        from resources.lib.home_rows import invalidate
        invalidate('my_list')


def fetch(client):
    """Complete snapshots only: a truncated page must never clear saved titles."""
    watchlist, ratings, cursor = {}, {}, ''
    for offset in range(0, 2000, 100):
        query = {'limit': 100, 'cursor': cursor} if cursor else {'limit': 100, 'offset': offset}
        data = client.call('GET', '/watchlist/items', query=query)
        if not isinstance(data, dict) or not any(k in data for k in ('movies', 'shows')):
            raise MDBError('invalid_response')
        count = 0
        for bucket, media in (('movies', 'movie'), ('shows', 'tv')):
            if not isinstance(data.get(bucket, []), list):raise MDBError('invalid_response')
            for raw in data.get(bucket, []):
                count += 1
                if not isinstance(raw, dict):continue
                item = raw.get('movie' if media == 'movie' else 'show', raw)
                if not isinstance(item,dict) or not isinstance(item.get('ids',{}),dict):raise MDBError('invalid_response')
                identifier = (item.get('ids') or {}).get('tmdb', item.get('id'))
                try:media, identifier = identity(media, identifier)
                except (ValueError,LibraryError):continue
                title = item.get('title') or item.get('name')
                if not isinstance(title, str) or not title:continue
                watchlist[(media, identifier)] = dict(media=media, tmdb_id=identifier, title=title[:200], date='', plot='', poster='', backdrop='')
        paging = data.get('pagination') or {}
        if not isinstance(paging,dict):raise MDBError('invalid_response')
        next_cursor = data.get('next_cursor') or paging.get('next_cursor')
        more = bool(next_cursor or paging.get('has_more') or data.get('_has_more'))
        if not more and count < 100:break
        if next_cursor == cursor and cursor:raise MDBError('invalid_response')
        cursor = next_cursor or ''
    else:raise MDBError('watchlist_too_large')
    for offset in range(0, 5000, 1000):
        data = client.call('GET', '/sync/ratings', query={'limit':1000, 'offset':offset})
        if not isinstance(data, dict) or not any(k in data for k in ('movies','shows','episodes','seasons')):raise MDBError('invalid_response')
        for bucket, media in (('movies','movie'),('shows','tv')):
            if not isinstance(data.get(bucket,[]),list):raise MDBError('invalid_response')
            for raw in data.get(bucket, []):
                if not isinstance(raw,dict):raise MDBError('invalid_response')
                item = raw.get('movie' if media == 'movie' else 'show', raw)
                if not isinstance(item,dict) or not isinstance(item.get('ids',{}),dict):raise MDBError('invalid_response')
                identifier = (item.get('ids') or {}).get('tmdb', item.get('id'))
                try:_, identifier = identity(media, identifier)
                except (ValueError,LibraryError):continue
                rating = raw.get('rating')
                if type(rating) in (int,float) and 0 <= rating <= 10:ratings[f'{media}:{identifier}'] = rating
        paging=data.get('pagination') or {}
        if not isinstance(paging,dict):raise MDBError('invalid_response')
        count=sum(len(data.get(k,[])) for k in ('movies','shows','seasons','episodes') if isinstance(data.get(k,[]),list))
        if not paging.get('has_more') and count<1000:break
    else:raise MDBError('invalid_response')
    return {'watchlist': list(watchlist.values()), 'ratings': ratings}


class Worker:
    def __init__(self, addon):
        self.store = Personal(addon)
        self.next_refresh, self.account_id, self.requested = 0, None, 0

    def tick(self):
        current = self.store.account()
        now = time.time()
        if not current:return
        if self.account_id != current['id']:
            self.account_id, self.next_refresh = current['id'], 0
        requested = current.get('progress_refresh', 0)
        if requested > self.requested:self.requested, self.next_refresh = requested, 0
        with self.store.db() as db:
            edit = db.execute('SELECT kind,media,id,value,seq FROM edits WHERE account=? AND due<=? ORDER BY seq LIMIT 1', (current['id'], now)).fetchone()
        if not edit and now < self.next_refresh:return
        try:
            from resources.lib.mdblist_browse import connected_client
            client, current = connected_client(self.store.state, current)
            if edit:
                if not current.get('write_access'):raise MDBError('write_permission')
                kind, media, identifier, value, seq = edit
                bucket = 'movies' if media == 'movie' else 'shows'
                if kind == 'watchlist':
                    path = '/watchlist/items/' + ('add' if value else 'remove')
                    body = {bucket: [{'tmdb': identifier}]}
                else:
                    path = '/sync/ratings' + ('' if value else '/remove')
                    row = {'ids': {'tmdb': identifier}}
                    if value:row['rating'] = value
                    body = {bucket: [row]}
                response = client.call('POST', path, body=body)
                if not isinstance(response,dict):raise MDBError('invalid_response')
                rejected=response.get('not_found') or {}
                if not isinstance(rejected,dict):raise MDBError('invalid_response')
                if rejected.get(bucket):raise MDBError('request_rejected')
            data = fetch(client)
            with self.store.state.guard(current), self.store.db() as db:
                db.execute('INSERT OR REPLACE INTO snapshots VALUES(?,?,?)', (current['id'], json.dumps(data), now))
                if edit:
                    actual = (any((r['media'],r['tmdb_id']) == (media,identifier) for r in data['watchlist']) if kind == 'watchlist' else data['ratings'].get(f'{media}:{identifier}',0))
                    if actual == value:db.execute('DELETE FROM edits WHERE account=? AND kind=? AND media=? AND id=? AND seq=?', (current['id'],kind,media,identifier,seq))
                    else:db.execute('UPDATE edits SET due=? WHERE account=? AND kind=? AND media=? AND id=? AND seq=?', (now+10,current['id'],kind,media,identifier,seq))
            self.store.invalidate()
            self.next_refresh = now + 300
        except MDBError as error:
            delay = max(10, error.retry_after or 30)
            self.next_refresh = now + delay
            if edit:
                with self.store.db() as db:db.execute('UPDATE edits SET due=? WHERE account=? AND kind=? AND media=? AND id=? AND seq=?',(now+delay,current['id'],*edit[:3],edit[4]))


def start(addon, monitor):
    def run():
        worker = Worker(addon)
        while not monitor.waitForAbort(5):
            try:worker.tick()
            except (MDBError,LibraryError,OSError,ValueError,TypeError,sqlite3.Error):pass
    thread = Thread(target=run, name='MDM Personal library sync', daemon=True)
    thread.start()
    return thread
