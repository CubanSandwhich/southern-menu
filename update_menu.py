"""Extract dated Dining Hall lunch and OCR the Garden's posted weekday lunch."""
import hashlib, io, json, re, unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup
from PIL import Image
import pytesseract

HALL = 'https://www.southern.edu/administration/food/index.html'
GARDEN = 'https://www.southern.edu/administration/food/thegarden.html'
DAYS = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY']
OUT = Path('menu.json')
STATE = Path('source_state.json')

def fetch(url):
    r = requests.get(url, timeout=30, headers={'User-Agent': 'SouthernMenuStudentProject/1.0'})
    r.raise_for_status()
    if len(r.content) > 12_000_000:
        raise ValueError('Source too large')
    return r.content

def clean(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'\s+', ' ', s).strip()[:140]

def hall_lunch(html, day):
    soup = BeautifulSoup(html, 'html.parser')
    for box in soup.select('div.wysiwyg'):
        lines = [clean(x) for x in box.get_text('\n', strip=True).splitlines() if clean(x)]
        date_line = next((x for x in lines if re.fullmatch(r'[A-Z][a-z]+ \d{1,2}, \d{4}', x)), None)
        if not date_line:
            continue
        if datetime.strptime(date_line, '%B %d, %Y').date() != day:
            continue
        try:
            start = next(i for i,x in enumerate(lines) if x.lower() == 'lunch') + 1
        except StopIteration:
            return {'status':'unavailable', 'items':['Lunch not listed']}
        items=[]
        for line in lines[start:]:
            if re.search(r'^(supper|dinner|grab|no grab)', line, re.I):
                break
            if re.search(r'\d.*(?:a\.m\.|p\.m\.|am\b|pm\b)',line,re.I):
                continue
            items.append(line)
        if not items:
            return {'status':'unavailable','items':['Lunch not listed']}
        return {'status':'dated','items':items[:40]}
    return {'status':'unavailable','items':['Today not posted']}

def garden_days(text):
    # Fail closed if the image layout no longer yields all five weekday headings.
    matches=list(re.finditer(r'^\s*(MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY)\s*$',text,re.M))
    if [m.group(1) for m in matches] != DAYS:
        raise ValueError('Garden weekday headings not recognized')
    result={}
    for i,m in enumerate(matches):
        end=matches[i+1].start() if i+1<len(matches) else len(text)
        lines=[]
        for raw in text[m.end():end].splitlines():
            line=clean(raw)
            # Decorative dividers are not food. Keep readable OCR lines without inventing names.
            if not line or re.fullmatch(r'[eEtTfFiI ]+', line) or not re.search(r'[A-Za-z]{3}',line):
                continue
            if sum(c.isalpha() for c in line)/max(1,len(line)) < .5:
                continue
            if re.search(r'^(?:[FfEeTt]?[Ii]?\s*te|FE ete|Se .*erg)',line):
                continue
            lines.append(line)
        if not lines:
            raise ValueError('Empty Garden day')
        result[m.group(1)]=lines[:20]
    return result

def main():
    now=datetime.now(ZoneInfo('America/New_York'))
    day=now.date()
    result={'schema':1,'date':day.isoformat(),'generated_at':int(now.timestamp()),'venues':[]}
    old=json.loads(STATE.read_text()) if STATE.exists() else {}
    state=dict(old)
    try:
        hall=hall_lunch(fetch(HALL),day)
    except Exception as e:
        print('Dining Hall fetch failed:',type(e).__name__,str(e))
        hall={'status':'unavailable','items':['Menu fetch error']}
    result['venues'].append(dict(name='Dining Hall',source=HALL,**hall))
    try:
        soup=BeautifulSoup(fetch(GARDEN),'html.parser')
        link=next(a for a in soup.find_all('a',href=True) if 'weekly lunch menu' in a.get_text(' ',strip=True).lower())
        url=urljoin(GARDEN,link['href'])
        if not url.startswith('https://www.southern.edu/'):
            raise ValueError('Unexpected menu host')
        data=fetch(url)
        digest=hashlib.sha256(data).hexdigest()
        unchanged=old.get('sha256')==digest
        first_seen=old.get('first_seen',day.isoformat()) if unchanged else day.isoformat()
        state={'sha256':digest,'first_seen':first_seen,'source':url}
        if unchanged and old.get('days'):
            days=old['days']
        else:
            image=Image.open(io.BytesIO(data))
            days=garden_days(pytesseract.image_to_string(image))
        state['days']=days
        age=(day-datetime.fromisoformat(first_seen).date()).days
        if age>=8:
            garden={'status':'unavailable','items':['Posted menu old','Check school site']}
        elif day.weekday()>=5:
            garden={'status':'unavailable','items':['No weekend menu']}
        else:
            garden={'status':'posted','items':['Posted menu only']+days[DAYS[day.weekday()]]}
        garden['source']=url
    except Exception as e:
        print('Garden extraction failed:',type(e).__name__,str(e))
        garden={'status':'unavailable','items':['Menu read error','Check school site'],'source':GARDEN}
    result['venues'].append(dict(name='The Garden',**garden))
    OUT.write_text(json.dumps(result,indent=2)+'\n')
    STATE.write_text(json.dumps(state,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
