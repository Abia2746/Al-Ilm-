import unittest
from unittest.mock import patch
from github_connection import connection_action, STATE

BASE="a"*40
TREE="b"*40
BLOB="c"*40
COMMIT="d"*40
REPO="example/demo"

class GitHubConnectionTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict("os.environ",{"ALILM_GITHUB_APP_CLIENT_ID":"Iv1_example12345"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.session={STATE:{"token":"ghu_mock","login":"example","repo":REPO,"expires":9999}}
        self.calls=[]
    def call(self,path,**kwargs):
        self.calls.append((path,kwargs.get("method","GET"),kwargs.get("payload")))
        if path.endswith("/commits/main"):
            return {"sha":BASE,"commit":{"tree":{"sha":TREE}}}
        if "/git/trees/" in path:
            return {"tree":[{"path":"main.py","type":"blob","mode":"100644","sha":BLOB}]}
        if "/contents/" in path and kwargs.get("method")=="PUT":
            return {"commit":{"sha":COMMIT}}
        if "/contents/" in path:
            return {"type":"file","encoding":"base64","sha":BLOB,"size":9,"content":"cHJpbnQoMSkK"}
        if path.endswith("/git/refs"):
            return {}
        if path.endswith("/pulls"):
            return {"number":42}
        return {"private":False,"permissions":{"push":True},"default_branch":"main"}
    def action(self,payload):
        return connection_action(self.session,payload,self.call,lambda:100)
    def test_no_approval_no_write(self):
        with self.assertRaises(ValueError):
            self.action({"action":"publish","approve":True,"plan_id":"invalid"})
        self.assertEqual(self.calls,[])
    def test_review_then_publish_branch_only(self):
        plan=self.action({"action":"prepare","repo":REPO,"path":"main.py","base":BASE,"revised":"print(2)\n"})
        self.assertIn("-print(1)\n+print(2)\n",plan["patch"])
        self.assertTrue(all(m=="GET" for _,m,_ in self.calls))
        with self.assertRaises(ValueError):
            self.action({"action":"publish","plan_id":plan["plan_id"],"approve":False})
        result=self.action({"action":"publish","plan_id":plan["plan_id"],"approve":True})
        self.assertEqual(result["commit"],COMMIT)
        put=next(p for _,m,p in self.calls if m=="PUT")
        self.assertTrue(put["branch"].startswith("al-ilm/review-"))
        self.assertNotEqual(put["branch"],"main")
        with self.assertRaises(ValueError):
            self.action({"action":"publish","plan_id":plan["plan_id"],"approve":True})
    def test_repository_scope_and_disconnect(self):
        with self.assertRaises(ValueError):
            self.action({"action":"prepare","repo":"other/demo","path":"main.py","base":BASE,"revised":"pass\n"})
        self.assertEqual(self.calls,[])
        self.action({"action":"disconnect"})
        self.assertNotIn(STATE,self.session)
        self.assertFalse(self.action({"action":"status"})["connected"])
    def test_device_poll_never_returns_token(self):
        self.session.clear()
        self.session[STATE]={"device":"mock_device","expires":500,"next_poll":0,"interval":5}
        def call(path,**kwargs):
            if path=="/user":
                return {"login":"example"}
            return {"access_token":"ghu_mock","expires_in":1000}
        result=connection_action(self.session,{"action":"poll"},call,lambda:100)
        self.assertTrue(result["connected"])
        self.assertNotIn("token",result)
        self.assertEqual(self.session[STATE]["token"],"ghu_mock")

if __name__=="__main__":
    unittest.main()
