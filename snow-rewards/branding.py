"""Public identity fields only. Requested hostnames never become trusted origins."""
import base64,re
from uuid import UUID

DEFAULTS={str(UUID(int=i)):{'name':n,'color':c,'style':s,'logo':'','credit':True}
          for i,(n,c,s) in enumerate([('Daily Bean','#164B40','alpine'),
            ('Bottle Club','#64354D','classic'),('Cloud Club','#254664','orbit')],1)}

def hostname(text):
    name=text.strip().lower()
    if not name:return ''
    labels=name.split('.')
    if (len(name)>253 or len(labels)<3 or not re.fullmatch('[a-z]{2,63}',labels[-1])
        or labels[-1] in ('local','localhost','test','internal','invalid','onion')
        or any(not re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',x) or x.startswith('xn--') for x in labels)):
        raise ValueError
    return name

def validate(data):
    if not isinstance(data,dict) or set(data)!={'name','color','style','logo','credit','domain','revision'}:
        raise ValueError
    if type(data['credit']) is not bool or type(data['revision']) is not int or not 0<=data['revision']<2147483647:
        raise ValueError
    if not all(type(data[k]) is str for k in ['name','color','style','logo','domain']):raise ValueError
    name=data['name'].strip()
    if not 1<=len(name)<=40 or not name.isprintable() or any(c in name for c in '<>'):raise ValueError
    if data['style'] not in ('alpine','classic','orbit') or not re.fullmatch('#[0-9a-fA-F]{6}',data['color']):raise ValueError
    logo=data['logo']
    if logo and (len(logo)!=49152 or len(base64.b64decode(logo,validate=True))!=96*96*4):raise ValueError
    return dict(data,name=name,color=data['color'].upper(),domain=hostname(data['domain']))
