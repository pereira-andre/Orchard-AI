"""Orchard Remote. HTTPS ligado a uma interface privada durante uma única sessão."""
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import queue
import re
import secrets
import socket
import ssl
import subprocess
import tempfile
import threading
import time

from orchard_language import tr

PORT=8443
NETWORKS=tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','100.64.0.0/10','127.0.0.0/8'))
CAPS=frozenset(('chat','books','agents','approve'))
ALLOWED_APPROVALS=('web_search','write_file','manage_file')
ACTIONS={'remoteStart','remoteStatus','remoteStop','remoteInfo'}


def private(address):
    ip=ipaddress.IPv4Address(address)
    if not any(ip in prefix for prefix in NETWORKS):
        raise ValueError(tr('Escolhe o IPv4 privado deste computador ou da rede privada virtual.',
                            'Choose the private IPv4 address of this computer or its virtual private network.'))
    return str(ip)


def candidates():
    result=[]
    try:
        if os.name=='nt':
            values=socket.gethostbyname_ex(socket.gethostname())[2]
        else:
            exe=next((x for x in ('/sbin/ifconfig','/usr/sbin/ifconfig','/usr/sbin/ip','/sbin/ip') if Path(x).is_file()),None)
            if not exe:return []
            body=subprocess.check_output([exe] if exe.endswith('ifconfig') else [exe,'-4','addr'],timeout=3,stderr=subprocess.DEVNULL,text=True)
            values=re.findall(r'\binet (\d+\.\d+\.\d+\.\d+)',body)
        for value in values:
            try:
                if private(value) not in result and not value.startswith('127.'):result.append(value)
            except ValueError:pass
    except (OSError,subprocess.SubprocessError):pass
    return result


def tailscale():
    paths=['/Applications/Tailscale.app/Contents/MacOS/Tailscale','/usr/bin/tailscale','/usr/local/bin/tailscale','/opt/homebrew/bin/tailscale']
    if os.name=='nt':paths=[str(Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Tailscale/tailscale.exe')]
    return next((x for x in paths if Path(x).is_file()),None)


def tls(folder,mode,address,base):
    cert=folder/'cert.pem'
    key=folder/'key.pem'
    host=address
    if mode=='tailscale':
        tool=tailscale()
        if not tool:raise ValueError(tr('Instala e liga o Tailscale nos dois dispositivos para usar esta opção.',
                                     'Install and connect Tailscale on both devices to use this option.'))
        info=json.loads(subprocess.check_output([tool,'status','--json'],stderr=subprocess.DEVNULL,timeout=5))['Self']
        host=info['DNSName'].lower().rstrip('.')
        if not re.fullmatch(r'[a-z0-9.-]+\.ts\.net',host):raise ValueError(tr('Confirma o nome HTTPS do dispositivo.',
                                     'Check the HTTPS name of the device.'))
        address=next((ip for ip in info['TailscaleIPs'] if ':' not in ip and ipaddress.IPv4Address(ip) in NETWORKS[3]),None)
        if not address:raise ValueError(tr('Liga primeiro a rede privada.', 'Connect to the private network first.'))
        subprocess.run([tool,'cert','--cert-file='+str(cert),'--key-file='+str(key),host],stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=40,check=True)
    elif mode=='certificate':
        cert,key=base/'Remote/cert.pem',base/'Remote/key.pem'
        if any(p.is_symlink() or not p.is_file() for p in (cert,key)) or cert.parent.is_symlink():
            raise ValueError(tr('Coloca cert.pem e key.pem em Remote na pasta de dados. O certificado deve corresponder ao IP.',
                                'Place cert.pem and key.pem in the Remote folder inside your data '
                                'folder. The certificate must match the IP address.'))
    elif mode=='local':
        exe='/usr/bin/openssl'
        if __import__('sys').platform!='darwin':
            from cryptography import x509
            from cryptography.hazmat.primitives import hashes,serialization
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.x509.oid import NameOID
            from datetime import datetime,timezone,timedelta
            secret=ec.generate_private_key(ec.SECP256R1())
            now=datetime.now(timezone.utc)
            name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,address)])
            signed=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(secret.public_key())
                    .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1))
                    .not_valid_after(now+timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(address))]),False)
                    .sign(secret,hashes.SHA256()))
            key.write_bytes(secret.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
            cert.write_bytes(signed.public_bytes(serialization.Encoding.PEM))
        else:
            config=folder/'cert.conf'
            config.write_text('[req]\nprompt=no\ndistinguished_name=dn\nx509_extensions=v3\n[dn]\nCN='+address+
                              '\n[v3]\nsubjectAltName=IP:'+address+'\nbasicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\n')
            subprocess.run([exe,'req','-x509','-newkey','rsa:2048','-sha256','-nodes','-days','1','-config',str(config),
                            '-keyout',str(key),'-out',str(cert)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=15)
    else:raise ValueError(tr('Escolhe a ligação privada.', 'Choose the private connection.'))
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert,key,password=lambda:'')
    pem=cert.read_text('ascii').split('-----END CERTIFICATE-----',1)[0]+'-----END CERTIFICATE-----'
    fingerprint=hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest().upper()
    return address,host,context,fingerprint


class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
    def verify_request(self,request,addr):
        try:return bool(private(addr[0]))
        except ValueError:return False

    def process_request(self,request,address):
        if not self.slots.acquire(False):
            request.close()
            return
        try:super().process_request(request,address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self,request,address):
        try:
            request.settimeout(6)
            with self.context.wrap_socket(request,server_side=True) as channel:
                super().process_request_thread(channel,address)
        except (ssl.SSLError,OSError):pass
        finally:self.slots.release()

    def handle_error(self,*_):pass


class Request(BaseHTTPRequestHandler):
    def log_message(self,*_):pass

    def reply(self,status,data,mime='application/json'):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def valid(self):
        link=self.server.link
        return (not link.expired() and self.headers.get_all('Host')==[link.authority])

    def do_GET(self):
        static={'/':('phone.html','text/html'),'/phone.js':('phone.js','text/javascript'),'/phone.css':('phone.css','text/css')}
        if not self.valid() or self.path not in static:return self.reply(404,{})
        name,mime=static[self.path]
        self.reply(200,(Path(__file__).parent/'ui'/name).read_bytes(),mime)

    def do_POST(self):
        link=self.server.link
        if not (self.valid() and self.path=='/api' and self.headers.get_all('Origin')==['https://'+link.authority] and
                self.headers.get_content_type()=='application/json' and not self.headers.get('Transfer-Encoding')):
            return self.reply(403,{})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=24000:return self.reply(413,{})
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):raise ValueError
        except (ValueError,RecursionError):return self.reply(400,{})
        if data.get('op')=='pair':
            key=link.pair(data.get('code'))
            return self.reply(200,{'session':key}) if key else self.reply(403,{})
        bearer=self.headers.get('Authorization','')
        if not link.authorized(bearer):return self.reply(403,{})
        if not link.take_slot():return self.reply(429,{})
        reply=queue.Queue(1)
        link.inbox.put(('remote',link,time.monotonic()+7,data,reply))
        try:payload=reply.get(timeout=8)
        except queue.Empty:return self.reply(503,{})
        if not link.authorized(bearer):return self.reply(403,{})
        return self.reply(200,payload)


