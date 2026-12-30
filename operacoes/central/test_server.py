import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from .store import Store
from .server import make_server


class ServiceDeskTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.now = 1700000000
        self.path = Path(self.temp.name) / "desk.db"
        self.store = Store(self.path, lambda: self.now)
        self.server = make_server(self.store, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.shutdown)
        self.base = "http://127.0.0.1:"+str(self.server.server_port)
        self.asset = dict(code="NB-001", team="Vendas", kind="Notebook")
        self.ticket = dict(title="Wi-Fi intermitente", requester="Pessoa fictícia", description="Conexão cai ao iniciar reunião", asset="NB-001", category="Redes", priority="P1")

    def shutdown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def call(self, path, payload=None, expect=200, headers=None):
        headers = headers or {}
        if payload is not None:
            headers = {"Content-Type":"application/json", **headers}
        request = Request(self.base+path, data=None if payload is None else json.dumps(payload).encode(), headers=headers)
        try:
            response = urlopen(request, timeout=4)
        except HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.code, expect)
            if response.headers.get_content_type() == "application/json":
                return json.load(response)
            return response.read()

    def create(self, **overrides):
        self.call("/api/assets", self.asset, 201)
        return self.call("/api/tickets",{**self.ticket,**overrides},201)

    def action(self, ticket, action, actor="Ana", note="Teste confirmado", expect=200):
        return self.call(f"/api/tickets/{ticket['id']}/events",dict(actor=actor,action=action,note=note),expect)

    def test_complete_incident_and_persistence(self):
        ticket = self.create()
        self.assertEqual(ticket["deadline"]-ticket["opened"],7200)
        self.action(ticket,"resolve",expect=409)
        self.action(ticket,"assume")
        self.action(ticket,"assume",expect=409)
        self.action(ticket,"note",note="Gateway testado")
        self.action(ticket,"resolve",actor="Outro",expect=409)
        self.now += 2000
        closed = self.action(ticket,"resolve")
        self.assertEqual(closed["state"],"Resolvido")
        self.assertEqual(len(closed["events"]),4)
        self.assertEqual(self.call("/api/metrics")["sla"],100)
        self.assertEqual(Store(self.path).detail(ticket["id"]),closed)
        self.action(ticket,"note",expect=409)

    def test_overdue_and_boundary(self):
        ticket=self.create()
        self.now+=7200
        self.assertEqual(len(self.call("/api/tickets?overdue=1")),0)
        self.now+=1
        self.assertEqual(self.call("/api/metrics")["overdue"],1)
        self.assertEqual(len(self.call("/api/tickets?overdue=1")),1)
        self.action(ticket,"assume")
        self.action(ticket,"resolve")
        self.assertEqual(self.call("/api/metrics")["sla"],0)

    def test_asset_transfer_and_conflicts(self):
        self.create()
        self.call("/api/assets",self.asset,409)
        self.call("/api/assets/NB-001/move",dict(team="RH",actor="Ana"))
        self.assertEqual(self.call("/api/assets")[0]["pending"],1)
        self.assertEqual(self.call("/api/movements")[0]["previous"],"Vendas")
        self.call("/api/assets/NB-001/move",dict(team="RH",actor="Ana"),409)
        self.call("/api/assets/UNKNOWN/move",dict(team="RH",actor="Ana"),404)

    def test_validation_search_and_csv(self):
        self.create(title="=SOMA(1,2)")
        self.call("/api/tickets",{**self.ticket,"priority":[]},400)
        self.call("/api/tickets",{**self.ticket,"asset":"MISSING"},404)
        self.call("/api/tickets",{**self.ticket,"title":" "},400)
        self.assertEqual(len(self.call("/api/tickets?q=SOMA")),1)
        self.assertEqual(len(self.call("/api/tickets?q=%25")),0)
        self.assertIn("'=SOMA".encode(),self.call("/api/tickets.csv"))
        self.assertIsNone(self.call("/api/metrics")["sla"])

    def test_static_and_host_guard(self):
        self.assertIn(b"Turno",self.call("/"))
        self.assertIn(b"fetch",self.call("/app.js"))
        self.assertIn(b"metric",self.call("/style.css"))
        self.call("/api/tickets",expect=403,headers={"Host":"evil.example"})
        self.call("/api/assets",self.asset,400,headers={"Origin":"http://evil.example"})
        self.call("/not-found",expect=404)

    def test_two_simultaneous_assignments(self):
        ticket=self.create()
        barrier=threading.Barrier(2)
        outcomes=[]
        def claim(actor):
            barrier.wait()
            try:
                result=self.store.transition(ticket["id"],dict(actor=actor,action="assume",note="Assumido"))
                outcomes.append(result["owner"])
            except ValueError:
                outcomes.append("conflito")
        threads=[threading.Thread(target=claim,args=(actor,)) for actor in ("Ana","Bruno")]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(outcomes.count("conflito"),1)
        self.assertEqual(len(self.store.detail(ticket["id"])["events"]),2)


if __name__ == "__main__":
    unittest.main()
