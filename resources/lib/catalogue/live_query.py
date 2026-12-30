"""One bounded worker and a five-second debounce; GUI updates stay on the GUI owner."""
from collections import OrderedDict
from queue import Queue, Empty, Full
from threading import Thread
from time import monotonic

class Query:
    def __init__(self, fetch, delay=5):
        self.fetch=fetch;self.delay=delay;self.text='';self.changed=0;self.generation=0
        self.sent=-1;self.closed=False;self.jobs=Queue(maxsize=1);self.results=Queue(maxsize=2)
        self.cache=OrderedDict()
        self.worker=Thread(target=self.work, name='MDM catalogue query', daemon=True);self.worker.start()
    def edit(self,text,now=None):
        text=' '.join(str(text).split())[:200]
        if text==self.text:return False
        self.text=text;self.changed=monotonic() if now is None else now;self.generation+=1
        return True
    def submit(self,now=None,force=False):
        now=monotonic() if now is None else now
        if self.closed or not self.text or self.sent==self.generation or not force and now-self.changed<self.delay:return False
        self.sent=self.generation
        job=(self.generation,self.text)
        try:self.jobs.get_nowait()
        except Empty:pass
        self.jobs.put_nowait(job);return True
    def work(self):
        while True:
            job=self.jobs.get()
            if job is None:return
            generation,text=job
            if self.closed:return
            if generation!=self.generation:continue
            error=None
            try:
                key=text.casefold()
                if key not in self.cache:
                    self.cache[key]=self.fetch(text)
                    if len(self.cache)>32:self.cache.popitem(last=False)
                data=self.cache[key]
            except Exception:
                data=None;error='Could not load results. Try Search again.'
            if self.closed:return
            try:self.results.put_nowait((generation,text,data,error))
            except Full:
                try:self.results.get_nowait()
                except Empty:pass
                self.results.put_nowait((generation,text,data,error))
    def poll(self):
        latest=None
        while True:
            try:row=self.results.get_nowait()
            except Empty:return latest
            if row[0]==self.generation:latest=row
    def close(self):
        self.closed=True;self.generation+=1
        try:self.jobs.get_nowait()
        except Empty:pass
        try:self.jobs.put_nowait(None)
        except Full:pass