class Link:
    def __init__(self,app,pid,caps):
        self.inbox=app.inbox
        self.pid,self.caps=pid,caps
        self.lock=threading.Lock()
        self.deadline=time.monotonic()+300
        self.code=''.join(secrets.choice('0123456789') for _ in range(12))
        self.tries=0
        self.key=self.cid=self.server=None
        self.rate=deque(maxlen=50)
        self.stopped=False

    def expired(self):
        return self.stopped or time.monotonic()>=self.deadline

    def pair(self,code):
        with self.lock:
            if self.expired() or self.key:return None
            self.tries+=1
            if isinstance(code,str) and code.isascii() and hmac.compare_digest(code,self.code):
                self.key=secrets.token_urlsafe(32)
                self.code=''
                self.deadline=time.monotonic()+8*3600
                return self.key
            if self.tries>=5:self.deadline=0
            return None

    def authorized(self,value):
        with self.lock:
            return bool(not self.expired() and self.key and value.isascii() and hmac.compare_digest(value,'Bearer '+self.key))

    def take_slot(self):
        with self.lock:
            now=time.monotonic()
            if len(self.rate)==self.rate.maxlen and now-self.rate[0]<10:return False
            self.rate.append(now)
            return True

    def start(self,address,host,context,fp,port=PORT):
        self.server=Server((private(address),port),Request)
        self.authority=host+':'+str(self.server.server_address[1])
        self.fingerprint=fp
        self.server.link=self
        self.server.slots=threading.BoundedSemaphore(6)
        self.server.context=context
        self.thread=threading.Thread(target=self.server.serve_forever,args=(.15,),daemon=True)
        self.thread.start()

    def close(self):
        self.stopped=True
        self.key=None
        self.code=''
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server=None

    def state(self):
        with self.lock:
            return dict(running=True,paired=bool(self.key),pid=self.pid,caps=sorted(self.caps),code=self.code,
                        address='https://'+self.authority,fingerprint=self.fingerprint,remaining=max(0,int(self.deadline-time.monotonic())))

    def perform(self,app,d):
        pid=self.pid
        project=app.get('projects',pid)
        op=d.get('op')
        active=app.active
        remote=active and active.get('remote') and active.get('cid')==self.cid
        if op=='leave':
            self.deadline=0
            return dict(ok=True)
        if op=='status':
            result=dict(project=project['name'],caps=sorted(self.caps),working=bool(remote),expires=int(self.deadline-time.monotonic()))
            if 'chat' in self.caps:
                result['turns']=[]
                turns=app.db.execute('SELECT role,text,meta FROM turns WHERE cid=? ORDER BY rowid DESC LIMIT 18',(self.cid,))
                for r in reversed(turns.fetchall()):
                    text=r['text'][:32000]
                    if not text and r['role']=='assistant':
                        text=(tr('Não consegui concluir a resposta. Verifica o modelo no computador.',
                                 'Could not complete the response. Check the model on the computer.')
                              if json.loads(r['meta']).get('error') else tr('Resposta interrompida.', 'Response stopped.'))
                    result['turns'].append(dict(role=r['role'],text=text))
                if remote:result['pending']=active['text'][-32000:]
            if 'agents' in self.caps and app.scheduler:
                result['agents']=[{k:i[k] for k in ('name','rid','message','unread','enabled','next')} for i in
                                  app.scheduler.action(dict(action='routineList',id='remote'))['items'] if i['pid']==pid]
            if 'books' in self.caps:
                result['books']=app.rows('SELECT id,name,parts FROM shelf_books WHERE pid=? AND enabled=1 ORDER BY name',pid)
            if ('approve' in self.caps and active and active.get('pid')==pid and not active.get('program')
                    and not active.get('private') and active.get('proposal',{}).get('name') in ALLOWED_APPROVALS):
                result['proposal']=active['proposal']['view']
            return result
        if op=='chat' and 'chat' in self.caps:
            if getattr(app,'setup_job',None):raise ValueError
            result=app.begin(dict(pid=pid,cid=self.cid,text=d.get('text'),model=app.prefs['model'],useLibrary=False,_remote=True))
            self.cid=result['cid']
            return dict(ok=True)
        if op=='stop' and remote:
            app.stop()
            return dict(ok=True)
        if op=='document' and 'books' in self.caps:
            part=d.get('part')
            if type(part) is not int or part<0:raise ValueError
            row=app.db.execute('''SELECT p.text,p.page FROM shelf_parts p JOIN shelf_books b ON p.book=b.id
                WHERE b.id=? AND b.pid=? AND b.enabled=1 ORDER BY p.part LIMIT 1 OFFSET ?''',(d.get('id'),pid,part)).fetchone()
            if row:return dict(row)
        if op in ('pause','read') and 'agents' in self.caps:
            if not app.db.execute('SELECT 1 FROM routines WHERE pid=? AND rid=?',(pid,d.get('rid'))).fetchone():raise ValueError
            app.scheduler.action(dict(id='remote',action='routinePause' if op=='pause' else 'routineRead',rid=d['rid']))
            return dict(ok=True)
        if (op=='decide' and 'approve' in self.caps and active and active.get('pid')==pid and not active.get('program') and
                not active.get('private') and active.get('proposal',{}).get('name') in ALLOWED_APPROVALS and type(d.get('accept')) is bool):
            app.decide(dict(token=d.get('token'),accept=d['accept']))
            app.notice_extension('remoteDecision',cid=active['cid'])
            return dict(ok=True)
        raise ValueError


