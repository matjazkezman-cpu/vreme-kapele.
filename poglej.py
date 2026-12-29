import urllib.request as U,urllib.parse as P,json,re,collections
B='https://ipi.eprostor.gov.si/wfs-si-mnvp-ua/wfs?'
def g(**k):
    try:
        r=U.urlopen(U.Request(B+P.urlencode(k),headers={'User-Agent':'narocila-vrata (github.com/matjazkezman-cpu)'}),timeout=120);return r.read().decode('utf8','replace')
    except Exception as e:return 'NAPAKA %r %s'%(e,getattr(e,'read',lambda:b'')()[:600])
c=g(service='WFS',version='2.0.0',request='GetCapabilities');print('CAP',len(c),re.findall(r'<(?:wfs:)?Name>([^<]+)',c)[:20],re.findall(r'(?:AccessConstraints|Fees)>([^<]+)',c),re.findall(r'CountDefault.*?DefaultValue>(\d+)',c,re.S))
T='SI.MOP.GRAD:UPRAVNI_AKTI'
for t in re.findall(r'<(?:wfs:)?Name>([^<]+)',c)[:4]:
    print('OPIS',t,re.findall(r'name="(\w+)"[^>]*type="([^"]+)"',g(service='WFS',version='2.0.0',request='DescribeFeatureType',typeNames=t)))
    print('N',re.findall(r'numberMatched="(\d+)"',g(service='WFS',version='2.0.0',request='GetFeature',typeNames=t,resultType='hits')))
    j=g(service='WFS',version='2.0.0',request='GetFeature',typeNames=t,count=3,outputFormat='application/json');print('VZOREC',j[:2500])
