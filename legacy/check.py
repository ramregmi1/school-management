"""Isolated end-to-end tests using only Python's standard library."""
import tempfile,threading,json
from pathlib import Path
from urllib.request import Request,build_opener,HTTPCookieProcessor
from urllib.parse import urlencode
from urllib.error import HTTPError
import app
from datetime import datetime,timedelta

url='http://127.0.0.1:8765'
def request(action='',key='',path='/',**fields):
    data=urlencode(dict(action=action,key=key,**fields)).encode() if action else None
    return browser.open(Request(url+path,data,{'Origin':url})).read().decode()
def login(user):
    global browser
    browser=build_opener(HTTPCookieProcessor())
    page=request('login',id=user,**{'pass':keys[user]})
    assert 'Sign out' in page
    print(user,'OK')
    return page
def deny(*args,**fields):
    try:request(*args,**fields)
    except HTTPError as e:
        assert e.code==403
        return
    raise AssertionError('Access unexpectedly allowed')

with tempfile.TemporaryDirectory() as temp:
    app.DB=temp+'/demo.db'
    app.now=lambda:datetime(2026,12,27,10,5)
    app.init()
    keys=dict(line.split(' / ') for line in Path(app.DB+'.keys').read_text().splitlines())
    server=app.ThreadingHTTPServer(('127.0.0.1',8765),app.Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    page=login('ram')
    assert 'C Programming' in page and 'Discrete Structure' not in page
    request('reply',1,text='My response')
    deny('cancel',1)
    assert 'C Programming' not in login('sandip')
    assert 'My response' in login('teacher')
    deny('mark',1,to='sandip',state='Present')
    request('mark',1,to='ram',state='Present')
    request('score',1,to='ram',score=82)
    assert 'Present' in login('coord')
    request('verify',1)
    request('staff',1,state='Late')
    fields=dict(teacher='teacher',start='2026-12-27T10:15',end='11:15',room='Studio')
    request('schedule',**fields)
    deny('schedule',**fields)
    with app.connect() as db:key=db.execute('select max(id) from lessons').fetchone()[0]
    assert 'Studio' in login('ram')
    assert 'Studio' in request(path='/alerts')
    assert 'Studio' not in login('sandip')
    login('coord')
    request('cancel',key)
    login('ram')
    assert not json.loads(request(path='/alerts'))[0]
    login('chief')
    request('approve',1)
    login('school-desk')
    deny('publish',1)
    assert 'Anita' not in login('desk')
    request('program',name='BCA',levels=8,kind='Semester')
    assert 'Archived' in request('toggle','BCA')
    request('publish',1)
    assert 'Anita' not in login('it')
    request('notice',to='Student',text='Demo notice')
    assert '82/100' in login('ram')
    assert '82/100' not in login('sandip')
    assert 'Demo notice' not in login('school-ram')
    assert 'Approved result' in login('university')
    login('admin')
    server.shutdown()
    server.server_close()
    print('Passed')
