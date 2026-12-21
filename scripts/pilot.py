# DotPilot CLI
import os,sys,subprocess,json,re,time,uuid,datetime,hashlib,base64,unicodedata
from pathlib import Path
os.umask(0o077)
root=Path.home()/'Library/Application Support/DotPilot'
root.mkdir(parents=True,exist_ok=True,mode=0o700)
os.chdir(root)
def clean(s):
    return ''.join(c for c in s if unicodedata.category(c)!='Cf').strip()
def norm(s):return ' '.join(clean(s).casefold().split())
from functools import lru_cache
@lru_cache(maxsize=1)
def inventory():
    d={}
    for base in ['/Applications','/System/Applications','/System/Applications/Utilities',os.path.expanduser('~/Applications')]:
        if os.path.isdir(base):
            for n in sorted(os.listdir(base)):
                if n.endswith('.app') and not n.startswith('.'):d.setdefault(n[:-4],os.path.join(base,n))
    # Workspace catches active apps in nested folders and Finder outside Applications.
    try:
        paths=invoke('inventory')['paths']
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        paths=[]
    for candidate in paths:
        path=Path(candidate).resolve()
        if str(path)=='/System/Library/CoreServices/Finder.app':
            d['Finder']=str(path)
        elif path.suffix=='.app' and not path.name.startswith('.') and any(
             path.is_relative_to(b) for b in ('/Applications','/System/Applications',Path.home()/'Applications')
             ) and not any(x.endswith('.app') for x in path.parent.parts):
            d.setdefault(path.stem,str(path))
    return d
def short(n):
    return clean(n['label']).split('Double tap')[0].strip()[:95]
def apps():
    return {k:v for k,v in inventory().items() if not re.search(r'(?i)terminal|iterm|script editor|automation|automator|shortcuts|password|keychain|securityagent|system settings|console|disk utility|installer|wallet|authenticator|1password|remote desktop|anydesk|teamviewer|uninstall|keypass|bitwarden|keepass|sudo|migration assistant|activity monitor',k)}
def front():
    return ax('status','front')
def same(d,path):
    return os.path.realpath(d.get('bundle',''))==os.path.realpath(path)
def launch(app,paths):
    path=paths[app]
    d=front()
    if not same(d,path):
        subprocess.run(['/usr/bin/open',path],check=True,timeout=10)
        for _ in range(15):
            time.sleep(.35)
            d=front()
            if same(d,path):break
        time.sleep(.55)
    if not same(d,path):return None
    result=ax()
    return result if result.get('pid')==d.get('pid') else None
def require(x,msg):
    if not x:raise ValueError(msg)
def snapshot():
    d=ax()
    require(d.get('pid'),d.get('error','No local access'))
    return d
def stable(app):
    f=front()
    require(app in apps() and same(f,apps()[app]),'Expected app is not in front')
    d=snapshot()
    require(f['pid']==d['pid'],'Focus changed')
    return d
def row(d,n):
    key=json.dumps([d['pid'],n],sort_keys=True).encode()
    return [str(n['id'])+'-'+hashlib.sha256(key).hexdigest()[:12],n['role'],short(n),[x for x in ('search','press','selected','focused') if n.get(x)]]
def basic(op,*args,return_state=False):
    if op=='probe':
        f=front()
        require(f.get('pid'),'Mac accessibility access unavailable')
        return dict(front=clean(f['app']),at_login_window=clean(f['app']).casefold()=='loginwindow',found=len(apps()),navigator=True)
    if op=='apps':return sorted(apps())
    if op=='open':
        app,=args
        require(app in apps(),'Unknown or excluded application')
        d=launch(app,apps())
        require(d,'Launch not verified')
        return dict(active=clean(d['app']),controls=len(d['nodes']))
    app=args[0]
    d=stable(app)
    if op=='list':
        needle=norm(args[1]) if len(args)>1 else ''
        return [row(d,n) for n in d['nodes'] if needle in norm(n['label']) and (short(n) or n.get('search') or n['role']=='ScrollArea')][:65]
    if op=='dismiss':return ax('dismiss',d['pid'])
    token=args[1]
    n=next((n for n in d['nodes'] if row(d,n)[0]==token),None)
    require(n,'Stale control. List again.')
    label=short(n)
    if op=='read':return {k:n[k] for k in ['role','label','url','selected'] if k in n}
    if op=='press':
        require(n.get('press') and label and n['role'] in ('Button','MenuButton','Row','RadioButton','PopUpButton','Tab','StaticText'),'Not a navigation control')
        risk=r'\b(send|share|call|video|pay|confirm|delete|remove|publish|save|post|allow|install|buy|submit|download|upload|record|invite|subscribe|forward|paste|erase|print|grant|accept|sign|join|block|report|ارسال|إرسال|حذف|اتصال|مشاركة|شراء|دفع|تأكيد|موافق|سماح|حفظ|نشر|تنزيل|تسجيل)\b'
        require(norm(label) in ('share media','مشاركة الوسائط') or not re.search(risk,label,re.I),'Review required; navigation only')
        action=['press']
    elif op=='search':
        q=args[2]
        require(n['role']=='TextField' and (n.get('search') or re.search('search|بحث',label,re.I)) and not n.get('value') and q.isprintable() and 0<len(q)<=80,'Expected empty search field')
        action=['search',q]
    elif op=='scroll':
        require(n['role']=='ScrollArea' and args[2] in ('up','down'),'Use a scroll area and up/down')
        action=['scroll',args[2]]
    else:raise ValueError('Unsupported operation')
    result=ax(d['pid'],n['id'],n['label'],n['role'],*action)
    require(result.get('status')==0,'Action rejected or window changed')
    time.sleep(.21 if return_state else .6)
    after=stable(app)
    if return_state:return after
    return dict(performed=op,verified=False,changed=d['nodes']!=after['nodes'],verify='Inspect the result with list')
