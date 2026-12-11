"""Extract lunch and supper for both locations, using Eastern local dates."""
import hashlib, io, json, re, unicodedata, subprocess, tempfile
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

def hall_meal(html, day, meal="lunch"):
    soup = BeautifulSoup(html, 'html.parser')
    for box in soup.select('div.wysiwyg'):
        lines = [clean(x) for x in box.get_text('\n', strip=True).splitlines() if clean(x)]
        date_line = next((x for x in lines if re.fullmatch(r'[A-Z][a-z]+ \d{1,2}, \d{4}', x)), None)
        if not date_line:
            continue
        if datetime.strptime(date_line, '%B %d, %Y').date() != day:
            continue
        try:
            start = next(i for i,x in enumerate(lines) if x.lower() == meal) + 1
        except StopIteration:
            return {'status':'unavailable', 'items':['No '+meal+' listed']}
        items=[]
        for line in lines[start:]:
            if re.search(r'^(breakfast|lunch|supper|dinner|grab|no grab)', line, re.I):
                break
            if re.search(r'\d.*(?:a\.m\.|p\.m\.|am\b|pm\b)',line,re.I):
                continue
            items.append(line)
        if not items:
            return {'status':'unavailable','items':['No '+meal+' listed']}
        return {'status':'dated','items':items[:40]}
    return {'status':'unavailable','items':['Today not posted']}

def garden_days(text, expected=DAYS):
    # Fail closed if the image layout no longer yields all five weekday headings.
    matches=list(re.finditer(r'^\s*(MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY)\s*$',text,re.M | re.I))
    if [m.group(1).upper() for m in matches] != expected:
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
        result[m.group(1).upper()]=lines[:20]
    return result

def garden_text(data):
    if data.startswith(b'%PDF'):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'menu.pdf'; src.write_bytes(data)
            text=subprocess.check_output(['pdftotext','-layout',str(src),'-'], timeout=30).decode()
            if len(text.strip())>50:
                return text
            subprocess.run(['pdftoppm','-f','1','-singlefile','-png','-r','180',str(src),str(Path(tmp)/'page')],check=True,timeout=40,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            return pytesseract.image_to_string(Image.open(Path(tmp)/'page.png'))
    return pytesseract.image_to_string(Image.open(io.BytesIO(data)))

def missing(meal):
    return {'status':'unavailable','items':['No '+meal+' listed']}

def garden_meal(soup, day, meal, old):
    link=next(a for a in soup.find_all('a',href=True) if ('weekly '+meal+' menu') in a.get_text(' ',strip=True).lower())
    url=urljoin(GARDEN,link['href'])
    if not url.startswith('https://www.southern.edu/'):
        raise ValueError('Unexpected menu host')
    data=fetch(url)
    digest=hashlib.sha256(data).hexdigest()
    unchanged=old.get('sha256')==digest
    first_seen=old.get('first_seen',day.isoformat()) if unchanged else day.isoformat()
    # Supper source currently lists Monday-Thursday; lunch lists Monday-Friday.
    expected=DAYS if meal=='lunch' else DAYS[:4]
    if unchanged and old.get('days') and old.get('parser_version')==2:
        days=old['days']
    else:
        text=garden_text(data)
        # Allow a Friday supper if the source begins listing it in the future.
        if meal=='supper' and re.search(r'^\s*FRIDAY\s*$',text,re.M|re.I): expected=DAYS
        days=garden_days(text,expected)
    state={'sha256':digest,'first_seen':first_seen,'source':url,'days':days,'parser_version':2}
    weekday=day.strftime('%A').upper()
    if weekday not in days:
        result=missing(meal)
    elif (day-datetime.fromisoformat(first_seen).date()).days>=8:
        result={'status':'unavailable','items':['Menu not updated','Check school site']}
    else:
        result={'status':'posted','items':days[weekday]}
    result['source']=url
    return result,state

def main():
    now=datetime.now(ZoneInfo('America/New_York')); day=now.date()
    result={'schema':2,'date':day.isoformat(),'generated_at':int(now.timestamp()),'venues':[]}
    old=json.loads(STATE.read_text()) if STATE.exists() else {}
    state={}
    try: hall_html=fetch(HALL)
    except Exception as e:
        print('Dining Hall fetch failed:',type(e).__name__); hall_html=None
    hall={}
    for meal in ['lunch','supper']:
        hall[meal]=hall_meal(hall_html,day,meal) if hall_html else {'status':'unavailable','items':['Menu fetch error']}
    result['venues'].append({'name':'Dining Hall','source':HALL,'meals':hall})
    try: soup=BeautifulSoup(fetch(GARDEN),'html.parser')
    except Exception: soup=None
    garden={}
    for meal in ['lunch','supper']:
        try:
            garden[meal],state[meal]=garden_meal(soup,day,meal,old.get(meal,{}))
        except Exception as e:
            print('Garden',meal,'extraction failed:',type(e).__name__,str(e))
            garden[meal]={'status':'unavailable','items':['Menu read error','Check school site']}
            state[meal]=old.get(meal,{})
    result['venues'].append({'name':'The Garden','meals':garden})
    OUT.write_text(json.dumps(result,indent=2)+'\n')
    STATE.write_text(json.dumps(state,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
