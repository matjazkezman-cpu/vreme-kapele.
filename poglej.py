import urllib.request as U,re,html
def g(u):
    try:return U.urlopen(U.Request(u,headers={'User-Agent':'narocila-vrata (github.com/matjazkezman-cpu)'}),timeout=60).read().decode('utf8','replace')
    except Exception as e:return 'NAPAKA %r'%e
print('ROBOTS',repr(g('https://www.gov.si/robots.txt')[:500]))
h=g('https://www.gov.si/podrocja/okolje-in-prostor/okolje/okoljske-presoje/predhodni-postopek/?start=0')
print('LEN',len(h),re.findall(r'start=(\d+)',h)[-6:]);i=h.find('<table');print('TAB',repr(h[i:i+3800]))
print('OZN',re.findall(r'<option[^>]*>([^<]+)',h)[:40])
