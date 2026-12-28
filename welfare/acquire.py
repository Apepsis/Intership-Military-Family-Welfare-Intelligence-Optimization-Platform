"""Acquire only aggregate public service demand. Raw Madrid records are never saved.
Public counts are proxy service demand, not actual military welfare eligibility or capacity.
"""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
import csv, hashlib, io, json, re, unicodedata
from urllib.request import Request, urlopen
from urllib.parse import urlencode

MADRID="https://datos.madrid.es/dataset/300387-0-servicios-sociales-demandas/resource/300387-1-servicios-sociales-demandas-csv/download/300387-1-servicios-sociales-demandas-csv.csv"
NYC="https://data.cityofnewyork.us/resource/erm2-nwe9.json"
BOROUGHS=("BRONX","BROOKLYN","MANHATTAN","QUEENS","STATEN ISLAND")
START=date(2024,1,1); END=date(2025,1,1)

def request(url):
    with urlopen(Request(url,headers={"User-Agent":"WelfareResearch/1.0","Accept":"*/*"}),timeout=120) as r:
        data=r.read(100_000_001)
    if len(data)>100_000_000: raise ValueError("response exceeded size limit")
    return data

def norm(s):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD",s.strip().lstrip("\ufeff").lower()) if not unicodedata.combining(c)).split())

def day(s):
    s=s.strip()
    if re.fullmatch(r"\d{8}",s):
        for fmt in ("%Y%m%d","%d%m%Y"):
            try: return datetime.strptime(s,fmt).date()
            except ValueError: pass
    for fmt in ("%Y-%m-%d","%d/%m/%Y","%d-%m-%Y","%Y/%m/%d","%d/%m/%y","%d/%m/%Y %H:%M:%S","%Y-%m-%d %H:%M:%S"):
        try: return datetime.strptime(s,fmt).date()
        except ValueError: pass
    try: return datetime.fromisoformat(s.replace("Z","+00:00")).date()
    except ValueError: raise ValueError("unsupported date format (not echoing raw record)")

def madrid():
    raw=request(MADRID)
    try: txt=raw.decode("utf-8-sig")
    except UnicodeDecodeError: txt=raw.decode("cp1252")
    dialect=csv.Sniffer().sniff(txt[:12000],delimiters=";,\t")
    rdr=csv.DictReader(io.StringIO(txt),dialect=dialect)
    fields={norm(f):f for f in (rdr.fieldnames or [])}
    if "fecha demanda" not in fields or "codigo distrito centro" not in fields:
        raise ValueError("Madrid schema changed; inspect official dictionary")
    counts=Counter(); skipped=0; rows=0
    for r in rdr:
        rows+=1
        try:
            d=day(r[fields["fecha demanda"]])
            g=r[fields["codigo distrito centro"]].strip()
            # Only municipal district code, no personal data retained.
            if not re.fullmatch(r"\d{1,3}",g): raise ValueError("invalid district code")
            if START<=d<END and 1<=int(g)<=21: counts[d,f"D{int(g):02}"]+=1
            else: skipped+=1
        except (ValueError,TypeError,KeyError): skipped+=1
    groups=sorted({g for _,g in counts})
    if rows==0 or sum(counts.values())<1000 or len(groups)<5 or skipped/rows>.20:
        raise ValueError("Madrid retrieval failed quality gate")
    return counts,groups,{"source":MADRID,"raw_sha256":hashlib.sha256(raw).hexdigest(),"raw_rows":rows,"excluded_rows":skipped,"license":"CC BY 4.0 (City of Madrid open data; aggregate derived data)"}

def nyc():
    # Server-side aggregate: no street addresses or individual service records requested.
    q={"$select":"date_trunc_ymd(created_date) as day, borough, count(*) as demand",
       "$where":"created_date >= '2024-01-01T00:00:00' AND created_date < '2025-01-01T00:00:00' AND borough in ('BRONX','BROOKLYN','MANHATTAN','QUEENS','STATEN ISLAND')",
       "$group":"date_trunc_ymd(created_date), borough","$order":"day,borough","$limit":"5000"}
    url=NYC+"?"+urlencode(q)
    raw=request(url)
    records=json.loads(raw)
    if not isinstance(records,list): raise ValueError("NYC API returned error")
    counts=Counter()
    for r in records:
        d=day(r["day"]); g=r["borough"]; v=int(r["demand"])
        if not START<=d<END or g not in BOROUGHS or v<0 or (d,g) in counts: raise ValueError("NYC schema or duplicate aggregate")
        counts[d,g]=v
    if len(counts)<1700: raise ValueError("NYC response incomplete")
    return counts,list(BOROUGHS),{"source":url,"raw_sha256":hashlib.sha256(raw).hexdigest(),"aggregate_rows":len(records),"provenance":"NYC Open Data, 311; public municipal requests, not welfare admissions"}

def write_panel(name, counts, groups, meta, dest):
    dest.mkdir(parents=True,exist_ok=True)
    path=dest/(name+"_2024_daily.csv")
    n=(END-START).days
    # Missing record within a fully retrieved source is interpreted as no observed requests;
    # not evidence of no latent demand. NYC completeness is checked separately.
    missing=0
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(["date","group","demand"])
        for i in range(n):
            d=START+timedelta(days=i)
            for g in groups:
                missing+=(d,g) not in counts
                w.writerow([d.isoformat(),g,counts[d,g]])
    meta.update({"dataset":name,"days":n,"groups":groups,"observed_requests":sum(counts.values()),"zero_filled_absent_cells":missing,"aggregate_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"retrieved_utc":datetime.now().astimezone().isoformat()})
    (dest/(name+"_2024_provenance.json")).write_text(json.dumps(meta,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return meta

def main():
    p=argparse.ArgumentParser();p.add_argument("--source",choices=["madrid","nyc","all"],default="all");p.add_argument("--out",type=Path,default=Path("data/processed"));args=p.parse_args()
    result={}
    for name,func in (("madrid",madrid),("nyc",nyc)):
        if args.source not in (name,"all"): continue
        try:
            c,g,m=func();result[name]={"status":"ok",**write_panel(name,c,g,m,args.out)}
        except Exception as exc:
            result[name]={"status":"failed","error":str(exc)}
        print(name,result[name]["status"],flush=True)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"acquisition_status.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return 0 if any(x["status"]=="ok" for x in result.values()) else 1

if __name__=="__main__": raise SystemExit(main())
