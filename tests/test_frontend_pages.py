from pathlib import Path
from unittest.mock import Mock
import pytest
from streamlit.testing.v1 import AppTest
import requests


def test_cloud_startup_without_repository_on_import_path(tmp_path):
    import os
    import subprocess
    import sys
    script=str(Path(__file__).resolve().parents[1] / 'frontend/Home.py')
    check="""
import sys
from streamlit.testing.v1 import AppTest
app=AppTest.from_file(sys.argv[1]).run(timeout=15)
assert not app.exception, 'Frontend startup failed outside repository working directory'
assert any(field.label=='Email' for field in app.text_input)
"""
    environment={**os.environ,'API_BASE_URL':'https://backend.example'}
    result=subprocess.run([sys.executable,'-I','-c',check,script],cwd=tmp_path,
                          env=environment,capture_output=True,text=True,timeout=45)
    assert result.returncode==0, 'Isolated Streamlit startup failed; investigate subprocess locally without exposing environment values'


@pytest.mark.parametrize('page', ['Overview','Assistant','Tasks','Planner','Memory','Research','Documents','Email & Calendar','Settings'])
def test_workspace_pages_render_without_errors(monkeypatch,page):
    monkeypatch.setenv('API_BASE_URL','https://backend.example')
    def response(url,**kwargs):
        result=Mock(status_code=200)
        data=[]
        if url.endswith('/api/plan'): data={'items':[]}
        if url.endswith('/api/config/status'): data={'mode':'production','provider':'demo','issues':[]}
        result.json.return_value=data
        return result
    monkeypatch.setattr(requests,'get',response)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'frontend/Home.py'))
    app.session_state['token']='synthetic-test-token'
    app.session_state['user']={'name':'Synthetic'}
    app.run(timeout=15)
    app.sidebar.radio[0].set_value(page).run(timeout=15)
    assert not app.exception


def test_failed_task_submission_preserves_error(monkeypatch):
    monkeypatch.setenv('API_BASE_URL','https://backend.example')
    response=Mock(status_code=200)
    response.json.return_value=[]
    monkeypatch.setattr(requests,'get',Mock(return_value=response))
    def fail(*a,**k): raise requests.ConnectionError()
    monkeypatch.setattr(requests,'post',fail)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'frontend/Home.py'))
    app.session_state['token']='synthetic-test-token'
    app.session_state['user']={'name':'Synthetic'}
    app.run().sidebar.radio[0].set_value('Tasks').run()
    app.text_input[0].set_value('Synthetic task')
    next(b for b in app.button if b.label=='Add task').click().run()
    assert app.error


@pytest.mark.parametrize('button,target', [('Open assistant ↗','Assistant'),('Manage tasks ↗','Tasks'),('Build my plan ↗','Planner')])
def test_dashboard_shortcuts_open_their_workspace(monkeypatch,button,target):
    monkeypatch.setenv('API_BASE_URL','https://backend.example')
    def response(url,**kwargs):
        result=Mock(status_code=200)
        result.json.return_value={'items':[]} if url.endswith('/api/plan') else ({'provider':'demo'} if url.endswith('/api/config/status') else [])
        return result
    monkeypatch.setattr(requests,'get',response)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'frontend/Home.py'))
    app.session_state['token']='synthetic-test-token'
    app.session_state['user']={'name':'Synthetic'}
    app.run()
    next(b for b in app.button if b.label==button).click().run()
    assert app.sidebar.radio[0].value==target
    assert not app.exception


def test_calendar_creation_requires_exact_review_and_checkbox(monkeypatch):
    monkeypatch.setenv('API_BASE_URL','https://backend.example')
    def get(url,**kwargs):
        result=Mock(status_code=200)
        result.json.return_value={'configured':True,'calendar_write_connected':True} if url.endswith('/google/status') else []
        return result
    calls=[]
    def post(url,**kwargs):
        calls.append((url,kwargs['json']))
        result=Mock(status_code=200)
        result.json.return_value=({'approval_id':123,'calendar':'primary','reminder_method':'popup',**kwargs['json']}
                                  if url.endswith('/prepare') else {'created':True})
        return result
    monkeypatch.setattr(requests,'get',get)
    monkeypatch.setattr(requests,'post',post)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'frontend/Home.py'))
    app.session_state['token']='synthetic-test-token'
    app.session_state['user']={'name':'Synthetic'}
    app.run().sidebar.radio[0].set_value('Email & Calendar').run()
    next(field for field in app.text_input if field.label=='Event title').set_value('Synthetic reminder')
    next(b for b in app.button if b.label=='Review event and reminder').click().run()
    create=next(b for b in app.button if b.label=='Create approved event')
    assert create.disabled and len(calls)==1
    assert calls[0][1]['starts_at'].endswith('+05:30')
    next(c for c in app.checkbox if c.label=='I approve creating this exact event and reminder now').check().run()
    next(b for b in app.button if b.label=='Create approved event').click().run()
    assert calls[-1][0].endswith('/calendar/events/create/123')
    assert calls[-1][1]=={'approve_create':True}
    assert not app.exception