def close(app):
    link=getattr(app,'phone',None)
    app.phone=None
    if link:link.close()


def handle(app,link,expires,d,reply):
    if (getattr(app,'phone',None) is not link or link.expired() or time.monotonic()>expires or
        not link.key or app.db is None):
        reply.put({'error':tr('A sessão terminou.', 'The session ended.')})
        return
    try:
        with app.db:result=link.perform(app,d)
        reply.put(result)
    except Exception:reply.put({'error':tr('Pedido indisponível. Confirma o projeto e a tarefa atual no computador.',
                                     'Request unavailable. Check the project and the current task on the computer.')})


def action(app,d):
    op=d['action']
    if op=='remoteStop':
        close(app)
        return dict(running=False)
    if op=='remoteInfo':
        return dict(addresses=candidates(),tailscale=bool(tailscale()),folder=str(app.base/'Remote'))
    link=getattr(app,'phone',None)
    if link and link.expired():
        close(app)
        link=None
    if op=='remoteStatus':return link.state() if link else dict(running=False)
    if op!='remoteStart' or link or d.get('confirmed') is not True:raise ValueError(tr('Confirma o início de uma única sessão.',
                                     'Confirm the start of a single session.'))
    app.get('projects',d['pid'])
    caps=frozenset(d.get('caps',[]))
    if not caps or not caps<=CAPS:raise ValueError(tr('Escolhe pelo menos uma permissão.', 'Choose at least one permission.'))
    mode=d.get('mode')
    addr=private(d.get('address','')) if mode!='tailscale' else ''
    link=Link(app,d['pid'],caps)
    try:
        with tempfile.TemporaryDirectory() as name:settings=tls(Path(name),mode,addr,app.base)
        link.start(*settings)
    except (subprocess.SubprocessError,OSError,KeyError,ImportError):
        raise ValueError(tr('Não foi possível iniciar o HTTPS. Confirma a interface, a porta 8443, o certificado ou a autorização do Tailscale.',
                            'Could not start HTTPS. Check the interface, port 8443, the certificate or Tailscale authorization.')) from None
    app.phone=link
    return link.state()
