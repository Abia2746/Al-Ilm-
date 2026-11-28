import unittest
from unittest.mock import patch
from github_connection import STATE
import github_resume as resume

A="a"*64
B="b"*64

class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.cache=patch.object(resume,"_SESSIONS",{})
        self.cache.start()
        self.addCleanup(self.cache.stop)
        self.clock=100
    def dispatch(self, session, payload):
        state=session.get(STATE,{})
        action=payload["action"]
        if action=="login":
            session[STATE]={"token":"test-only","login":"owner","repo":"owner/example","expires":self.clock+60}
        if action=="disconnect":
            session.pop(STATE,None)
        return {"connected":bool(session.get(STATE,{}).get("token")),"repo":session.get(STATE,{}).get("repo","")}
    def invoke(self,session,action,handle=A):
        return resume.resumable_connection(session,{"action":action,"resume_handle":handle},self.dispatch,lambda:self.clock)
    def test_resume_after_websocket_reset(self):
        first={}
        self.invoke(first,"login")
        self.assertNotIn(STATE,first)
        self.assertEqual(self.invoke({},"status")["repo"],"owner/example")
    def test_tab_isolation(self):
        self.invoke({},"login")
        self.assertFalse(self.invoke({},"status",B)["connected"])
    def test_disconnect_revokes_cached_session(self):
        first={}
        self.invoke(first,"login")
        self.invoke({},"disconnect")
        self.assertFalse(self.invoke(first,"status")["connected"])
    def test_expiry(self):
        self.invoke({},"login")
        self.clock+=61
        self.assertFalse(self.invoke({},"status")["connected"])
    def test_migrate_existing_live_session(self):
        first={STATE:{"token":"test-only","login":"owner","repo":"owner/example","expires":160}}
        self.assertTrue(self.invoke(first,"status")["connected"])
        self.assertTrue(self.invoke({},"status")["connected"])
    def test_invalid_handle(self):
        with self.assertRaises(ValueError):
            self.invoke({},"status","not-a-handle")
if __name__=="__main__":
    unittest.main()
