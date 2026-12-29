import urllib.request as U,urllib.parse as P,re,http.cookiejar as C
o=U.build_opener(U.HTTPCookieProcessor(C.CookieJar()))
def g(u):
    try:
        r=o.open(U.Request(u,headers={'User-Agent':'narocila-vrata (github.com/matjazkezman-cpu)'}),timeout=60);return r.read().decode('utf8','replace')
    except Exception as e:return 'NAPAKA %r'%e
B='https://pis.eprostor.gov.si'
print('ROBOTS',repr(g(B+'/robots.txt')[:600]))
h=g(B+'/pis-ua-jv/seznam.html?lang=sl');print('STRAN',len(h))
js=re.findall(r'<script[^>]+src="([^"]+)"',h);print('JS',js)
print('JS2',[u for u in js if 'webjars' not in u])
S=[('inline',x) for x in re.findall(r'<script[^>]*>(.*?)</script>',h,re.S) if len(x)>40]+[(u,g(P.urljoin(B+'/pis-ua-jv/seznam.html',u))) for u in js if 'webjars' not in u and 'maxcdn' not in u and 'locale' not in u]
for n,x in S:
    print('DOL',n[-40:],len(x))
    for m in re.finditer(r'(\$\.ajax|getJSON|\$\.post|\$\.get\(|url:)',x):
        t=re.sub(r'\s+',' ',x[max(0,m.start()-120):m.end()+380])
        if 'gisview' not in t: print('KODA',n[-25:],t)
