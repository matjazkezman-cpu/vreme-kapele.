import urllib.request as U,urllib.parse as P,re,json,time,http.cookiejar as C
o=U.build_opener(U.HTTPCookieProcessor(C.CookieJar()));H={'User-Agent':'narocila-vrata (github.com/matjazkezman-cpu)','X-Requested-With':'XMLHttpRequest','Accept':'application/json'}
def g(u):
    try:
        r=o.open(U.Request(u,headers=H),timeout=90);return r.read().decode('utf8','replace')
    except Exception as e:return 'NAPAKA %r'%e
B='https://pis.eprostor.gov.si/pis-ua-jv'
g(B+'/seznam.html?lang=sl');js=g(B+'/dist/app-script.min.js')
print('PAR',re.sub(r'\s+',' ',js[js.find('ajax_search_all')-900:js.find('ajax_search_all')+20]))
print('PAR2',re.sub(r'\s+',' ',js[js.find('ajax_search.json')-1500:js.find('ajax_search.json')+20]))
print('URL',[js[m.start()-10:m.start()+160] for m in re.finditer(r'\.URL\s*=',js)][:3])
k=re.search(r'(\w+):\$\("#broadSearchTermInput"\)',js);k=k and k[1];print('KLJUC',k)
for ob in('id','idUa','ID'):
    r=g(B+'/ua/ajax_search_all.json?'+P.urlencode({k:'trgovski','limit':200,'orderBy':ob,'reverseSorting':'true','offset':0,'pageSize':50,'advancedSearch':'false'}));print('ODG',ob,len(r),r[:1500]);time.sleep(2)
