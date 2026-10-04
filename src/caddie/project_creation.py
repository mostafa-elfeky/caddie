"""Bounded background project creation, with progress from actual setup work."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import threading
import time
import uuid

from . import project_registry
from . import project_setup


class CreationJobs:
    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = {}
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='project-setup')

    def start(self, root, name):
        if not isinstance(root, str) or not isinstance(name, str):
            raise ValueError('Enter a project name and folder path.')
        with self.lock:
            for key in list(self.jobs):
                item = self.jobs[key]
                if item['status'] != 'running' and time.time()-item['updated_at'] > 3600:
                    del self.jobs[key]
            active = [item for item in self.jobs.values() if item['status']=='running']
            duplicate = next((item for item in active if item['root']==root and item['name']==name), None)
            if duplicate:
                return deepcopy(duplicate)
            if len(active) >= 4:
                raise ValueError('Other projects are being prepared. Try again when one finishes.')
            job = {'id':uuid.uuid4().hex,'root':root,'name':name,'status':'running','updated_at':time.time(),
                   'steps':[{'id':key,'label':label,'state':'pending','detail':''} for key,label in project_setup.STEPS]}
            self.jobs[job['id']] = job
        self.pool.submit(self._run, job['id'])
        return self.get(job['id'])

    def get(self, key):
        with self.lock:
            if key not in self.jobs:
                raise ValueError('Setup progress is no longer available. Check the project list and retry if needed.')
            return deepcopy(self.jobs[key])

    def _run(self, key):
        def progress(step, state, detail=''):
            with self.lock:
                job = self.jobs[key]
                item = next(item for item in job['steps'] if item['id']==step)
                item.update(state=state, detail=detail)
                job['updated_at'] = time.time()
        try:
            job = self.get(key)
            result = project_registry.add_project(job['root'],job['name'],progress)
            with self.lock:
                self.jobs[key].update(status='done',project=result,updated_at=time.time())
        except Exception as exc:
            with self.lock:
                job = self.jobs[key]
                failed = next((step for step in job['steps'] if step['state']=='running'), None)
                if failed is None:
                    failed = next((step for step in job['steps'] if step['state']=='pending'), None)
                if failed:
                    failed.update(state='error',detail=str(exc))
                job.update(status='error',error=str(exc),updated_at=time.time())
