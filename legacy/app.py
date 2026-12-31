"""UCMS local teaching edition. Run with Python 3.10+."""
from datetime import datetime,timedelta,timezone
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
from http.cookies import SimpleCookie
from html import escape
import hashlib,secrets,sqlite3,time,os,webbrowser

ROOT=Path(__file__).parent
DB=os.getenv('UCMS_DB',str(ROOT/'campus.db'))
def now():
    return datetime.now(timezone(timedelta(hours=5,minutes=45))).replace(tzinfo=None)
def connect():
    db=sqlite3.connect(DB)
    db.row_factory=sqlite3.Row
    return db
def digest(key,salt):
    return hashlib.pbkdf2_hmac('sha256',key.encode(),salt,600000)
def account(q,user,name,role,org,group='',program='',subject=''):
    salt=secrets.token_bytes(16)
    password=secrets.token_urlsafe(9)
    q('insert into users values(?,?,?,?,?,?,?,?,?)',(user,name,role,org,group,program,subject,salt,digest(password,salt)))
    return password
def init():
    with connect() as db:
        q=db.execute
        if q("select 1 from sqlite_master where name='users'").fetchone():return
        db.executescript("""
        create table org(id text primary key,parent text);
        create table users(id text primary key,name,role,org,grp,program,subject,salt,hash);
        create table sessions(token primary key,user,expiration);
        create table programs(org,name,levels integer,kind,active default 1,primary key(org,name));
        create table groups(id integer primary key,org,program,level integer,section,unique(org,program,level,section));
        create table lessons(id integer primary key,grp,teacher,subject,start,end,room,status);
        create table items(id integer primary key,recipient,kind,body,author,reply,stamp);
        create table attendance(lesson,user,state,primary key(lesson,user));
        create table results(id integer primary key,lesson,user,marks integer,state,unique(lesson,user));
        create table audit(id integer primary key,org,actor,action,stamp);
        """)
        q("insert into org values('Valley University',''),('Himal College','Valley University'),('Summit School','')")
        keys=[]
        def add(*args):
            keys.append(args[0]+' / '+account(q,*args))
        for org,tag in [('Himal College',''),('Summit School','school-')]:
            program='Grade' if tag else 'CSIT'
            q("insert into programs values(?,?,?,?,1)",(org,program,12 if tag else 8,'Grade' if tag else 'Semester'))
            if not tag:q("insert into programs values(?,?,?,?,1)",(org,'BBS',4,'Year'))
            for n,student,course in [(1,'ram','C Programming'),(2,'sandip','Discrete Structure')]:
                g=q("insert into groups(org,program,level,section) values(?,?,?,'A')",(org,program,n)).lastrowid
                subject=('Reading' if n==1 else 'Science') if tag else course
                teacher=tag+('teacher' if n==1 else 'math')
                add(tag+student,student.title(),'Student',org,g,program)
                add(teacher,'Maya Rai' if n==1 else 'Nisha Karki','Teacher',org,g,program,subject)
                for day in range(7):
                    date=(now()+timedelta(days=day)).date()
                    if date.weekday()==5:continue
                    q("insert into lessons values(NULL,?,?,?,?,?,?,'Scheduled')",(g,teacher,subject,f'{date}T09:00',f'{date}T10:00',f'20{n}'))
                q("insert into items values(NULL,?,?,?,?,?,?)",(tag+student,'Task','Prepare a one-page summary of the first chapter.',teacher,'',str(now())[:16]))
            add(tag+'coord','Anita Shah','Coordinator',org,'',program)
            for user,role in [('desk','Receptionist'),('it','IT Specialist'),('chief','Chief')]:
                add(tag+user,user.title(),role,org)
        add('university','University office','University','Valley University')
        add('admin','Platform office','Administrator','')
        file=Path(DB+'.keys')
        with open(file,'w') as out:out.write('\n'.join(keys))
        file.chmod(0o600)
        print('Local demo accounts (user / password)\n'+'\n'.join(keys),flush=True)

def h(x):return escape(str(x))
def require(ok):
    if not ok:raise ValueError
def field(name,label,kind='text',extra=''):
    return f'<label>{label}<input required name="{name}" type="{kind}" {extra}></label>'
def select(name,label,choices):
    return f'<label>{label}<select required name="{name}">'+''.join(f'<option value="{h(k)}">{h(v)}</option>' for k,v in choices)+'</select></label>'
