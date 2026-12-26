import importlib.util,json,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.modules.setdefault('xbmcvfs',types.SimpleNamespace(translatePath=lambda x:x))
from resources.lib.personal_sync import Personal,Worker,fetch,MDBError
from resources.lib.library_store import Library
from resources.lib.mdblist_account import State
class Addon:
    def __init__(self,path):self.path=path
    def getAddonInfo(self,key):return self.path
class Client:
    def __init__(self):self.rows=[];self.ratings={};self.calls=[];self.apply=True;self.error=None;self.hook=None
    def call(self,method,path,body=None,query=None):
        self.calls.append((method,path,body,query))
        if self.error:raise self.error
        if method=='POST':
            if self.apply:
                for bucket,rows in body.items():
                    media='movie' if bucket=='movies' else 'tv'
                    for row in rows:
                        identifier=row.get('tmdb') or row['ids']['tmdb'];key=(media,identifier)
                        if path.startswith('/watchlist'):
                            if path.endswith('/add') and key not in self.rows:self.rows.append(key)
                            if path.endswith('/remove') and key in self.rows:self.rows.remove(key)
                        elif path.endswith('/remove'):self.ratings.pop(key,None)
                        else:self.ratings[key]=row['rating']
            return {'added':{'movies':1}}
        if path=='/watchlist/items':return {b:[dict(id=i,title='Remote title') for m,i in self.rows if m==media] for b,media in [('movies','movie'),('shows','tv')]}
        if self.hook:self.hook();self.hook=None
        return {b:[dict(rating=v,**{media if media=='movie' else 'show':dict(ids={'tmdb':i})}) for (m,i),v in self.ratings.items() if m==media] for b,media in [('movies','movie'),('shows','tv')]}
class PersonalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addon=Addon(self.temp.name);self.state=State(self.addon)
        self.store=Personal(self.addon);self.client=Client();self.worker=Worker(self.addon)
        self.invalid=patch.object(Personal,'invalidate');self.invalid.start()
        module=types.SimpleNamespace(connected_client=lambda state,current:(self.client,current))
        self.modules=patch.dict(sys.modules,{'resources.lib.mdblist_browse':module});self.modules.start()
        self.row=dict(media='movie',tmdb_id=630,title='Film',date='',plot='',poster='',backdrop='')
    def tearDown(self):self.modules.stop();self.invalid.stop();self.temp.cleanup()
    def connect(self,identifier='test-user'):
        assert self.state.connect({'id':identifier,'name':'Test'},{'access_token':'test','refresh_token':'test','expires_in':3600,'scope':'write'},sync=True)
    def pending(self):return self.store.pending()
    def test_local_toggle_does_not_touch_remote_or_other_local_lists(self):
        library=Library(self.addon);other=library.create('Other');library.add(self.row,other)
        self.assertEqual(self.store.value('movie',630),(False,0))
        self.store.edit(self.row,'watchlist',1);self.assertTrue(self.store.value('movie',630)[0])
        self.store.edit(self.row,'watchlist',0);self.assertFalse(self.store.value('movie',630)[0])
        self.assertTrue(library.memberships('movie',630));self.assertFalse(self.client.calls)
    def test_watchlist_is_optimistic_durable_then_verified(self):
        self.connect();self.store.edit(self.row,'watchlist',1)
        self.assertTrue(Personal(self.addon).value('movie',630)[0]);self.assertEqual(self.pending(),1)
        self.worker.tick();self.assertEqual(self.pending(),0)
        self.assertIn(('POST','/watchlist/items/add',{'movies':[{'tmdb':630}]},None),self.client.calls)
        self.store.edit(self.row,'watchlist',0);self.worker.tick()
        self.assertEqual(self.store.rows(),[]);self.assertEqual(self.pending(),0)
    def test_like_and_remove_use_rating_api_and_readback(self):
        self.connect();row=dict(self.row,media='tv');self.store.edit(row,'rating',10);self.worker.tick()
        self.assertEqual(self.store.value('tv',630)[1],10);self.assertEqual(self.pending(),0)
        self.assertIn(('POST','/sync/ratings',{'shows':[{'ids':{'tmdb':630},'rating':10}]},None),self.client.calls)
        self.store.edit(row,'rating',0);self.worker.tick();self.assertEqual(self.store.value('tv',630)[1],0)
        self.assertIn(('POST','/sync/ratings/remove',{'shows':[{'ids':{'tmdb':630}}]},None),self.client.calls)
    def test_accepted_response_without_matching_readback_stays_pending(self):
        self.connect();self.client.apply=False;self.store.edit(self.row,'watchlist',1);self.worker.tick()
        self.assertEqual(self.pending(),1);self.assertTrue(self.store.value('movie',630)[0])
        with self.store.db() as db:self.assertGreater(db.execute('SELECT due FROM edits').fetchone()[0],0)
    def test_newer_edit_is_not_deleted_by_an_older_response(self):
        self.connect();self.store.edit(self.row,'watchlist',1)
        self.client.hook=lambda:self.store.edit(self.row,'watchlist',0)
        self.worker.tick();self.assertEqual(self.pending(),1);self.assertFalse(self.store.value('movie',630)[0])
        self.worker.tick();self.assertEqual(self.pending(),0)
    def test_account_switch_cannot_expose_or_submit_old_edits(self):
        self.connect();self.store.edit(self.row,'watchlist',1)
        current=self.state.connection();self.state.replace(None,current['generation']);self.connect('different-user')
        self.worker.tick();self.assertEqual(self.store.rows(),[])
        self.assertFalse(any(c[0]=='POST' for c in self.client.calls))
    def test_rate_limit_preserves_edit_and_delays_retry(self):
        self.connect();self.store.edit(self.row,'watchlist',1);self.client.error=MDBError('rate_limited',120)
        self.worker.tick();self.assertEqual(self.pending(),1)
        with self.store.db() as db:self.assertGreater(db.execute('SELECT due FROM edits').fetchone()[0],self.worker.next_refresh-1)
    def test_remote_changes_are_pulled_without_local_library_mutation(self):
        self.connect();self.client.rows=[('tv',1396)];self.client.ratings={('movie',630):8};self.worker.tick()
        self.assertEqual(self.store.rows()[0]['tmdb_id'],1396);self.assertEqual(self.store.value('movie',630)[1],8)
        self.assertEqual(Library(self.addon).rows(),[])
    def test_malformed_snapshot_cannot_replace_existing_cache(self):
        self.connect();self.client.rows=[('movie',630)];self.worker.tick();self.worker.next_refresh=0
        self.client.call=Mock(return_value={'movies':None});self.worker.tick()
        self.assertEqual(self.store.rows()[0]['tmdb_id'],630)
    def test_paged_ratings_include_later_pages_and_reject_bad_objects(self):
        client=Mock();client.call.side_effect=[{'movies':[],'shows':[]},{'movies':[], 'pagination':{'has_more':True}}, {'shows':[{'rating':8,'show':{'ids':{'tmdb':1396}}}]}]
        self.assertEqual(fetch(client)['ratings'],{'tv:1396':8})
        client.call.side_effect=[{'movies':[{'movie':None}]}]
        with self.assertRaises(MDBError):fetch(client)
if __name__=='__main__':unittest.main()
