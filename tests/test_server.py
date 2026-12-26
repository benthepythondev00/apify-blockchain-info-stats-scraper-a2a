import http.server, json, pathlib, sys, threading, time, unittest, urllib.error, urllib.parse, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"scripts"))
import generate_card, server  # noqa
PRODUCT_URL="https://apify.com/benthepythondev/blockchain-info-stats-scraper"
SCRAPED="2026-12-26T10:05:00+00:00"
FIXTURE_ROWS=[
 {"market_price_usd":48005.02,"hash_rate":13389579094.479506,"total_fees_btc":-625000000,"n_btc_mined":625000000,"n_tx":12984,"n_blocks_mined":2,"minutes_between_blocks":8.0,"totalbc":2012439062500000,"n_blocks_total":979805,"estimated_transaction_volume_usd":14904131.48475163,"blocks_size":3210261,"miners_revenue_usd":0.0,"nextretarget":981791,"difficulty":134676186573113,"estimated_btc_sent":31047026925,"miners_revenue_btc":0,"total_btc_sent":512806515705,"trade_volume_btc":3700.93,"trade_volume_usd":177663218.6686,"timestamp":1797158338000,"source":"Blockchain.com Stats","scraped_at":SCRAPED},
 {"market_price_usd":47990.0,"hash_rate":13000000000.0,"total_fees_btc":None,"n_btc_mined":625000000,"n_tx":11000,"n_blocks_mined":2,"minutes_between_blocks":10.0,"totalbc":2012439062500000,"n_blocks_total":979807,"estimated_transaction_volume_usd":None,"blocks_size":3000000,"miners_revenue_usd":100.0,"nextretarget":981791,"difficulty":134676186573113,"estimated_btc_sent":None,"miners_revenue_btc":0,"total_btc_sent":512806515705,"trade_volume_btc":None,"trade_volume_usd":170000000.0,"timestamp":1797158400000,"source":"Blockchain.com Stats","scraped_at":SCRAPED}]
NO_RESULTS=[{"status":"no_results","message":"The run finished and found no results for this input."}]
class MockApify(http.server.ThreadingHTTPServer):
    daemon_threads=True; allow_reuse_address=True
    def __init__(self,addr):
        super().__init__(addr,MockHandler); self.lock=threading.Lock(); self.actor_inputs=[]; self.runs={}; self.counter=0; self.token="test-token"; self.aborts=[]
