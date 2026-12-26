#!/usr/bin/env python3
"""Generate A2A v1.0 Agent Card, agents.json catalog and Actor snapshot. Reads public Apify Store API (no key)."""
from __future__ import annotations
import argparse, json, os, pathlib, urllib.request
from datetime import datetime, timezone
ROOT = pathlib.Path(__file__).resolve().parents[1]
ACTOR_OWNER, ACTOR_NAME = "benthepythondev", "blockchain-info-stats-scraper"
ACTOR_API_URL = f"https://api.apify.com/v2/acts/{ACTOR_OWNER}~{ACTOR_NAME}"
ACTOR_PRODUCT_URL = f"https://apify.com/{ACTOR_OWNER}/{ACTOR_NAME}"
REPO_URL = "https://github.com/benthepythondev00/apify-blockchain-info-stats-scraper-a2a"
DEFAULT_BASE_URL = "https://apify-blockchain-info-stats-scraper-a2a.example.com"
SKILL_SEARCH_ID, SKILL_SUMMARY_ID = "blockchain.get_stats", "blockchain.stats_summary"
NUMERIC_FIELDS = ["market_price_usd","hash_rate","total_fees_btc","n_btc_mined","n_tx","n_blocks_mined","minutes_between_blocks","totalbc","n_blocks_total","estimated_transaction_volume_usd","blocks_size","miners_revenue_usd","nextretarget","difficulty","estimated_btc_sent","miners_revenue_btc","total_btc_sent","trade_volume_btc","trade_volume_usd","timestamp"]

def fetch_actor():
    req = urllib.request.Request(ACTOR_API_URL, headers={"Accept":"application/json","User-Agent":"blockchain-info-stats-a2a-generator/1.0","X-IE-Probe":"1"})
    with urllib.request.urlopen(req, timeout=30) as r: payload = json.loads(r.read().decode())
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or data.get("name") != ACTOR_NAME: raise RuntimeError("unexpected Apify Store response")
    return data

def pricing(actor):
    infos = actor.get("pricingInfos") or []
    if not infos: return {"model":"UNKNOWN","effective_at":None,"events":[]}
    cur = sorted(infos, key=lambda i: i.get("startedAt") or i.get("createdAt") or "")[-1]
    events=[]
    for key,ev in ((cur.get("pricingPerEvent") or {}).get("actorChargeEvents",{})).items():
        free=((ev.get("eventTieredPricingUsd") or {}).get("FREE") or {}).get("tieredEventPriceUsd")
        events.append({"key":key,"title":ev.get("eventTitle") or key,"price_usd_free":free,"primary":bool(ev.get("isPrimaryEvent")),"one_time":bool(ev.get("isOneTimeEvent"))})
    return {"model":cur.get("pricingModel") or "UNKNOWN","effective_at":cur.get("startedAt"),"events":sorted(events,key=lambda e:e["key"])}

def version(actor):
    b=str(((actor.get("taggedBuilds") or {}).get("latest") or {}).get("buildNumber") or "")
    return b if b.count(".")==2 else "1.0.0"

def snapshot(actor):
    try: ex=json.loads((actor.get("exampleRunInput") or {}).get("body") or "{}")
    except ValueError: ex={"maxResults":3}
    return {"actor":f"{ACTOR_OWNER}/{ACTOR_NAME}","id":actor.get("id"),"title":actor.get("title"),"description":actor.get("description"),
            "version":version(actor),"store_url":ACTOR_PRODUCT_URL,"categories":actor.get("categories") or [],
            "pricing":pricing(actor),"stats":actor.get("stats") or {},"example_input":ex,
            "snapshot_at":datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}

