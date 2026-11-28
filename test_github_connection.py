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


    def test_repository_picker_only_lists_authorized_writable_public_repositories(self):
        def call(path,**kwargs):
            if path.startswith("/user/installations?"):
                return {"installations":[{"id":1,"permissions":{"contents":"write","pull_requests":"write"}},{"id":2,"permissions":{"contents":"read","pull_requests":"write"}}]}
            if path.startswith("/user/installations/1/repositories?"):
                return {"repositories":[{"full_name":"example/demo","permissions":{"push":True}},{"full_name":"example/private","private":True,"permissions":{"push":True}},{"full_name":"example/readonly","permissions":{"push":False}}]}
            raise AssertionError(path)
        result=connection_action(self.session,{"action":"repositories"},call,lambda:100)
        self.assertEqual(result["repositories"],[{"name":"example/demo","installation":1}])

    def test_browser_authorization_is_one_time_and_session_bound(self):
        from github_connection import accept_web_callback
        with patch.dict("os.environ",{"ALILM_GITHUB_APP_CLIENT_SECRET":"mock-only"}):
            self.session.clear()
            start=self.action({"action":"start"})
            self.assertEqual(start["flow"],"web")
            nonce=self.session[STATE]["web_state"]
            self.assertIn("code_challenge_method=S256",start["authorization_url"])
            self.assertFalse(accept_web_callback("x"*43,"fake_code_123",now=lambda:101))
            self.assertTrue(accept_web_callback(nonce,"fake_code_123",now=lambda:101))
            self.assertFalse(accept_web_callback(nonce,"second_code_123",now=lambda:102))
            def exchange(path,**kwargs):
                if path=="/login/oauth/access_token":
                    self.assertEqual(kwargs["payload"]["code"],"fake_code_123")
                    self.assertIn("code_verifier",kwargs["payload"])
                    return {"access_token":"ghu_mock","expires_in":1000}
                return {"login":"example"}
            self.assertRaises(ValueError,connection_action,{},{"action":"poll"},exchange,lambda:106)
            result=connection_action(self.session,{"action":"poll"},exchange,lambda:106)
            self.assertTrue(result["connected"])
            self.assertNotIn("token",result)

if __name__=="__main__":
    unittest.main()
