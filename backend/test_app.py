"""Functional and race-condition tests against the actual HTTP handler."""
import concurrent.futures
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
import app

class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        app.DB_PATH = Path(cls.tmp.name) / "test.sqlite"
        cls.server = app.Server(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)
        app.initialize()
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.tmp.cleanup()

    def setUp(self):
        with app.connect() as c:
            c.execute("DELETE FROM expenses")
            c.execute("DELETE FROM donations")

    def req(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base+path, data=data, method=method,
                                     headers={"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.load(r), r.headers
        except urllib.error.HTTPError as e:
            return e.code, json.load(e), e.headers

    def donation(self, amount=100000, fund=1, name="Donatur Uji"):
        return {"donor":name, "amount":amount, "fund_id":fund, "date":"2026-12-22","note":"Data pengujian"}

    def expense(self, amount=25000, fund=1):
        return {"purpose":"Beras", "amount":amount, "fund_id":fund, "date":"2026-12-22","note":""}

    def post_id(self, entity, data):
        status, body, _ = self.req("POST","/"+entity,data)
        self.assertEqual(status,201,body)
        return body["item"]["id"]

    def test_health_and_identity(self):
        status, body, headers = self.req("GET","/health")
        self.assertEqual(status,200)
        self.assertEqual(body["status"],"healthy")
        self.assertEqual(body["served_by_container_id"],headers["X-Handled-By"])

    def test_complete_crud(self):
        d = self.post_id("donations",self.donation())
        e = self.post_id("expenses",self.expense())
        self.assertEqual(self.req("GET",f"/donations/{d}")[1]["item"]["amount"],100000)
        self.assertEqual(self.req("GET","/expenses")[1]["items"][0]["id"],e)
        self.assertEqual(self.req("GET","/summary")[1]["balance"],75000)
        self.assertEqual(self.req("PUT",f"/donations/{d}",self.donation(150000))[0],200)
        self.assertEqual(self.req("PATCH",f"/expenses/{e}",{"amount":30000})[0],200)
        self.assertEqual(self.req("GET","/summary")[1]["balance"],120000)
        self.assertEqual(self.req("DELETE",f"/expenses/{e}")[0],200)
        self.assertEqual(self.req("DELETE",f"/donations/{d}")[0],200)
        self.assertEqual(self.req("GET","/summary")[1]["balance"],0)
        self.assertEqual(self.req("GET",f"/donations/{d}")[0],404)

    def test_invalid_input(self):
        for update in [{"amount":0},{"amount":-5},{"amount":12.5},{"amount":True},{"amount":"500"},
                       {"fund_id":99},{"date":"2026-02-30"},{"donor":" "},{"note":"x"*501}]:
            with self.subTest(update=update):
                self.assertEqual(self.req("POST","/donations",{**self.donation(),**update})[0],400)
        self.assertEqual(self.req("POST","/expenses",self.expense())[0],400)

    def test_overspending_and_fund_isolation(self):
        d=self.post_id("donations",self.donation(100000))
        self.assertEqual(self.req("POST","/expenses",self.expense(10000,2))[0],400)
        e=self.post_id("expenses",self.expense(90000))
        self.assertEqual(self.req("DELETE",f"/donations/{d}")[0],400)
        self.assertEqual(self.req("PUT",f"/donations/{d}",self.donation(80000))[0],400)
        self.assertEqual(self.req("PUT",f"/expenses/{e}",self.expense(110000))[0],400)
        self.assertEqual(self.req("GET","/summary")[1]["balance"],10000)

    def test_concurrent_expenses(self):
        self.post_id("donations",self.donation(100000))
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _: self.req("POST","/expenses",self.expense(80000))[0],range(2)))
        self.assertEqual(sorted(results),[201,400])
        self.assertEqual(self.req("GET","/summary")[1]["balance"],20000)

    def test_reinitialize_preserves_data(self):
        d=self.post_id("donations",self.donation())
        app.initialize()
        self.assertEqual(self.req("GET",f"/donations/{d}")[1]["item"]["amount"],100000)

    def test_unknown_and_method(self):
        self.assertEqual(self.req("GET","/nope")[0],404)
        self.assertEqual(self.req("PUT","/donations/999999",self.donation())[0],404)
        self.assertEqual(self.req("POST","/donations/1",self.donation())[0],405)
        self.assertEqual(self.req("GET","/api/health")[0],200)

if __name__ == "__main__":
    unittest.main(verbosity=2)
