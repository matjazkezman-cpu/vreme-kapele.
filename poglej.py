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
S=[('inline',x) for x in re.findall(r'<script[^>]*>(.*?)</script>',h,re.S) if len(x)>40]
for u in js:
    if any(k in u for k in('jquery','bootstrap','popper')):continue
    S.append((u,g(U.urljoin(B+'/pis-ua-jv/seznam.html',u) if hasattr(U,'urljoin') else P.urljoin(B+'/pis-ua-jv/seznam.html',u))))
for n,x in S:
    for m in re.finditer(r'(ajax|\$\.post|\$\.get|fetch\(|url\s*:|\.json|/api/|/rest/)',x):
        s=x[max(0,m.start()-150):m.end()+350].replace('\n',' ')
        if len(x)<200000:print('KODA',n[-40:],re.sub(r'\s+',' ',s))