class MockHandler(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(self,*a): return
    def _send(self,st,p):
        b=json.dumps(p).encode(); self.send_response(st); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def _auth(self): return urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("token",[""])[0]==self.server.token
    def do_POST(self):
        if not self._auth(): return self._send(401,{})
        path=urllib.parse.urlparse(self.path).path; ln=int(self.headers.get("Content-Length") or 0)
        body=json.loads(self.rfile.read(ln).decode()) if ln else {}
        mr=body.get("maxResults")
        if path=="/v2/acts/benthepythondev~blockchain-info-stats-scraper/runs":
            with self.server.lock:
                self.server.counter+=1; rid=f"run-{self.server.counter}"
                run={"id":rid,"status":"RUNNING","defaultDatasetId":f"ds-{rid}","statusMessage":None,
                     "marker":mr==998,"slow":mr==997,"failed":mr==999}
                if mr==999: run["status"]="FAILED"; run["statusMessage"]="Blockchain.com Stats did not return a usable response after retries."
                self.server.runs[rid]=run; self.server.actor_inputs.append(body)
            return self._send(200,{"data":run})
        if path.startswith("/v2/actor-runs/") and path.endswith("/abort"):
            rid=path.split("/")[3]
            with self.server.lock:
                if rid in self.server.runs: self.server.runs[rid]["status"]="ABORTED"
                self.server.aborts.append(rid)
            return self._send(200,{"data":self.server.runs.get(rid,{})})
        return self._send(404,{})
    def do_GET(self):
        if not self._auth(): return self._send(401,{})
        path=urllib.parse.urlparse(self.path).path
        if path.startswith("/v2/actor-runs/"):
            rid=path.split("/")[3]
            with self.server.lock:
                run=self.server.runs.get(rid)
                if not run: return self._send(404,{})
                if run["status"]=="RUNNING" and not run.get("slow"): run["status"]="SUCCEEDED"
                payload={"id":run["id"],"status":run["status"],"defaultDatasetId":run["defaultDatasetId"],"statusMessage":run.get("statusMessage")}
            return self._send(200,{"data":payload})
        if path.startswith("/v2/datasets/") and path.endswith("/items"):
            did=path.split("/")[3]
            run=next((r for r in self.server.runs.values() if r.get("defaultDatasetId")==did),None)
            if run and run.get("marker"): return self._send(200,NO_RESULTS)
            return self._send(200,FIXTURE_ROWS)
        return self._send(404,{})
def req(url,method="GET",payload=None,headers=None):
    h={"X-IE-Probe":"1"}; data=None
    if payload is not None: data=json.dumps(payload).encode(); h["Content-Type"]="application/json"
    if headers: h.update(headers)
    r=urllib.request.Request(url,data=data,method=method,headers=h)
    try:
        with urllib.request.urlopen(r,timeout=20) as resp: return resp.status,resp.headers,resp.read()
    except urllib.error.HTTPError as e: return e.code,e.headers,e.read()
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock=MockApify(("127.0.0.1",0)); threading.Thread(target=cls.mock.serve_forever,daemon=True).start()
        client=server.ApifyClient(token="test-token",base_url=f"http://127.0.0.1:{cls.mock.server_address[1]}",actor="benthepythondev~blockchain-info-stats-scraper",timeout=5,poll_interval=0.01)
        cls.httpd=server.create_server("127.0.0.1",0,client=client,public_url="",bearer_token="")
        cls.base=f"http://127.0.0.1:{cls.httpd.server_address[1]}"; threading.Thread(target=cls.httpd.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close(); cls.mock.shutdown(); cls.mock.server_close()
    def rpc(self,method,params=None,headers=None,idd=1):
        st,_,b=req(self.base+"/a2a","POST",{"jsonrpc":"2.0","id":idd,"method":method,"params":params or {}},headers); self.assertEqual(st,200); return json.loads(b)
    def send(self,data=None,text=None,headers=None):
        parts=[]
        if data is not None: parts.append({"data":data})
        if text is not None: parts.append({"text":text})
        return self.rpc("SendMessage",{"message":{"messageId":"m"+str(time.time_ns()),"role":"ROLE_USER","parts":parts}},headers)["result"]["task"]
    def test_unit_input_and_summary(self):
        self.assertEqual(server.build_actor_input({}),{"maxResults":1})
        self.assertEqual(server.build_actor_input({"maxResults":"3"}),{"maxResults":3})
        with self.assertRaises(server.InvalidParams): server.build_actor_input({"keyword":"x"})
        with self.assertRaises(server.InvalidParams): server.build_actor_input({"maxResults":0})
        s=server.summarize_stats(FIXTURE_ROWS)
        self.assertEqual(s["row_count"],2); self.assertEqual(s["numeric"]["market_price_usd"]["count"],2)
        self.assertAlmostEqual(s["market_price_usd"],(48005.02+47990.0)/2,places=4)
        self.assertEqual(s["field_coverage"]["total_fees_btc"],1)
    def test_card_and_agents(self):
        st,hd,b=req(self.base+"/.well-known/agent-card.json"); self.assertEqual(st,200); card=json.loads(b)
        self.assertEqual(card["supportedInterfaces"][0]["url"],self.base+"/a2a")
        self.assertEqual({x["id"] for x in card["skills"]},{"blockchain.get_stats","blockchain.stats_summary"})
        self.assertEqual(card["documentationUrl"],PRODUCT_URL)
        st,_,b=req(self.base+"/.well-known/agents.json"); cat=json.loads(b); self.assertEqual(len(cat),1); self.assertEqual(len(cat[0]["capabilities"]),2)
        st,_,b=req(self.base+"/health"); self.assertEqual(json.loads(b)["status"],"healthy")
    def test_get_stats(self):
        t=self.send({"maxResults":1}); self.assertEqual(t["status"]["state"],"TASK_STATE_COMPLETED")
        d=t["artifacts"][0]["parts"][0]["data"]; self.assertEqual(d["count"],2); self.assertEqual(d["items"][0]["market_price_usd"],48005.02)
        self.assertEqual(self.mock.actor_inputs[-1],{"maxResults":1})
    def test_summary_skill(self):
        t=self.send({"skill":"blockchain.stats_summary","maxResults":1}); d=t["artifacts"][0]["parts"][0]["data"]
        self.assertEqual(d["summary"]["row_count"],2); self.assertIn("47997.51",t["artifacts"][0]["parts"][1]["text"])
    def test_text_intent(self):
        t=self.send(text="Get the current Bitcoin stats, maxResults 5"); self.assertEqual(t["status"]["state"],"TASK_STATE_COMPLETED")
        self.assertEqual(self.mock.actor_inputs[-1],{"maxResults":5})
        t2=self.send(text="Summarize Blockchain.com stats"); self.assertEqual(t2["artifacts"][0]["parts"][0]["data"]["skill"],"blockchain.stats_summary")
    def test_unknown_field_rejected(self):
        r=self.rpc("SendMessage",{"message":{"messageId":"x","role":"ROLE_USER","parts":[{"data":{"keyword":"btc"}}]}})
        self.assertEqual(r["error"]["code"],-32602)
    def test_failed_run(self):
        t=self.send({"maxResults":999}); self.assertEqual(t["status"]["state"],"TASK_STATE_FAILED")
    def test_marker_run(self):
        t=self.send({"maxResults":998}); d=t["artifacts"][0]["parts"][0]["data"]; self.assertEqual(d["count"],0); self.assertIn("no results",d.get("note",""))
    def test_get_and_list_task(self):
        t=self.send({"maxResults":1}); tid=t["id"]
        r=self.rpc("GetTask",{"id":tid}); self.assertEqual(r["result"]["id"],tid)
        r2=self.rpc("ListTasks",{}); self.assertTrue(any(x["id"]==tid for x in r2["result"]["tasks"]))
    def test_cancel_slow(self):
        parts=[{"data":{"maxResults":997}}]
        r=self.rpc("SendMessage",{"message":{"messageId":"slow1","role":"ROLE_USER","parts":parts},"configuration":{"returnImmediately":True}})
        tid=r["result"]["task"]["id"]
        r2=self.rpc("CancelTask",{"id":tid})
        self.assertEqual(r2["result"]["status"]["state"],"TASK_STATE_CANCELED")
    def test_bearer(self):
        client=server.ApifyClient(token="test-token",base_url=f"http://127.0.0.1:{self.mock.server_address[1]}",actor="benthepythondev~blockchain-info-stats-scraper",timeout=5,poll_interval=0.01)
        httpd=server.create_server("127.0.0.1",0,client=client,public_url="",bearer_token="secret123")
        threading.Thread(target=httpd.serve_forever,daemon=True).start()
        try:
            base=f"http://127.0.0.1:{httpd.server_address[1]}"
            st,_,_=req(base+"/a2a","POST",{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":{"message":{"messageId":"a","role":"ROLE_USER","parts":[{"data":{"maxResults":1}}]}}})
            self.assertEqual(st,401)
            st,_,b=req(base+"/a2a","POST",{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":{"message":{"messageId":"a","role":"ROLE_USER","parts":[{"data":{"maxResults":1}}]}}},{"Authorization":"Bearer secret123"})
            self.assertEqual(st,200)
        finally: httpd.shutdown(); httpd.server_close()
    def test_generator_files_match(self):
        card=json.loads((ROOT/"agent-card.json").read_text()); snap=json.loads((ROOT/"data"/"blockchain-info-stats-scraper-actor.json").read_text())
        self.assertEqual(card["name"],snap["title"]); self.assertEqual(card["documentationUrl"],PRODUCT_URL)
if __name__=="__main__": unittest.main()