def card(title,body):
    return '<article><h2>'+h(title)+'</h2>'+(body or '<small>No entries yet</small>')+'</article>'
def row(title,detail='',controls=''):
    return f'<div class="row"><div><b>{h(title)}</b><small>{h(detail)}</small></div>{controls}</div>'
def form(action,controls='',label='Save',key=''):
    return f'<form method="post"><input type="hidden" name="action" value="{action}"><input type="hidden" name="key" value="{h(key)}">'+controls+f'<button>{label}</button></form>'
def group(g):
    return f"{g['program']} · {g['kind']} {g['level']} · {g['section']}"
def stamp(s):return datetime.fromisoformat(s).strftime('%a %d %b · %H:%M')

def portal(q,u,f):
    uid,r,o,p,g=[u[k] for k in ('id','role','org','program','grp')]
    a=f.get('action','')
    key=f.get('key','')
    def allrows(sql,*args):return q(sql,args).fetchall()
    def get(sql,*args):
        result=q(sql,args).fetchone()
        require(result)
        return result
    def send(to,kind,text):
        q("insert into items values(NULL,?,?,?,?,?,?)",(to,kind,text,uid,'',str(now())[:16]))
    def log(text):
        q('insert into audit values(NULL,?,?,?,?)',(o,uid,text,str(now())[:16]))
    def people(role):
        return allrows("select * from users where org=? and role=?",o,role)
    groups=allrows('select g.*,kind,active from groups g join programs p on g.org=p.org and g.program=p.name where g.org=?',o)
    classes={str(x['id']):group(x) for x in groups if (r=='Coordinator' and x['program']==p) or x['id']==g}
    lessons=allrows('select l.*,u.name from lessons l join users u on u.id=l.teacher where u.org=? order by start',o)
    scope=[l for l in lessons if str(l['grp']) in classes and (r!='Teacher' or l['teacher']==uid)]
    def chosen():
        return next((x for x in scope if str(x['id'])==key),None)
    def roster(l):
        return allrows("select * from users where org=? and grp=? and role='Student'",o,l['grp'])
    def schedule():
        lines=''
        for l in scope:
            if l["end"]<now().isoformat()[:16] or l["start"]>(now()+timedelta(days=7)).isoformat():continue
            info=f"{l['name']} · Room {l['room']} · {l['status']}"
            controls=''
            if r=='Coordinator' and l['status']!='Cancelled':
                controls='<details><summary>Edit</summary>'+lessonform(l)+form('cancel','','Cancel class',l['id'])+'</details>'
            lines+=row(l['subject']+' · '+stamp(l['start'])+' – '+l['end'][-5:],info,controls)
        return card('Class routine · next seven days',lines)
    def inbox():
        lines=''
        for x in allrows('select * from items where recipient=? order by id desc',uid):
            button=form('reply',field('text','Your response'),'Submit',x['id']) if x['kind']=='Task' and not x['reply'] else ''
            lines+=row(x['body'],x['kind']+' · '+x['stamp']+(' · Submitted: '+x['reply'] if x['reply'] else ''),button)
        return card('Notifications & tasks',lines)
    def taskbox(targets):
        return card('Assign work',form('task',select('to','Recipient',[(x['id'],x['name']) for x in targets])+field('text','Instructions'),'Assign'))+card('Work sent',''.join(row(x['body'],x['recipient']+' · '+(x['reply'] or 'Pending')) for x in allrows("select * from items where author=? and kind='Task'",uid)))
    def records(person):
        return ''.join(row(x['subject'],stamp(x['start'])+' · '+x['state']) for x in allrows('select * from attendance a join lessons l on l.id=a.lesson where a.user=? order by start desc',person))
    def results(state,action='',button=''):
        lines=''
        for x in allrows('select z.*,l.subject,l.grp,u.name,u.program from results z join users u on z.user=u.id join lessons l on l.id=z.lesson where u.org=? and z.state=?',o,state):
            if r=='Student' and x['user']!=uid:continue
            if r=='Coordinator' and x['program']!=p:continue
            control=form(action,'',button,x['id']) if action else ''
            lines+=row(x['name']+' · '+x['subject'],str(x['marks'])+'/100 · '+state,control)
        return card('Results · '+state,lines)
    if a=='reply' and r in ('Student','Teacher'):
        require(q("update items set reply=? where id=? and recipient=? and kind='Task' and reply=''",(f['text'],key,uid)).rowcount)
        return
    if a=='task' and r in ('Teacher','Coordinator'):
        target=get("select * from users where id=? and org=? and role in ('Teacher','Student')",f['to'],o)
        require(str(target['grp']) in classes and (r=='Coordinator' or target['role']=='Student'))
        send(target['id'],'Task',f['text'])
        return
    if a in ('verify','approve','publish'):
        role,old,new={'verify':(['Coordinator'],'Submitted','Verified'),'approve':(['Chief'],'Verified','Approved'),'publish':(['Receptionist','IT Specialist'],'Approved','Published')}[a]
        require(r in role)
        result=get('select z.*,u.program from results z join users u on u.id=z.user where z.id=? and z.state=? and u.org=?',key,old,o)
        require(r!='Coordinator' or p==result['program'])
        q('update results set state=? where id=?',(new,key))
        if a=='publish':send(result['user'],'Result','Your result is available in Results.')
        log(new+' result #'+key)
        return
    output=''
    # 1. Student
    if r=='Student':
        staff=allrows("select name,id from users where org=? and program=? and role='Coordinator'",o,p)
        output=schedule()+inbox()+card('Academic team',''.join(row(x['name'],'Coordinator · '+x['id']) for x in staff)+''.join(row(x['name'],x['subject']) for x in people('Teacher') if x['grp']==g))+card('My attendance',records(uid))+results('Published')
    # 2. Teacher
    elif r=='Teacher':
        students=allrows("select * from users where org=? and grp=? and role='Student'",o,g)
        states=[(v,v) for v in ('Present','Absent','Late','Leave')]
        if a in ('mark','score'):
            l=chosen()
            require(l and l['status']!='Cancelled' and f['to'] in [s['id'] for s in students])
            if a=='mark':
                require((f['state'],f['state']) in states and l['start']<=now().isoformat())
                q('insert or replace into attendance values(?,?,?)',(key,f['to'],f['state']))
            else:
                require(0<=int(f['score'])<=100)
                q("insert into results values(NULL,?,?,?,'Submitted')",(key,f['to'],int(f['score'])))
            log(a+' '+key+' '+f['to'])
            return
        recipients=select('to','Student',[(s['id'],s['name']) for s in students])
        choices=select('key','Session',[(l['id'],stamp(l['start'])) for l in scope if l['status']!='Cancelled' and l['start']<=now().isoformat()])
        output=schedule()+inbox()+card('Attendance · '+u['subject'],form('mark',recipients+choices+select('state','Attendance',states)))+card('Submit marks',form('score',recipients+select('key','Assessment session',[(l['id'],stamp(l['start'])) for l in scope if l['status']!='Cancelled'])+field('score','Marks out of 100','number','min=0 max=100'),'Submit'))+taskbox(students)+card('My attendance',records(uid))
    # 3. Coordinator
    elif r=='Coordinator':
        targets=[x for x in people('Teacher')+people('Student') if x['program']==p]
        teachers=[(x['id'],x['name']+' · '+x['subject']+' · '+classes[str(x['grp'])]) for x in targets if x['role']=='Teacher']
        def lessonform(l=None):
            return form('schedule',('' if l else select('teacher','Teacher and class',teachers))+field('start','Start (Nepal)','datetime-local')+field('end','End','time')+field('room','Room'),'Save',l['id'] if l else '')
        if a in ('schedule','cancel'):
            l=chosen()
            if key:require(l and l['status']!='Cancelled')
            if a=='cancel':
                require(l)
                q("update lessons set status='Cancelled' where id=?",(key,))
                msg=l['subject']+' cancelled · '+stamp(l['start'])
            else:
                t=get("select * from users where org=? and program=? and role='Teacher' and id=?",o,p,l['teacher'] if l else f['teacher'])
                start,room=f['start'],f['room']
                end=start[:11]+f['end']
                require(now()<datetime.fromisoformat(start)<datetime.fromisoformat(end))
                require(not any(str(x['id'])!=key and x['status']!='Cancelled' and x['start']<end and x['end']>start and (x['grp']==t['grp'] or x['teacher']==t['id'] or x['room'].lower()==room.lower()) for x in lessons))
                if l:q("update lessons set start=?,end=?,room=?,status='Updated' where id=?",(start,end,room,key))
                else:key=q("insert into lessons values(NULL,?,?,?,?,?,?,'Scheduled')",(t['grp'],t['id'],t['subject'],start,end,room)).lastrowid
                l=get('select * from lessons where id=?',key)
                msg=l['subject']+' · '+stamp(start)+' · Room '+room
            for person in roster(l):send(person['id'],'Routine',msg)
            send(l['teacher'],'Routine',msg)
            log(msg)
            return
        if a=='staff':
            l=chosen()
            require(l and l['status']!='Cancelled' and l['start']<=now().isoformat() and f['state'] in ('Present','Absent','Late','Leave'))
            q('insert or replace into attendance values(?,?,?)',(key,l['teacher'],f['state']))
            log('Teacher attendance '+key)
            return
        output=schedule()+card('Schedule a class',lessonform())+taskbox(targets)+results('Submitted','verify','Verify')+card('Teacher attendance',form('staff',select('key','Session',[(x['id'],x['name']+' · '+stamp(x['start'])) for x in scope if x['start']<=now().isoformat() and x['status']!='Cancelled'])+select('state','Attendance',[(v,v) for v in ('Present','Absent','Late','Leave')])))+''.join(card(x['name']+' · '+x['role'],records(x['id'])) for x in targets)
    # 4. Reception and IT
    elif r in ('Receptionist','IT Specialist'):
        output=results('Approved','publish','Publish privately')
        if r=='Receptionist':
            if a=='program':
                require(1<=int(f['levels'])<=30 and f['kind'] in ('Semester','Grade','Year'))
                q('insert into programs values(?,?,?,?,1)',(o,f['name'],int(f['levels']),f['kind']))
                return
            if a=='toggle':
                require(q('update programs set active=1-active where name=? and org=?',(key,o)).rowcount)
                return
            programs=allrows('select * from programs where org=?',o)
            output+=card('Programs',''.join(row(x['name'],str(x['levels'])+' levels · '+('Active' if x['active'] else 'Archived'),form('toggle','','Archive' if x['active'] else 'Restore',x['name'])) for x in programs))+card('Add a program',form('program',field('name','Name')+field('levels','Levels','number')+select('kind','Structure',[(x,x) for x in ('Semester','Year','Grade')]),'Add'))
    # 5. Chief
    elif r=='Chief':
        output=card('Coordinators',''.join(row(x['name'],x['program']+' · '+x['id']) for x in people('Coordinator')))+results('Verified','approve','Approve')+card('Coordinator activity',''.join(row(x['action'],x['stamp']) for x in allrows("select a.* from audit a join users u on a.actor=u.id where a.org=? and u.role='Coordinator' order by a.id desc",o)))
    # 6. University
    elif r=='University':
        output=card('Affiliated institutions',''.join(row(x['id']) for x in allrows('select * from org where parent=?',o)))+card('Chief activity',''.join(row(x['action'],x['org']+' · '+x['stamp']) for x in allrows("select a.* from audit a join users u on a.actor=u.id join org i on i.id=a.org where i.parent=? and u.role='Chief' order by a.id desc",o)))
    # 7. Platform
    elif r=='Administrator':
        if a=='org':
            require(f['parent']=='-' or allrows("select id from org where id=? and parent=''",f['parent']))
            q('insert into org values(?,?)',(f['name'],'' if f['parent']=='-' else f['parent']))
            return
        output=card('Institutions',''.join(row(x['id'],x['parent'] or 'Independent') for x in allrows('select * from org')))+card('Register institution',form('org',field('name','Name')+select('parent','Affiliation',[('-','Independent')]+[(x['id'],x['id']) for x in allrows("select * from org where parent=''")]),'Register'))
    if r in ('Coordinator','Receptionist','IT Specialist','Chief','University'):
        targets=allrows("select * from users where role in ('Student','Teacher') and org in (select id from org where parent=?)",o) if r=='University' else people('Teacher')+people('Student')
        if r=='Coordinator':targets=[x for x in targets if x['program']==p]
        audience={'all':'All students and teachers','Student':'Students','Teacher':'Teachers',**classes}
        if a=='notice':
            require(f['to'] in audience)
            for x in targets:
                if f['to'] in ('all',x['role'],str(x['grp'])):send(x['id'],'Notice',f['text'])
            log('Sent notice · '+f['text'])
            return
        output=card('Send a notice',form('notice',select('to','Audience',audience.items())+field('text','Message'),'Send'))+output
    require(not a)
    return classes.get(str(g),p or o or 'Platform'),output

