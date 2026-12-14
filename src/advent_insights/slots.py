"""Read public calendar table cells, never hidden reservation payloads."""
from datetime import datetime,timedelta
from urllib.parse import urljoin,urlparse
import re
from bs4 import BeautifulSoup
from .core import JST,item_id

def parse_slots(html, url, now=None):
    now=(now or datetime.now(JST)).astimezone(JST)
    soup=BeautifulSoup(html,"html.parser")
    for el in soup.select("script,style,template,dialog,form,[hidden],[aria-hidden=true],input,button"):
        el.decompose()
    slots=[]
    tables=soup.find_all("table")
    for table in tables:
        cells=table.find_all("td")
        # Calendar grids include padding days from November and January.
        if len(cells)<25 or len(cells)>42:
            continue
        days=[]
        for cell in cells:
            text=cell.get_text(" ",strip=True)
            match=re.match(r"^(\d{1,2})(?:\s|$)",text)
            days.append(int(match.group(1)) if match else None)
        starts=[i for i,d in enumerate(days) if d==1 and days[i:i+25]==list(range(1,26))]
        if len(starts)!=1:
            continue
        series=1+max((s["series"] for s in slots),default=0)
        for day,cell in enumerate(cells[starts[0]:starts[0]+25],1):
            author=None
            article=None
            title=None
            for a in cell.find_all("a",href=True):
                href=urljoin(url,a["href"])
                parsed=urlparse(href)
                if parsed.scheme not in ("http","https"):
                    continue
                label=a.get_text(" ",strip=True)
                if parsed.hostname=="qiita.com" and re.fullmatch(r"/[A-Za-z0-9_-]+/?",parsed.path) and label.startswith("@"):
                    author=parsed.path.strip("/")
                elif day<=now.day or now.month!=12:
                    if item_id(href) or (parsed.hostname and parsed.hostname not in ("qiita.com","www.qiita.com") and label and not label.startswith("@")):
                        if article is None:
                            article=href
                            title=label
            slots.append({"series":series,"day":day,"author":author,"url":article,"title":title,"reserved":bool(author or article)})
    if not slots:
        raise ValueError("No validated 25-day calendar tables found")
    return slots

def summarize(slots,now=None):
    now=(now or datetime.now(JST)).astimezone(JST)
    today=now.day if now.month==12 else -1
    tomorrow=now+timedelta(days=1)
    published=[s for s in slots if s["url"]]
    return {"series":len(slots)//25,"capacity":len(slots),"reserved":sum(s["reserved"] for s in slots),
            "published":len(published),"qiita":sum(bool(item_id(s["url"])) for s in published),
            "external":sum(not item_id(s["url"]) for s in published),
            "unpublished":sum(s["reserved"] and not s["url"] for s in slots),
            "today":[s for s in slots if s["day"]==today and s["url"]],
            "tomorrow":[{"series":s["series"],"author":s["author"]} for s in slots if tomorrow.month==12 and s["day"]==tomorrow.day and s["reserved"]]}