import tempfile,shutil,struct
driver=str(Path(__file__).resolve().with_name('driver'))
def invoke(*args,data=b'',timeout=18):
    cp=subprocess.run([driver,*map(str,args)],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    require(cp.returncode==0,'Driver failed; check permissions')
    r=json.loads(cp.stdout)
    require('error' not in r,r.get('error','Unknown'))
    return r
def ax(*args):return invoke(*args)
def frame(app):
    f=front()
    require(app in apps() and same(f,apps()[app]),'Expected application is not frontmost')
    w=invoke('native','frame')
    require(w['pid']==f['pid'],'Focus changed')
    w['ref']=hashlib.sha256(json.dumps([w['id'],w['rect'],w['pid']]).encode()).hexdigest()[:14]
    return w
def capture(app,w,op):
    require(w.get('focus')!='Secure','Secure input')
    loc=root/'dotpilot-views'
    loc.mkdir(exist_ok=True,mode=0o700)
    for old in loc.glob('view-*.png'):
        if time.time()-old.stat().st_mtime>180:old.unlink(missing_ok=True)
    path=loc/('view-'+uuid.uuid4().hex+'.png')
    keep=False
    try:
        subprocess.run(['/usr/sbin/screencapture','-x','-o','-l'+str(w['id']),str(path)],check=True,timeout=7,stderr=subprocess.DEVNULL)
        require(frame(app)['ref']==w['ref'],'Window changed during capture')
        path.chmod(0o600)
        width,height=w['rect'][2:]
        with path.open('rb') as f:
            pw,ph=struct.unpack('>II',f.read(24)[16:24])
        res=dict(ref=w['ref'],window_points=[width,height],image_pixels=[pw,ph],origin='top left; use window points')
        if op=='capture-test':return dict(captured=pw>0 and ph>0,bytes=path.stat().st_size,saved=False)
        if op=='shot':
            subprocess.Popen(['/bin/sh','-c','sleep 180; /bin/rm -f -- "$1"','expire',str(path)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            keep=True
            return dict(**res,image=str(path),expires_seconds=180)
        x=invoke('native','ocr',path,timeout=35)
        return dict(**res,lines=[[t,round(width*u),round(height*v),round(c,2)] for t,u,v,c in x['lines']])
    finally:
        if not keep:path.unlink(missing_ok=True)
def widget(d,k):
    n=next((n for n in d['nodes'] if row(d,n)[0]==k),None)
    require(n,'Stale control. List again.')
    return n
def native(app,w,op,*args,data=b''):
    require(frame(app)['ref']==w['ref'],'Window changed')
    result=invoke('native',op,w['id'],*args,data=data)
    time.sleep(.21)
    result['front']=clean(front().get('app',''))
    return result
def editable(multiline=False):
    s=sys.stdin.buffer.read(48001).decode('utf-8','strict')
    require(0<len(s)<=12000 and not any((ord(c)<32 and not (multiline and c=='\n')) or c in '\u2028\u2029' or 127<=ord(c)<=159 for c in s),'Use UTF-8 without controls; LF only in draft/send')
    if multiline:require(s.strip(),'Empty message')
    return s
def verify_target(d,recipient):
    require(recipient.strip() and len(recipient)>=2,'Recipient required')
    ns=d['nodes']; target=norm(recipient)
    group=[norm(n['label']) for n in ns if n['role']=='Group']
    headers=[norm(n['label']) for n in ns if n['role'] in ('Heading','Window')]
    if norm(d.get('app',''))=='whatsapp':
        areas=[n for n in ns if n['role']=='Group' and norm(n['label']).startswith(('messages in chat with ','الرسائل في الدردشة مع '))]
        require(len(areas)==1,'No unique active chat panel')
        area=areas[0]
        def in_panel(n,top=False):
            if not area.get('rect') or not n.get('rect'):return False
            x,y,w,h=area['rect'];a,b,c,e=n['rect']
            return x<=a+c/2<x+w and y<=b+e/2<y+(min(h,110) if top else h)
        titles=[n for n in ns if n['role']=='Button' and n['parent']==area['parent'] and in_panel(n,True) and norm(n['label'])==target]
        require(len(titles)==1,'Active chat title does not match')
        name=norm(area['label'])
        if target.endswith(' (you)'):
            selected=[n for n in ns if n.get('selected') and norm(short(n))==target]
            require(len(selected)==1 and name in ('messages in chat with you','messages in chat with '+target),'Self-chat identity not verified')
        else:
            require(name in ('messages in chat with '+target,'الرسائل في الدردشة مع '+target),'Panel recipient mismatch')
        boxes=[n for n in ns if n['role']=='TextArea' and n['parent']==area['parent'] and in_panel(n) and not n.get('search')]
        require(len(boxes)==1,'No unique message composer')
        return boxes[0]
    require(target in headers or any(g in ['messages in chat with '+target,'الرسائل في الدردشة مع '+target] for g in group),'Active recipient not verified')
def bound(d,recipient,n):
    box=verify_target(d,recipient)
    require(box is None or box==n,'Not the verified message composer')

navhit=str(Path(driver).with_name('navhit25'))
def navigation(op,app,token,expected=''):
    require(app=='WhatsApp','WhatsApp navigation only')
    d=stable(app)
    def inspect(z,prior=0):
        cp=subprocess.run([navhit,str(z['pid']),'inspect',str(prior)],capture_output=True,timeout=6)
        require(cp.returncode==0,'Window inspection failed')
        win=json.loads(cp.stdout)
        require('id' in win,win.get('error','No focused AX window'))
        for i in z['nodes']:
            if i['role']=='Window' and i['parent']==-1 and i.get('rect'):
                require(i['rect']==win['rect'],'Window geometry mismatch')
        return win
    rootwin=inspect(d)
    x,y,w,h=rootwin['rect']
    new={'new chat','دردشة جديدة','محادثة جديدة'}
    def is_picker(z,win):
        if norm(win['label']):return norm(win['label']) in new
        a,b,c,e=win['rect']
        headers=[i for i in z['nodes'] if i['role'] in ('Heading','StaticText') and norm(i['label']) in new and i.get('rect') and a<=i['rect'][0]<a+c and b<=i['rect'][1]<b+min(100,e*.3)]
        return len(headers)==1
    def pack(r):return ','.join(map(str,r))
    def tap(n,px,py,label):
        require(frame(app)['pid']==d['pid'],'App changed')
        cp=subprocess.run([navhit,str(d['pid']),pack(rootwin['rect']),rootwin['label'],str(px),str(py),'AX'+n['role'],pack(n['rect']),label,str(rootwin['id'])],capture_output=True,timeout=6)
        require(cp.returncode==0,'Navigation helper failed')
        obj=json.loads(cp.stdout)
        require(obj.get('performed')=='click',obj.get('error','No click'))
        return obj['id']
    def fresh():
        z=stable(app)
        require(z['pid']==d['pid'],'Application changed')
        return z
    n=widget(d,token)
    if op=='chatrow':
        require(is_picker(d,rootwin) and n['role']=='Button' and norm(expected) and norm(n['label'])==norm(expected),'Expected exact New chat contact')
        require(norm(expected) not in {'new contact','new group','new community','جهة اتصال جديدة','مجموعة جديدة','مجتمع جديد'},'Not a contact')
        require(sum(i['role']=='Button' and norm(i['label'])==norm(expected) for i in d['nodes'])==1,'Ambiguous name')
        g=next((i for i in d['nodes'] if i['id']==n['parent'] and i['role']=='Group'),None)
        require(g and g.get('rect') and n.get('rect'),'Expected a contact group')
        a,b,c,e=g['rect'];u,v,l,k=n['rect']
        require(22<=e<=125 and a>=x and a+c<=x+w and b>=y and b+e<=y+h and a<=u+l/2<a+c and b<=v+k/2<b+e,'Unexpected contact geometry')
        left,right=u-a,a+c-u-l
        require(max(left,right)>=12,'No distinct row surface')
        px=a+8 if left>=right else a+c-8
        ident=tap(g,px,b+e//2,n['label'])
        reason='New chat still visible'
        for delay in (.2,.45,.8):
            time.sleep(delay)
            z=fresh()
            f=frame(app)
            live=inspect(z,ident)
            if live['priorVisible'] or live['id']==ident or is_picker(z,live):continue
            panes=invoke('native','panes',f['id'])['windows']
            if any(norm(i['title']) in new for i in panes) or any(i['role'] in ('Window','Sheet') and norm(i['label']) in new for i in z['nodes']):continue
            try:verify_target(z,expected)
            except ValueError as err:reason=str(err);continue
            return dict(performed='click',verified=True,new_chat_closed=True,active_title=True)
        raise ValueError('Click performed, navigation unverified: '+reason)
    require(not is_picker(d,rootwin),'Close contact picker first')
    panels=[i for i in d['nodes'] if i['role']=='Group' and norm(i['label']).startswith(('messages in chat with ','الرسائل في الدردشة مع ')) and i.get('rect')]
    require(len(panels)==1,'Cannot locate sidebar boundary')
    edge=panels[0]['rect'][0]
    def sidebar(i):
        if not i.get('rect'):return False
        a,b,c,e=i['rect']
        return x<=a and a+c<=edge and y<=b<y+min(215,h*.4) and e>0 and c>0
    require(sidebar(n) and norm(n['label']) in ('search','بحث','search chats','بحث في الدردشات'),'Not a sidebar search control')
    require(expected in ('','menu'),'Unsupported search route')
    clicked=n['role']=='StaticText' or expected=='menu'
    if expected=='menu':
        require(n['role'] in ('StaticText','TextField'),'Invalid sidebar control')
        cp=subprocess.run([navhit,str(d['pid']),'globalSearch',str(rootwin['id'])],capture_output=True,timeout=6)
        require(cp.returncode==0,'Menu inspection failed')
        result=json.loads(cp.stdout)
        require(result.get('performed')=='menu',result.get('error','Menu action failed'))
    elif clicked:
        a,b,c,e=n['rect']
        tap(n,a+c//2,b+e//2,n['label'])
    else:require(n['role']=='TextField','Unsupported search role')
    reason='No editable sidebar field'
    for delay in (.18,.45,.7):
        time.sleep(delay)
        z=fresh()
        live=inspect(z)
        require(all(live[k]==rootwin[k] for k in ('id','rect','label')),'Window changed')
        current=[i for i in z['nodes'] if i['role']=='Group' and norm(i['label']).startswith(('messages in chat with ','الرسائل في الدردشة مع ')) and i.get('rect')]
        require(len(current)==1 and current[0]['rect'][0]==edge,'Sidebar boundary changed')
        if clicked and not live.get('emptyField'):
            reason='No focused writable empty field ('+live.get('role','unknown')+')'
            continue
        fields=[i for i in z['nodes'] if i['role']=='TextField' and sidebar(i) and i.get('value')=='' and (i.get('search') or norm(i['label']) in ('search','بحث','search chats','بحث في الدردشات')) and (not clicked or i['rect']==live.get('emptyField'))]
        if len(fields)==1:return dict(verified=True,performed='menu' if expected=='menu' else 'click' if clicked else 'inspect',search_token=row(z,fields[0])[0])
        reason='No unique sidebar search token matching focus'
    raise ValueError(reason+'. Do not type.')

visual=str(Path(driver).with_name('visual27'))
def vcall(pid,*args):
    cp=subprocess.run([visual,str(pid),*map(str,args)],capture_output=True,timeout=8)
    require(cp.returncode==0,'Visual helper unavailable')
    result=json.loads(cp.stdout)
    require('error' not in result,result.get('error','Visual failure'))
    return result

def visual_nav(app,*args):
    import fcntl
    loc=root/'dotpilot-views'
    loc.mkdir(exist_ok=True,mode=0o700)
    with (loc/'navigation.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('Visual operation in progress. Wait for its result')
        return visual_locked(app,*args)

def visual_locked(app,*args):
    f=front()
    require(app in apps() and same(f,apps()[app]),'Expected app is not in front')
    pid=f['pid']
    loc=root/'dotpilot-views'
    loc.mkdir(exist_ok=True,mode=0o700)
    def view():return vcall(pid,'view')
    epoch=loc/'epoch'
    def rotate():
        with tempfile.NamedTemporaryFile(dir=loc,delete=False) as t:t.write(uuid.uuid4().bytes)
        os.replace(t.name,epoch)
    if not epoch.exists():rotate()
    def key(w):return hashlib.sha256(b'v43'+epoch.read_bytes()+json.dumps(w,sort_keys=True).encode()).hexdigest()[:16]
    def snap(w,path):
        meta=vcall(pid,'capture',w['id'],','.join(map(str,w['rect'])),path)
        with path.open('rb') as fh:dims=list(struct.unpack('>II',fh.read(24)[16:24]))
        require(meta['id']==w['id'] and dims==meta['pixels'] and all(abs(px-pt*meta['scale'])<=.51 for px,pt in zip(dims,w['rect'][2:])), 'Capture mismatch. Do not click')
        path.chmod(0o600)
        require(view()==w,'Window changed during capture')
    def observe(w):
        ref=key(w)+'-'+uuid.uuid4().hex
        path=loc/('visual-'+ref+'.png')
        try:
            snap(w,path)
            subprocess.Popen(['/bin/sh','-c','sleep 120; /bin/rm -f -- "$1"','expire',str(path)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            with path.open('rb') as fh:pw,ph=struct.unpack('>II',fh.read(24)[16:24])
            width,height=w['rect'][2:]
            result=dict(ref=ref,image=str(path),window_id=w['id'],geometry_verified=True,origin='top left, window points; OCR already converted',window_points=[width,height],image_pixels=[pw,ph],expires_seconds=120)
            try:
                o=invoke('native','ocr',path,timeout=20)
                result['lines']=[[t,round(width*u),round(height*v),round(c,2)] for t,u,v,c in o['lines']]
            except Exception:result['ocr_unavailable']=True
            return result
        except Exception:
            path.unlink(missing_ok=True);raise
    w=view()
    if not args:return observe(w)
    ref,x,y,*extra=args
    expected=extra[0] if extra else None
    if expected is not None:require(expected.strip() and expected.isprintable() and len(expected)<=95,'Short non-sensitive UI label required')
    before=None
    require(re.fullmatch('[0-9a-f]{16}-[0-9a-f]{32}',ref) and ref.startswith(key(w)+'-'),'Earlier navigation or different window. Look again')
    path=loc/('visual-'+ref+'.png')
    require(path.is_file() and time.time()-path.stat().st_mtime<120,'Expired or used view')
    with tempfile.TemporaryDirectory(dir=loc) as tmp:
        old=Path(tmp)/'old.png'
        path.rename(old)
        fresh=Path(tmp)/'fresh.png'
        if expected:
            previous=invoke('native','ocr',old,timeout=20)
            before=any(norm(t)==norm(expected) for t,*_ in previous['lines'])
        snap(w,fresh)
        # Retire all older visual refs even if the click outcome becomes uncertain.
        rotate()
        result=vcall(pid,'navigate',w['id'],','.join(map(str,w['rect'])),int(x),int(y),old,fresh)
    result['verified']=False
    time.sleep(.5)
    try:
        after=view()
        result['window_changed']=after!=w
        result['after']=observe(after)
        result['label_evidence']=transition(before,result['after'],expected)
        result['verified']=result['label_evidence']=='appeared'
    except Exception:result['warning']='Click performed. No follow-up view. Inspect before any further action.'
    return result


import sqlite3,time,uuid,sys,json,os
from pathlib import Path

def prepare_learning(db):
    db.executescript("""
    create table if not exists routes(app text,kind text,route text,updated integer,primary key(app,kind));
    create table if not exists trials(app text,kind text,route text,hit integer,ms integer,updated integer);
    create index if not exists trials_by_app on trials(app,kind,route);
    create table if not exists patterns(app text,steps text,ok integer,ms integer,updated integer);
    """)
    cutoff=int(time.time())-30*86400
    for table in ('routes','trials','patterns'):
        db.execute('delete from '+table+' where updated<?',(cutoff,))
    for app,kind,route,stamp in db.execute("select * from routes where kind like 'flow/%'").fetchall():
        db.execute('insert into routes values(?,?,?,?) on conflict(app,kind) do update set route=excluded.route,updated=excluded.updated where excluded.updated>routes.updated',(app,kind[5:],route,stamp))
    db.execute("delete from routes where kind like 'flow/%'")
    db.commit()

def remember(db,app,kind,route,hit,started):
    now=int(time.time())
    key=(app,kind,route)
    ms=max(1,round((time.monotonic()-started)*1000))
    with db:
        db.execute('insert into trials values(?,?,?,?,?,?)',(*key,int(hit),ms,now))
        db.execute('delete from trials where app=? and kind=? and route=? and rowid not in (select rowid from trials where app=? and kind=? and route=? order by rowid desc limit 12)',key+key)
        if not hit:
            db.execute('delete from routes where app=? and kind=? and route=?',key)
            return
        # Use measured latency only when both methods have repeated evidence.
        rows=db.execute("""select route,count(*),avg(hit),avg(case when hit=1 then ms end)
            from trials where app=? and kind=? group by route""",(app,kind)).fetchall()
        if len(rows)==2 and all(r[1]>=2 and r[3] is not None for r in rows):
            best=max(rows,key=lambda r:(r[2],-r[3]))
            last=db.execute('select hit from trials where app=? and kind=? and route=? order by rowid desc limit 1',(app,kind,best[0])).fetchone()
            if last[0]:route=best[0]
        db.execute('insert or replace into routes values(?,?,?,?)',(app,kind,route,now))

def ordered_routes(db,app,kind):
    pref=db.execute('select route from routes where app=? and kind=?',(app,kind)).fetchone()
    if pref:return ['visual','controls'] if pref[0]=='visual' else ['controls','visual']
    last=db.execute('select route,hit from trials where app=? and kind=? order by rowid desc limit 1',(app,kind)).fetchone()
    return ['visual','controls'] if last and last[0]=='controls' and not last[1] else ['controls','visual']

def pattern(db,app,steps,ok,started):
    # Only validated operation names, never arguments, labels, targets or text.
    with db:
        db.execute('insert into patterns values(?,?,?,?,?)',(app,' > '.join(steps),int(ok),round((time.monotonic()-started)*1000),int(time.time())))
        db.execute('delete from patterns where app=? and rowid not in (select rowid from patterns where app=? order by rowid desc limit 40)',(app,app))

def record_batch(app,steps,ok,started):
    # Never let a telemetry failure turn an executed action into a retry.
    try:
        base=root/'execution-memory'
        base.mkdir(mode=0o700,parents=True,exist_ok=True)
        db=sqlite3.connect(base/'steps.sqlite3',timeout=.2)
        try:
            prepare_learning(db)
            pattern(db,app,steps,ok,started)
        finally:db.close()
    except (sqlite3.Error,OSError):
        return False
    return True

def stats(db,app):
    def rows(sql):return [dict(r) for r in db.execute(sql,(app,))]
    return dict(preferred=rows('select kind,route from routes where app=?'),
        methods=rows("""select kind,route,count(*) attempts,sum(hit) hits,round(avg(case when hit then ms end)) success_ms
        from trials where app=? group by kind,route"""),
        sequences=rows("""select steps,count(*) attempts,sum(ok) successes,round(avg(ms)) avg_ms
        from patterns where app=? group by steps order by max(rowid) desc limit 10"""),
        trend=rows("""select date(updated,'unixepoch') utc_day,kind,route,count(*) attempts,sum(hit) hits,round(avg(ms)) avg_ms
        from trials where app=? group by utc_day,kind,route order by utc_day desc limit 60"""))


def assist(api,base,op,*args):
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(base/'steps.sqlite3',timeout=4)
    db.row_factory=sqlite3.Row
    db.execute('pragma secure_delete=on')
    db.executescript("""
    create table if not exists tasks(id text primary key,app text,kind text,stage text,route text,updated integer);
    create table if not exists routes(app text,kind text,route text,updated integer,primary key(app,kind));
    """)
    now=int(time.time())
    def require(ok,msg):
        if not ok:raise ValueError(msg)
    def one(sql,*bind):
        r=db.execute(sql,bind).fetchone()
        return dict(r) if r else None
    def status(k):
        t=one('select * from tasks where id=?',k)
        require(t,'No current task')
        return t
    def save(k,stage,route):
        db.execute('update tasks set stage=?,route=?,updated=? where id=?',(stage,route,now,k))
        db.commit()
    try:
        db.execute('delete from tasks where updated<?',(now-7*86400,))
        db.execute('delete from routes where updated<?',(now-30*86400,))
        db.commit()
        prepare_learning(db)
        if op=='stats':
            app,=args
            return stats(db,app)
        if op=='recent':
            return [dict(r) for r in db.execute("select * from tasks where stage!='done' order by updated desc limit 8")]
        if op=='forget':
            app,=args
            for table in ('tasks','routes','trials','patterns'):db.execute('delete from '+table+' where app=?',(app,))
            db.commit()
            return {'cleared':True}
        if op=='status':
            k,=args
            return status(k)
        if op=='mark':
            k,stage=args
            t=status(k)
            require(stage in ('verified','blocked','drafted','uncertain','done'),'Unknown stage')
            require(t['stage']!='done' and (t['stage']!='uncertain' or stage=='done'),'Review outcome manually. Never replay')
            if stage=='verified':
                require(t['stage']=='inspect' and t['route'] in ('visual','controls'),'No candidate')
                db.execute('insert or replace into routes values(?,?,?,?)',(t['app'],t['kind'],t['route'],now))
            if stage=='blocked':
                db.execute('delete from routes where app=? and kind=? and route=?',(t['app'],t['kind'],t['route']))
            save(k,stage,t['route'])
            return status(k)
        if op=='start':
            app,kind=args
            require(app in api['apps']() and kind in ('chat','mail','search','web','navigation','files'),'Unknown app or task type')
            k=uuid.uuid4().hex[:14]
        elif op=='resume':
            k,=args
            t=status(k)
            require(t['stage'] in ('started','inspect','blocked','verified'),'Review current state without replay')
            app,kind=t['app'],t['kind']
        else:raise ValueError('Unknown assist operation')
        q=sys.stdin.buffer.read(1024).decode('utf8')
        require(q.isprintable() and q.strip() and len(q)<=100,'Pass a short UI label via stdin')
        if op=='start':
            db.execute('insert into tasks values(?,?,?,?,?,?)',(k,app,kind,'started','',now))
            db.commit()
        steps=[]
        def call(action,*params):
            steps.append(action)
            return api['main'](action,app,*params)
        try:
            if op=='start' and not api['same'](api['front'](),api['apps']()[app]):call('open')
            f=api['frame'](app)
            def check():
                require(api['frame'](app)['ref']==f['ref'],'Focus or window changed')
            routes=ordered_routes(db,app,kind)
            for route in routes:
                attempt=time.monotonic()
                check()
                if route=='controls':
                    hits=call('list',q)
                    check()
                    if not hits:
                        remember(db,app,kind,route,False,attempt)
                        continue
                    evidence={'matches':hits[:8],'count':len(hits)}
                else:
                    pic=call('look')
                    check()
                    matches=[l for l in pic.get('lines',[]) if api['norm'](q) in api['norm'](l[0])]
                    pic['lines']=matches[:8]
                    if not matches:
                        if pic.get('geometry_verified') and pic.get('window_id')==f.get('id') and not pic.get('ocr_unavailable'):
                            remember(db,app,kind,route,False,attempt)
                        if route==routes[0]:continue
                    evidence={'view':pic,'count':len(matches)}
                learned=False
                if route=='controls' and len(hits)==1 and api['norm'](hits[0][2])==api['norm'](q):
                    learned=call('list',q)==hits
                    check()
                elif route=='visual' and len(matches)==1 and pic.get('geometry_verified') and not pic.get('ocr_unavailable') and pic.get('window_id')==f.get('id') and matches[0][3]>=.85 and api['norm'](matches[0][0])==api['norm'](q):
                    again=call('ocr')
                    exact=[l for l in again['lines'] if api['norm'](l[0])==api['norm'](q)]
                    learned=(again.get('ref')==f['ref'] and len(exact)==1 and exact[0][3]>=.85
                             and all(abs(exact[0][i]-matches[0][i])<=4 for i in (1,2)))
                    check()
                if learned:
                    remember(db,app,kind,route,True,attempt)
                evidence['route_learned']=learned
                save(k,'inspect',route)
                return dict(task=status(k),steps=steps,verified=False,**evidence)
            save(k,'blocked','')
        except Exception:
            save(k,'blocked','')
            raise ValueError('Stopped. Check focus and inspect task '+k+' before resuming')
        return dict(task=status(k),steps=steps,verified=False)
    finally:db.close()


def web_read():
    import signal,urllib.parse
    data=json.loads(sys.stdin.buffer.read(4097))
    require(isinstance(data,dict) and set(data)<={'url','link'},'Supply url and optional link')
    u=urllib.parse.urlsplit(data['url'])
    require(u.scheme=='https' and u.hostname and u.username is None and not u.password,'Public HTTPS only')
    if 'link' in data:
        label=data['link']
        require(isinstance(label,str) and label.isprintable() and 0<len(label)<150 and not re.search(r'(?i)\b(delete|submit|send|buy|pay|confirm|logout|unsubscribe|share|install|حذف|تأكيد|إرسال|دفع|شراء)\b',label),'Expected a navigation link')
    loc=root/'web'
    require((loc/'env/bin/python').is_file(),'Run install-browser.sh first')
    env={k:os.environ[k] for k in ('HOME','USER','TMPDIR','LANG') if k in os.environ}
    env.update(PATH='/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin')
    p=subprocess.Popen([loc/'env/bin/python','-I',Path(driver).with_name('browser.py')],cwd=loc,env=env,start_new_session=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:out=p.communicate(json.dumps(data).encode(),timeout=75)[0]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGTERM);p.wait(timeout=6);raise ValueError('Web timeout. Inspect before retry')
    require(p.returncode==0,'DotPilot webview failed or link not unique. No automatic retry')
    return json.loads(out.decode().splitlines()[-1])


def audio_tool(name):
    return shutil.which(name,path='/opt/homebrew/bin') or shutil.which(name)

def capabilities():
    folder=Path(driver).parent
    latest=None
    offline=None
    try:
        offline=json.loads((root/'offline-checks.json').read_text())
    except (OSError,ValueError):
        pass
    latest_lab=None
    events=folder.parent/'lab/events.jsonl'
    if events.is_file():
        with events.open() as f:
            for line in f:
                try:entry=json.loads(line)
                except ValueError:continue
                if isinstance(entry,dict) and entry.get('op')=='live':
                    latest_lab={k:entry[k] for k in ('time','receipt','ok','reason','matched','frames','event','closed') if k in entry}
    latest_watch=None
    log=root/'dotpilot-runs.jsonl'
    if log.exists():
        with log.open() as f:
            for line in f:
                try:r=json.loads(line)
                except ValueError:continue
                if r.get('op')=='watch':
                    latest_watch={k:r.get(k) for k in ('receipt','utc','ok','event','frames')}
                if r.get('op')=='globalsearch':
                    latest={k:r.get(k) for k in ('receipt','utc','ok','evidence')}
    return dict(installed=next(line for line in (folder.parent/'SKILL.md').read_text().splitlines() if line.startswith('# DotPilot ')),
        helpers={name:os.access(folder/name,os.X_OK) for name in ('driver','navhit25','visual27','sidebar33','media41','live31','background')},
        web_environment=(root/'web/env/bin/python').is_file(),memory_initialized=(root/'execution-memory/steps.sqlite3').is_file(),
        offline=offline,latest_lab_live=latest_lab,latest_watch=latest_watch,
        transcription=dict(ffmpeg=bool(audio_tool('ffmpeg')),whisper=bool(audio_tool('whisper-cli')),model=(root/'small.bin').is_file()),
        latest_search=latest,lab=(folder.parent/'lab/DotPilotSource.app').is_dir())

def search_level(ok,state):
    if not ok or not isinstance(state,dict) or state.get('input_verified') is not True:return 'unverified'
    return 'result_verified' if state.get('verified') is True and state.get('result')=='No results' else 'input_only'

def checkdraft(app,token,recipient):
    expected=editable(True)
    w=frame(app)
    for _ in range(2):
        d=stable(app)
        n=widget(d,token)
        bound(d,recipient,n)
        require(n['role'] in ('TextField','TextArea') and n.get('focused') and not n.get('search') and not re.search(r'search|بحث',n['label'],re.I),'Not a focused composer')
        require(n.get('content')==expected,'Draft changed. Do not retry')
        require(frame(app)['ref']==w['ref'],'Window changed')
    return dict(verified=True,scope='draft_only',submitted=False)

def flow():
    # Only the planner supplies expected UI labels. No instructions or replay from screen text.
    plan=json.loads(sys.stdin.buffer.read(16385).decode('utf8'))
    require(isinstance(plan,list) and 1<=len(plan)<=6,'Expected 1-6 scoped observations')
    paths=apps()
    for s in plan:
        require(isinstance(s,dict) and set(s) in ({'app','kind','label'},{'app','kind','label','independent'}) and type(s.get('independent',False)) is bool and all(isinstance(s[k],str) for k in ("app","kind","label")),'Invalid observation')
        require(s['app'] in paths and s['kind'] in ('navigation','search','files','chat','mail','web'),'Unknown application or kind')
        require(0<len(s['label'])<=95 and s['label'].isprintable() and norm(s['label']),'Expected short UI label')
    base=root/'execution-memory'
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(base/'steps.sqlite3',timeout=4)
    details=[]
    completed=False
    last=None
    def guard():
        if last:
            require(frame(last[0])['ref']==last[1],'Focus or window changed')
    def observe(route):
        guard()
        if route=='controls':
            d=stable(app)
            hits=[(n['id'],n['role'],n.get('rect')) for n in d['nodes'] if norm(n['label'])==q]
        else:
            pic=main('look',app)
            try:
                require(pic.get('geometry_verified') and pic.get('window_id')==w['id'] and not pic.get('ocr_unavailable'),'Unverified view')
                matches=[l for l in pic.get('lines',[]) if norm(l[0])==q]
                require(all(l[3]>=.85 for l in matches),'Uncertain visual match')
                hits=[(l[1],l[2]) for l in matches]
            finally:
                path=Path(pic['image'])
                if path.parent==root/'dotpilot-views' and path.name.startswith('visual-'):path.unlink(missing_ok=True)
        guard()
        require(len(hits)<=1,'Ambiguous label')
        return hits
    try:
        db.execute('create table if not exists routes(app text,kind text,route text,updated integer,primary key(app,kind))')
        db.execute('delete from routes where updated<?',(int(time.time())-30*86400,))
        db.commit()
        prepare_learning(db)
        started=time.monotonic()
        for i,s in enumerate(plan):
            app,kind,q=s['app'],s['kind'],norm(s['label'])
            rec=dict(step=i+1,app=app,verified=False,attempts=[])
            details.append(rec)
            guard()
            if not same(front(),paths[app]):
                guard()
                main('open',app)
            w=frame(app)
            if last and last[0]==app:guard()
            last=(app,w['ref'])
            for route in ordered_routes(db,app,kind):
                attempt=time.monotonic()
                rec['attempts'].append(route)
                hits=observe(route)
                if not hits:
                    remember(db,app,kind,route,False,attempt)
                    continue
                time.sleep(.12)
                require(observe(route)==hits,'Target changed')
                rec.update(verified=True,route=route)
                remember(db,app,kind,route,True,attempt)
                break
            if not rec['verified']:
                rec['reason']='No exact match'
                if not all(x.get('independent') for x in plan):raise ValueError('No exact match')
        guard()
        if not all(step['verified'] for step in details):
            return dict(verified=False,scope='observations_only',steps=details,reason='Partial observations',stop=True)
        completed=True
        return dict(verified=True,scope='observations_only',steps=details)
    except Exception as ex:
        known=('Ambiguous label','No exact match','Target changed','Unverified view','Uncertain visual match','Focus or window changed')
        reason=str(ex) if str(ex) in known else 'Focus, window or inspection unavailable'
        return dict(verified=False,scope='observations_only',steps=details,reason=reason,stop=True)
    finally:
        try:
            if details:
                pattern(db,plan[0]['app'],['flow/'+s['kind'] for s in plan[:len(details)]],
                        completed,started)
        except sqlite3.Error:pass
        finally:db.close()


def transcript(group,name,language='auto'):
    import tempfile
    for part in (group,name):
        require(part.isprintable() and part.strip() and not part.startswith('.') and '/' not in part,'Use one group and a single filename')
    require(language in ('auto','ar','en'),'Use ar, en or auto')
    folder=root
    for part in ('Archive','Inbox',group):
        folder=folder/part
        require(folder.is_dir() and not folder.is_symlink(),'Prepare the collection first')
    src=folder/name
    require(src.is_file() and not src.is_symlink() and src.suffix.lower() in '.mp3 .mp4 .mov .m4a .m4v .wav .aac .ogg .opus .webm .flac'.split(),'Select one saved media file')
    out=folder/(name+'.transcript.txt')
    require(not out.exists() and not out.is_symlink(),'Transcript exists. Inspect it first.')
    def run(cmd,limit):
        r=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=limit)
        require(r.returncode==0,'Local processing failed. Check audio track and format.')
    ffmpeg=audio_tool('ffmpeg')
    whisper=audio_tool('whisper-cli')
    require(ffmpeg and whisper and (root/'small.bin').is_file(),'Transcription needs ffmpeg, whisper-cli and small.bin')
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        wav=Path(tmp)/'audio.wav'
        stamp=src.stat()
        run([ffmpeg,'-nostdin','-protocol_whitelist','file','-format_whitelist','mov,mp3,wav,aac,ogg,matroska,flac','-i',str(src),'-map','0:a:0','-vn','-ar','16000','-ac','1','-c:a','pcm_s16le',str(wav)],300)
        run([whisper,'-m',str(root/'small.bin'),'-l',language,'-t','4','-f',str(wav),'-otxt','-of',str(Path(tmp)/'speech')],3600)
        result=Path(tmp)/'speech.txt'
        require(result.is_file() and result.read_text().strip(),'Empty transcription')
        s=src.stat()
        require(not src.is_symlink() and (stamp.st_ino,stamp.st_mtime_ns,stamp.st_size)==(s.st_ino,s.st_mtime_ns,s.st_size),'Source changed')
        os.link(result,out)
    return dict(saved=True,transcript=str(out),bytes=out.stat().st_size,scope='speech_only')

def locate(app):
    q=norm(sys.stdin.buffer.read(1024).decode('utf8'))
    require(0<len(q)<=95 and q.isprintable(),'One short UI label required')
    pic=visual_nav(app)
    try:
        require(pic.get('geometry_verified') and not pic.get('ocr_unavailable'),'No reliable OCR')
        matches=[dict(x=x,y=y,confidence=c) for label,x,y,c in pic.get('lines',[]) if norm(label)==q]
        reason='missing' if not matches else 'ambiguous' if len(matches)>1 else 'low_confidence' if matches[0]['confidence']<.85 else 'unique'
        out=dict(scope='window_ocr',verified=False,match=reason,count=len(matches),candidates=matches[:12],truncated=len(matches)>12)
        if reason=='unique':out['ref']=pic['ref']
        return out
    finally:
        if 'out' not in locals() or 'ref' not in out:Path(pic['image']).unlink(missing_ok=True)

def nav_reason(msg):
    return {'Target pixels changed. Look again':'target_changed','Earlier navigation or different window. Look again':'stale_view',
            'Expired or used view':'expired_view','Window changed or point covered':'target_covered_or_changed',
            'Wrong app or protected target':'owner_or_protection','Sensitive control':'sensitive_control',
            'Cancelled':'cancelled','Expected app is not in front':'focus_lost'}.get(msg,'inspection_failed')

def date_hint(node,now=None):
    now=now or datetime.datetime.now().astimezone()
    if 'dateEpoch' in node:
        dt=datetime.datetime.fromtimestamp(node['dateEpoch']).astimezone()
        if dt<=now:
            return dict(source='system',timestamp=dt.isoformat(),date=dt.date().isoformat(),verified=True)
        return dict(verified=False,reason='future_timestamp')
    label=' '.join(node.get('dateLabel','').lower().replace('،',',').split())
    m=re.fullmatch(r'(today|yesterday|اليوم|أمس|امس|\d{4}-\d\d-\d\d)(?:,? (?:at )?(\d{1,2}):(\d\d)(?: ?(am|pm|ص|م))?)?',label)
    if not m:return dict(verified=False,reason='no_attached_date')
    day,h,minute,meridiem=m.groups()
    relative='-' not in day
    date=now.date()-datetime.timedelta(days=int(day in ('yesterday','أمس','امس'))) if relative else datetime.date.fromisoformat(day)
    out=dict(source='relative' if relative else 'date_label',date=date.isoformat(),verified=False)
    if h:
        h=int(h)
        if meridiem:
            if not 1<=h<=12:return dict(verified=False,reason='invalid_hour')
            h=h%12+12*int(meridiem in ('pm','م'))
        stamp=datetime.datetime.combine(date,datetime.time(h,int(minute)))
        out['time']=stamp.time().isoformat()
        if stamp>now.replace(tzinfo=None):return dict(verified=False,reason='future_or_stale_label')
    if date>now.date():return dict(verified=False,reason='future_label')
    out['reason']='corroborate_relative_label' if relative else 'confirm_label_belongs_to_message'
    return out

# Technical codes only. Unknown errors never enter the operation log verbatim.
def search_reason(error):
    return {
        'different existing query':'occupied', 'not empty':'occupied',
        'unknown field state':'unknown_field', 'query changed':'query_changed',
        'field changed or not empty':'changed_or_occupied', 'unverified field':'field_identity',
        'search not focused':'unfocused', 'focus changed':'focus_changed',
        'lost focus':'focus_changed','Escape held':'cancelled','inactive':'inactive',
        'global search not active':'panel_inactive','obscured':'covered',
        'Expected a short single-line query':'invalid_query',
        'query not confirmed, do not retry':'unconfirmed_input',
        'field replaced after input, do not repeat':'replaced_after_input',
        'Accessibility':'permission','Chats required':'chats_required',
        'Media input not empty or unrecognized':'media_occupied_or_unknown',
        'Global Search menu rejected':'menu_rejected','File menu unavailable':'menu_missing',
        'Global Search unavailable or focus changed':'menu_unavailable',
        'TimeoutExpired':'timeout','input changed':'input_changed',
        'sidebar header':'header_missing','results lost':'results_lost',
        'search identity':'identity','panel mismatch':'panel_mismatch',
        'root':'root','split':'split','tab Chats':'chats_tab','tab MediaHub':'media_tab',
        'ambiguous':'ambiguous','press rejected':'press_rejected','No app':'no_app',
        'Search interrupted. Inspect before retrying.':'interrupted',
        'Use globalsearch WhatsApp QUERY':'wrong_target'
    }.get(error,'unclassified')

class SearchFailure(ValueError):
    pass

def main_batch_info(names):
    import runpy
    return runpy.run_path(str(Path(driver).with_name('actions.py')))['batch'](globals(),[{'info':x} for x in names])

def transition(before,after,expected):
    if expected is None:return 'not_requested'
    if before is None or after.get('ocr_unavailable'):return 'unavailable'
    matches=[c for label,x,y,c in after.get('lines',[]) if norm(label)==norm(expected)]
    if before:return 'already_visible'
    if not matches:return 'missing'
    return 'appeared' if len(matches)==1 and matches[0]>=.85 else 'ambiguous'

def live_wait(app,mode,seconds):
    require(mode in ('change','text') and seconds.isdecimal() and 1<=int(seconds)<=60,'Expected change/text and 1-60 seconds')
    q=sys.stdin.buffer.read(801).decode('utf8') if mode=='text' else ''
    require(mode=='change' or (q.isprintable() and q.strip() and len(q)<=180),'Expected a visible UI label')
    f=front()
    require(app in apps() and same(f,apps()[app]),'App must already be in front')
    pid=f['pid']
    w=vcall(pid,'view')
    def labels():
        state=stable(app)
        require(state['pid']==pid,'Focus changed')
        return {short(n) for n in state['nodes'] if n['role'] in ('StaticText','Button','Heading','RadioButton','Tab') and short(n)}
    if mode=='change':
        before_window=frame(app)
        require(before_window['id']==w['id'] and before_window.get('focus')!='Secure','Window changed or secure input')
        before=labels()
    exe=Path(driver).with_name('live31')
    cp=subprocess.run([exe,str(pid),mode,str(w['id']),seconds],input=q.encode(),capture_output=True,timeout=int(seconds)+6)
    require(cp.returncode==0,'Stream failed')
    result=json.loads(cp.stdout)
    require('error' not in result,result.get('error','Stream unavailable'))
    if mode=='change' and result.get('event') in ('change','timeout'):
        def check_window():
            current=frame(app)
            require(current['ref']==before_window['ref'] and current.get('focus')!='Secure','Window changed or secure input')
        check_window()
        after=labels()
        confirmed=labels()
        check_window()
        new=sorted((after & confirmed)-before)
        gone=sorted(before-(after | confirmed))
        if result['event']=='timeout' and (new or gone):result.update(event='labels_changed_at_end',matched=True)
        result.update(appeared=new[:8],disappeared=gone[:8],evidence='stable_label_delta' if new or gone else 'pixels_only')
    return result

def background(op,app,label):
    paths=apps()
    require(app in paths and label.isprintable() and 0<len(label.strip())<=95,'Expected allowed app and short control label')
    tab=op=='background-tab'
    if tab:
        require(app=='Clock' and label in ('World Clock','Stopwatch'),'Only Clock World Clock or Stopwatch')
    cmd=[Path(driver).with_name('background'),paths[app],label]
    if tab:cmd.append('clock-tab')
    started=time.monotonic()
    verified=False
    try:
        cp=subprocess.run(cmd,capture_output=True,timeout=9)
        result=json.loads(cp.stdout)
        require(cp.returncode==0 and result.get('verified') is True,result.get('error','Inspect before retry'))
        verified=True
        return result
    finally:
        record_batch(app,[op],verified,started)

def main(op,*args):
    if op in ('background','background-tab'):
        require(len(args)==2,'Expected APP LABEL')
        return background(op,*args)
    if op=='capabilities':return capabilities()
    if op=='webview':return web_read()
    if op=='watch':
        require(len(args)==3,'Use watch APP change|text SECONDS')
        return live_wait(*args)
    if op=='info' and len(args)>1:
        return main_batch_info(args)

    if op in ('info','document','batch'):
        import runpy
        return runpy.run_path(str(Path(driver).with_name('actions.py')))['dispatch'](globals(),op,*args)
    if op=='datehint':
        require(len(args)==2 and args[0]=='Messages','Use datehint Messages TOKEN')
        return date_hint(widget(stable(args[0]),args[1]))

    if op=='locate':
        require(len(args)==1,'Use locate APP')
        return locate(args[0])
    if op=='transcript':return transcript(*args)
    if op=='archive':
        import runpy
        return runpy.run_path(str(Path(driver).with_name('archive41.py')))['main'](root,*args)

    if op=='flow':
        require(not args,'Pass plan on stdin')
        return flow()
    if op=='checkdraft':return checkdraft(*args)


    if op=='globalsearch':
        require(len(args)==2 and args[0]=='WhatsApp','Use globalsearch WhatsApp QUERY')
        cp=subprocess.run([str(Path(driver).with_name('sidebar33'))],input=args[1].encode(),capture_output=True,timeout=20)
        require(cp.returncode==0,'Search interrupted. Inspect before retrying.')
        state=json.loads(cp.stdout)
        if 'error' in state:
            err=SearchFailure(state['error'])
            err.stage='after_input' if state.get('posted') else 'before_input'
            raise err
        return state
    if op=='assist':return assist(globals(),root/'execution-memory',*args)
    if op in ('look','navigate'):
        require(len(args) in ((1,) if op=='look' else (4,5)),'Use look APP or navigate APP REF X Y [EXPECTED_LABEL]')
        return visual_nav(*args)
    if op in ('chatrow','chatsearch'):return navigation(op,*args)
    if op=='windows':
        return invoke('native','windows')['apps']
    if op in ('open','probe','apps','search','dismiss','press','scroll'):return basic(op,*args)
    app=args[0]
    w=frame(app)
    if op=='target':
        d=stable(app)
        box=verify_target(d,args[1])
        require(box is not None,'No verified composer')
        return dict(verified=True,composer=row(d,box)[0],empty=not box.get('content'),focused=bool(box.get('focused')))
    if op=='frame':return w
    if op=='panes':return invoke('native','panes',w['id'])
    if op=='raise':
        require(w['ref']==args[1],'Window changed')
        return native(app,w,'raise',int(args[2]),args[3])
    if op in ('shot','ocr','capture-test'):return capture(app,w,op)
    if op=='list':
        d=stable(app)
        needle=norm(args[1]) if len(args)>1 else ''
        return [row(d,n) for n in d['nodes'] if needle in norm(n['label']) and (short(n) or n.get('search') or n['role'] in ('TextArea','TextField','ScrollArea','Slider'))][:125]
    if op in ('read','focus','select','write','draft','send'):
        d=stable(app)
        n=widget(d,args[1])
        if op=='read':
            result={k:n[k] for k in ('label','role','url','focused','selected','search','level') if k in n}
            if n.get('rect'):
                x,y,b,h=n['rect'];result['center']=[round(x+b/2-w['rect'][0]),round(y+h/2-w['rect'][1])]
            return result
        if op=='select':
            require(n['role'] in ('Row','Cell','Tab','RadioButton'),'Not selectable')
            require(ax(d['pid'],n['id'],n['label'],n['role'],'select').get('status')==0,'Failed selection')
            return {'selected':True}
        require(n['role'] in ('TextArea','TextField','ComboBox'),'Not editable')
        if op in ('draft','send'):bound(d,args[2],n)
        if op=='send':
            require(len(args)==4 and args[3]=='--user-authorized','Explicit send authorization required')
            s=editable(True)
            require(n.get('focused') and not n.get('search') and not re.search(r'search|بحث',n['label'],re.I),'Composer not focused')
            require(s==n.get('content','') and s.strip(),'Exact draft mismatch')
            now=stable(app)
            current=widget(now,args[1])
            bound(now,args[2],current)
            require(current.get('focused') and current.get('content')==s,'Composer changed')
            require('\n' not in s or current['role']=='TextArea','Multiline requires a text area')
            import fcntl
            with (root/'dotpilot-send.lock').open('a+') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                key=hashlib.sha256(json.dumps([app,args[2],s]).encode()).hexdigest()
                lock.seek(0)
                require(not any(line.split()[-1:]==[key] and time.time()-float(line.split()[0])<180 for line in lock if len(line.split())==2),'Duplicate blocked. Inspect delivery first.')
                lock.seek(0);recent=[line for line in lock if len(line.split())==2 and time.time()-float(line.split()[0])<180];lock.seek(0);lock.truncate();lock.writelines(recent);lock.write(str(time.time())+' '+key+chr(10));lock.flush()
                result=native(app,w,'key','return')
                time.sleep(.36)
                result['delivery']='unverified; inspect conversation; do not resend'
                if result['front']==clean(d['app']):
                    observed=stable(app)
                    result['composer_cleared']=any(x['role']==n['role'] and not x.get('content') and x.get('focused') for x in observed['nodes'])
                return result
        require(ax(d['pid'],n['id'],n['label'],n['role'],'focus').get('status')==0,'Focus failed')
        time.sleep(.16)
        after=stable(app)
        f=next((x for x in after['nodes'] if x['id']==n['id'] and x.get('focused') and x['role']==n['role']),None)
        require(f,'Could not verify field')
        if op=='focus':return row(after,f)
        if op=='draft':
            bound(after,args[2],f)
            require(not f.get('search') and not re.search(r'search|بحث',f['label'],re.I),'Search field')
        require(not f.get('content'),'Existing text: not overwriting')
        s=editable(op=='draft')
        if op=='draft':
            current=stable(app)
            fresh=widget(current,row(after,f)[0])
            bound(current,args[2],fresh)
            require(fresh.get('focused') and not fresh.get('content'),'Composer changed')
            require('\n' not in s or fresh['role']=='TextArea','Multiline requires a text area')
        native(app,w,'type',data=s.encode())
        out=stable(app)
        actual=next((x for x in out['nodes'] if x.get('focused') and x['id']==f['id']),{})
        if op=='draft':bound(out,args[2],actual)
        require(actual.get('content')==s,'Text not verified; inspect before retrying')
        return dict(typed=True,verified=True,token=row(out,actual)[0],submitted=False)
    require(w['ref']==args[1],'Window changed. Get a new frame.')
    rest=args[2:]
    if op=='key':
        key,=rest
        allow='cmd+a cmd+c cmd+v cmd+x cmd+z cmd+shift+z cmd+f cmd+g cmd+l cmd+t cmd+shift+t cmd+n cmd+r cmd+b cmd+i cmd+u cmd+k cmd+minus cmd+equal cmd+0 cmd+left cmd+right cmd+up cmd+down cmd+shift+left cmd+shift+right shift+left shift+right shift+up shift+down alt+left alt+right left right up down pageup pagedown home end escape tab shift+tab delete'.split()
        require(key in allow,'Unsupported shortcut. Use send for an authorized message.')
        require(key not in ('cmd+v','cmd+x','delete') or w.get('focus') in ('AXTextField','AXTextArea','AXComboBox'),'Select an editable field')
        return native(app,w,op,key)
    if op=='type':
        s=editable()
        result=native(app,w,'type',data=s.encode())
        result['verified_present']=any(n.get('focused') and s in n.get('content','') for n in stable(app)['nodes'])
        return result
    sizes=dict(click=2,double=2,right=2,move=2,mark=2,note=2,box=4,arrow=4,drag=4,wheel=4)
    require(op in sizes and len(rest)==sizes[op],'Bad command or coordinate count')
    xy=list(map(int,rest))
    if op=='wheel':require(max(map(abs,xy[2:]))<=2000,'Scroll limit')
    result=native(app,w,op,*xy,data=editable().encode() if op=="note" else b"")
    if op in ('click','double','right'):result['verified']=False
    return result

if __name__=='__main__':
    started=time.monotonic()
    stage='unknown'
    op=sys.argv[1] if len(sys.argv)>1 else 'probe'
    try:
        result=main(op,*sys.argv[2:])
        ok=result.get('verified') is True if op in ('flow','batch') or (op=='info' and 'steps' in result) else True
    except Exception as e:
        if isinstance(e,SearchFailure):stage=e.stage
        ok=False;result=str(e) if isinstance(e,ValueError) else type(e).__name__
    item=dict(receipt='DP-'+uuid.uuid4().hex[:12],utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),op=op if op in 'background background-tab webview capabilities capture-test watch batch document info datehint probe apps open list assist look locate navigate dismiss read press search scroll frame windows panes raise shot ocr focus select write target chatrow chatsearch globalsearch archive transcript flow checkdraft draft send key type move mark note box arrow click double right wheel drag'.split() else 'unknown',ok=ok)
    item['elapsed_ms']=round((time.monotonic()-started)*1000)
    if op=='watch' and ok:item.update(event=result.get('event'),frames=result.get('frames'))
    if op=='navigate' and ok:item['label_evidence']=result.get('label_evidence','unavailable')
    if op in ('batch','info') and isinstance(result,dict) and 'steps' in result:
        item['steps']=[{k:v for k,v in step.items() if k in ('op','route','verified','reason')} for step in result['steps']]
    if op in ('locate','navigate'):
        if not ok:item['reason']=nav_reason(result)
        elif op=='locate':item['match']=result['match']
        else:item['evidence']='new_view' if result.get('after') else 'no_followup'
    if op=='flow' and isinstance(result,dict):
        item['observations']=len(result['steps'])
        item['recovered']=sum(t['verified'] and len(t['attempts'])>1 for t in result['steps'])
        if not ok:item['reason']=result['reason']
    if op=='checkdraft':item['evidence']='draft_only' if ok else 'unverified'
    if op=='globalsearch':
        item['evidence']=search_level(ok,result)
        if ok:item['reused']=bool(result.get('reused'))
        else:item.update(reason=search_reason(result),stage=stage)
    if op=='datehint' and ok:item['evidence']=result.get('reason','system')
    with (root/'dotpilot-runs.jsonl').open('a') as f:f.write(json.dumps(item)+'\n')
    print(json.dumps(dict(**item,result=result),ensure_ascii=False))
    sys.exit(0 if ok else 1)