class Handler(BaseHTTPRequestHandler):
    def redirect(self,cookie=None):
        self.send_response(303)
        self.send_header('Location','/')
        if cookie:self.send_header('Set-Cookie','sid='+cookie+'; HttpOnly; SameSite=Strict; Path=/')
        self.end_headers()
    def page(self,content,status=200):
        data=(ROOT/'layout.html').read_text(encoding='utf-8').replace('<!--APP-->',content).encode()
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(data)
    def handle_app(self):
        if self.path not in ('/','/alerts'):return self.send_error(404)
        db=connect()
        try:
            with db:
                q=db.execute
                post=self.command=='POST'
                if post:
                    require(self.headers.get('Origin')=='http://'+self.headers['Host'])
                    require(self.headers['Host'] in ('localhost:8765','127.0.0.1:8765'))
                    size=int(self.headers['Content-Length'])
                    require(0<size<=16000)
                    f={k:v[-1].strip() for k,v in parse_qs(self.rfile.read(size).decode()).items()}
                    require(f['action'] and all(f.values()))
                    db.execute('begin immediate')
                    if f['action']=='login':
                        x=q('select * from users where id=?',(f['id'],)).fetchone()
                        require(x and secrets.compare_digest(digest(f['pass'],x['salt']),x['hash']))
                        token=secrets.token_hex(32)
                        q('insert into sessions values(?,?,?)',(token,x['id'],time.time()+28800))
                        return self.redirect(token)
                else:f={}
                cookies=SimpleCookie(self.headers.get('Cookie',''))
                token=cookies['sid'].value if 'sid' in cookies else ''
                u=q('select * from users join sessions on users.id=sessions.user where token=? and expiration>?',(token,time.time())).fetchone()
                if f.get('action')=='logout':
                    q('delete from sessions where token=?',(token,))
                    return self.redirect('removed')
                if not u:
                    require(not post)
                    if self.path=='/alerts':return self.send_error(401)
                    return self.page('<div class="login"><em>CAMPUS PORTAL</em><h1>Welcome back</h1><p>Sign in to your academic workspace.</p>'+form('login',field('id','Username')+field('pass','Password','password'),'Sign in →')+'</div>')
                if self.path=='/alerts':
                    import json
                    lines=[]
                    if u['role'] in ('Student','Teacher'):
                        current=now()
                        for x in q("select * from lessons where grp=? and status!='Cancelled' and start>? and start<=?",(u['grp'],current.isoformat(),(current+timedelta(minutes=15)).isoformat())):
                            if u['role']=='Student' or x['teacher']==u['id']:lines.append(x['subject']+' at '+x['start'][-5:]+' · Room '+x['room'])
                    count=q('select count(*) from items where recipient=?',(u['id'],)).fetchone()[0]
                    self.send_response(200)
                    self.send_header('Content-Type','application/json')
                    self.send_header('Cache-Control','no-store')
                    self.end_headers()
                    return self.wfile.write(json.dumps([lines,count]).encode())
                result=portal(q,u,f)
                if post:return self.redirect()
                label,content=result
                self.page('<header><div><em>'+h(u['role'].upper())+' / '+h(u['org'])+'</em><h1>'+h(u['name'])+'</h1>'+h(label)+'</div>'+form('logout','','Sign out')+'</header><div id="alerts"></div><main>'+content+'</main>')
        except (ValueError,KeyError,sqlite3.IntegrityError):
            self.page('<article><h2>Request declined</h2>Check your credentials, permissions, duplicate records or scheduling conflicts.<p><a href="/">Return to portal</a></p></article>',403)
        finally:db.close()
    do_GET=do_POST=handle_app

if __name__=='__main__':
    init()
    server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    print('http://127.0.0.1:8765 - Credentials in '+DB+'.keys',flush=True)
    if not os.getenv('UCMS_TEST'):webbrowser.open('http://127.0.0.1:8765')
    server.serve_forever()
