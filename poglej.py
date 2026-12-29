import urllib.request as U,urllib.parse as P,re,json,time,http.cookiejar as C
o=U.build_opener(U.HTTPCookieProcessor(C.CookieJar()));H={'User-Agent':'narocila-vrata (github.com/matjazkezman-cpu)','X-Requested-With':'XMLHttpRequest','Accept':'application/json'}
def g(u):
    try:
        r=o.open(U.Request(u,headers=H),timeout=90);return r.read().decode('utf8','replace')
    except Exception as e:return 'NAPAKA %r'%e
B='https://pis.eprostor.gov.si/pis-ua-jv'
import datetime as D
g(B+'/seznam.html?lang=sl')
def isci(t,n=100,off=0):return json.loads(g(B+'/ua/ajax_search_all.json?'+P.urlencode({'term':t,'limit':1000,'orderBy':'id','reverseSorting':'true','offset':off,'pageSize':n,'advancedSearch':'false'})))
V={}
for t in ['trgovsk','trgovin','nakupoval','hotel','poslovn','lidl','hofer','spar','mercator','eurospin','supernova','skladišč','logisti','bencinsk','proizvodn','salon','garažna hiša','klinik','ambulant','dom starej','oskrbovan','restavracij','banka','lekarn','terme','fitnes','industrijsk','večstanovanjsk']:
    try:j=isci(t)
    except Exception as e:print('TER',t,'NAP',e);continue
    L=j['list'];a=[x for x in L if '/2026' in (x['stevilkaZadeve'] or '')];print('TER',t,j['totalNumber'],'prvih',len(L),'od tega 2026:',len(a),'zadnji id',L[-1]['id'] if L else '')
    for x in L[:3]:print('   PR',x['id'],x['upravniPostopek'][:2],x['upravniOrgan'][:22],'|',x['naziv'][:110])
    time.sleep(1.5)
print('ALL',g(B+'/ua/ajax_search.json?'+P.urlencode({'orderBy':'id','reverseSorting':'true','offset':0,'pageSize':3,'advancedSearch':'true'}))[:700])
for i in(413553,407350,412515):
    h=g(B+f'/upravni-akt.html?id={i}');x=re.sub(r'<(script|style).*?</\1>',' ',h,flags=re.S);x=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',x));k=x.find('Osnovni podatki');print('AKT',i,x[k:k+1500]);print('POV',g(B+f'/ua/povezani_akti.json?id={i}')[:900]);print('PARC',g(B+f'/ua/parcele.json?id={i}')[:400]);time.sleep(1.5)