def skills():
    inp={"type":"object","properties":{"maxResults":{"type":"integer","minimum":1,"maximum":1000,"default":1,"description":"Maximum Blockchain.com Stats records saved to the default dataset, 1 to 1000. The source returns one current snapshot row per run, so 1 is the useful default."}},"additionalProperties":False,"required":[]}
    out_fields=", ".join(NUMERIC_FIELDS+["source","scraped_at"])
    item={"type":"object","description":f"One Blockchain.com Stats snapshot row with fields {out_fields}. Missing values are null."}
    out={"type":"object","properties":{"skill":{"type":"string"},"input":{"type":"object"},"count":{"type":"integer"},"items":{"type":"array","items":item},"runId":{"type":"string"},"datasetId":{"type":"string"},"source":{"type":"string"}},"required":["skill","input","count","items","runId","datasetId","source"]}
    return [
      {"id":SKILL_SEARCH_ID,"name":"Get the current Blockchain.com Stats snapshot (BTC price, hash rate, difficulty, miners revenue, transactions)","description":f"Run the public Blockchain Info Stats Scraper Apify Actor against https://api.blockchain.info/stats and return the current snapshot row: {out_fields}. Input maps to maxResults (1 to 1000, default 1). No login or API key is needed. A FAILED, ABORTED or TIMED-OUT Actor run ends the A2A task TASK_STATE_FAILED with the run message.","tags":["bitcoin","blockchain","crypto","market-price","hash-rate","difficulty","miners-revenue","blockchain-info","apify","web-scraping"],"examples":["Get the current Bitcoin stats, maxResults 1",'{"maxResults": 1}',"Fetch Blockchain.com stats"],"inputModes":["application/json","text/plain"],"outputModes":["application/json","text/plain"],"_input":inp,"_output":out},
      {"id":SKILL_SUMMARY_ID,"name":"Summarize Blockchain.com Stats (numeric aggregates over returned rows)","description":"Run the same stats fetch and return deterministic aggregates computed only from returned rows: row_count, per-field count/min/max/mean/sum for every numeric field, field coverage counts, and the mean market_price_usd. No figure is estimated; missing values stay null.","tags":["bitcoin","blockchain","crypto","statistics","hash-rate","miners-revenue","apify"],"examples":["Summarize current Bitcoin stats",'{"skill": "blockchain.stats_summary", "maxResults": 1}',"Bitcoin stats summary"],"inputModes":["application/json","text/plain"],"outputModes":["application/json","text/plain"],"_input":inp,"_output":out}]

def build(base_url):
    actor=fetch_actor(); snap=snapshot(actor); base=base_url.rstrip("/")
    common={"name":actor.get("title"),"description":actor.get("description"),"version":snap["version"]}
    sk=skills()
    card={**common,"supportedInterfaces":[{"url":base+"/a2a","protocolBinding":"JSONRPC","protocolVersion":"1.0"}],
          "provider":{"organization":ACTOR_OWNER,"url":f"https://apify.com/{ACTOR_OWNER}"},
          "documentationUrl":ACTOR_PRODUCT_URL,"capabilities":{"streaming":False,"pushNotifications":False,"extendedAgentCard":False},
          "defaultInputModes":["application/json","text/plain"],"defaultOutputModes":["application/json","text/plain"],
          "skills":[{k:v for k,v in s.items() if not k.startswith("_")} for s in sk]}
    if actor.get("iconUrl"): card["iconUrl"]=actor["iconUrl"]
    catalog=[{**common,"url":base+"/a2a","agent_card_url":base+"/.well-known/agent-card.json",
              "capabilities":[{"name":s["id"].split(".",1)[1],"description":s["description"],"input_schema":s["_input"],"output_schema":s["_output"]} for s in sk]}]
    return snap, card, catalog

def write_files(base_url):
    snap,card,catalog=build(base_url)
    (ROOT/"data").mkdir(exist_ok=True)
    (ROOT/"data"/"blockchain-info-stats-scraper-actor.json").write_text(json.dumps(snap,indent=2)+"\n")
    (ROOT/"agent-card.json").write_text(json.dumps(card,indent=2)+"\n")
    (ROOT/"agents.json").write_text(json.dumps(catalog,indent=2)+"\n")
    return snap

def check(base_url):
    snap,card,catalog=build(base_url)
    cur=json.loads((ROOT/"agent-card.json").read_text()); curs=json.loads((ROOT/"data"/"blockchain-info-stats-scraper-actor.json").read_text())
    drift=[]
    if curs.get("title")!=snap["title"] or curs.get("description")!=snap["description"] or curs.get("version")!=snap["version"]: drift.append("snapshot title/description/version")
    if curs.get("pricing")!=snap["pricing"]: drift.append("pricing")
    if [s["id"] for s in cur.get("skills",[])]!=[SKILL_SEARCH_ID,SKILL_SUMMARY_ID]: drift.append("skills")
    if drift: raise SystemExit("drift: "+", ".join(drift))
    return snap

def main():
    ap=argparse.ArgumentParser(); g=ap.add_mutually_exclusive_group(required=True); g.add_argument("--write",action="store_true"); g.add_argument("--check",action="store_true")
    ap.add_argument("--base-url",default=os.environ.get("A2A_PUBLIC_URL",DEFAULT_BASE_URL)); a=ap.parse_args()
    if a.write: s=write_files(a.base_url); print(f"wrote card v{s['version']} for {s['title']}")
    else: s=check(a.base_url); print(f"check ok: {s['title']} v{s['version']}, pricing unchanged")
if __name__=="__main__": main()
