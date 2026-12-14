"""Strict input contract for demo industry services."""
from datetime import date,datetime
from uuid import UUID
import re

FIELDS={'view':(), 'settings':('title','paused'), 'verify':('person',),
        'schedule':('title','starts','capacity'), 'reserve':('id',),'cancel':('id',),
        'attendance':('id','person'),'register':('product','receipt','start','end'),
        'case':('id','phase'),'recall':('product','reference'),
        'followup':('product','reference','person')}

def validate(body):
    if not isinstance(body,dict) or not isinstance(body.get('action'),str): raise ValueError
    op=body['action']
    if op not in FIELDS or set(body)!={'action',*FIELDS[op]}: raise ValueError
    data={'action':op}
    for k in FIELDS[op]:
        x=body[k]
        if k=='paused':
            if type(x)!=bool: raise ValueError
        elif k=='capacity':
            if type(x)!=int or not 1<=x<=200: raise ValueError
        else:
            if not isinstance(x,str) or not 1<=len(x.strip())<=64 or not x.isprintable(): raise ValueError
            x=x.strip()
            if k in ('person','id'): x=str(UUID(x))
            if k in ('product','reference','receipt'):
                x=x.upper()
                if not re.fullmatch('[A-Z0-9][A-Z0-9._-]{0,31}',x): raise ValueError
            if k=='phase' and x not in ('Open','Review','Closed'): raise ValueError
            if k=='starts':
                stamp=datetime.fromisoformat(x.replace('Z','+00:00'))
                if stamp.tzinfo is None: raise ValueError
                x=stamp.isoformat()
            if k in ('start','end'): x=date.fromisoformat(x).isoformat()
        data[k]=x
    if op=='register' and data['end']<data['start']: raise ValueError
    return data
