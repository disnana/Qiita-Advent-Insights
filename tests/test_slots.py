from datetime import datetime
from advent_insights.core import JST
from advent_insights.slots import parse_slots,summarize

def test_slots():
    cells=[]
    for day in range(1,26):
        extra=""
        if day==14:
            extra='<a href="/alice">@alice</a><a href="/alice/items/aaaaaaaaaaaaaaaaaaaa">Article</a>'
        if day==15:
            extra='<a href="/bob">@bob</a><a href="https://example.com/hidden">Future</a>'
        if day==13:
            extra='<a href="/carol">@carol</a><a href="https://example.org/post">External</a>'
        cells.append(f"<td>{day} {extra}</td>")
    now=datetime(2026,12,14,12,tzinfo=JST)
    slots=parse_slots("<table><tr>"+"".join(cells)+"</tr></table>","https://qiita.com/advent-calendar/2026/python",now)
    s=summarize(slots,now)
    assert (s["reserved"],s["published"],s["qiita"],s["external"],s["unpublished"])==(3,2,1,1,1)
    assert s["tomorrow"]==[{"series":1,"author":"bob"}]
    assert s["today"][0]["author"]=="alice"
