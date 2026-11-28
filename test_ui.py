"""Run with Playwright Python and system Chromium. Uses a temporary browser profile."""
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from server import Handler


class WorkspaceBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path=os.getenv('ALILM_CHROMIUM'), args=['--no-sandbox'])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.http.shutdown()
        cls.http.server_close()

    def setUp(self):
        self.page = self.browser.new_page(viewport={'width':768,'height':1024}, has_touch=True)
        self.page.goto('http://127.0.0.1:'+str(self.http.server_port))
        self.page.get_by_role('heading',name='Chat', exact=True).wait_for()

    def tearDown(self):
        self.page.close()

    def click(self, name):
        self.page.get_by_role('button',name=name,exact=True).click()

    def fill(self, name, value):
        self.page.get_by_label(name,exact=True).fill(value)

    def test_papers(self):
        self.click('Past papers')
        for name,value in [('Paper code and session','Example paper'),('Year','2025'),('Question paper text','01 Explain memory. [4 marks]'),('Corresponding mark scheme text','01 Credit relevant theory.')]:
            self.fill(name,value)
        self.click('Index paper')
        self.page.get_by_text('Practise and compare').click()
        self.page.get_by_text('View matched criteria').click()
        self.page.get_by_text('Credit relevant theory.',exact=True).wait_for()
        self.page.reload()
        self.click('Past papers')
        self.page.get_by_role('heading',name='Memory',exact=True).wait_for()
        self.fill('Filter by topic, year, marks or paper code','1999')
        self.assertEqual(self.page.locator('article').count(),0)

    def test_worker(self):
        self.click('Data analysis')
        self.fill('CSV with a header row','score,label\n1,a\n5,b')
        self.click('Analyse columns')
        self.page.get_by_role('cell',name='3',exact=True).wait_for()

    def test_recall_export(self):
        self.click('Active recall')
        self.fill('Question','Explain retrieval');self.fill('Reference answer','Accessing memory')
        self.click('Create card')
        self.page.get_by_text('Compare with reference').click();self.click('Recalled')
        self.page.get_by_text('0 due · 1 cards').wait_for()
        self.click('Artifacts')
        with self.page.expect_download() as download:
            self.click('Build recall app')
        self.assertIn('Accessing memory',download.value.path().read_text())

    def test_project_isolation_and_legacy(self):
        self.page.evaluate("localStorage.setItem('alilm-v1',JSON.stringify({notes:['Original note'],cards:[]}))")
        self.page.reload();self.click('Notebook')
        self.assertEqual(self.page.get_by_label('Note 1',exact=True).input_value(),'Original note')
        self.page.once('dialog',lambda d:d.accept('Revision'));self.click('New project')
        self.assertEqual(self.page.locator('article').count(),0)
        self.page.get_by_label('Project',exact=True).select_option('0')
        self.fill('Note 1','Edited');self.click('Save edit')
        self.page.reload();self.click('Notebook')
        self.assertEqual(self.page.get_by_label('Note 1').input_value(),'Edited')

    def test_chat_failure(self):
        self.page.route('**/api/chat',lambda r:r.fulfill(status=400,content_type='application/json',body='{"error":"No local model"}'))
        self.fill('Message','Hello');self.click('Send to local model')
        self.page.get_by_role('status').get_by_text('No local model').wait_for()
        self.assertEqual(self.page.get_by_label('Message',exact=True).input_value(),'Hello')

    def test_local_research(self):
        self.click('Source research');self.fill('Source title or URL','Lecture')
        self.fill('Source text','Introduction\nMemory is the topic.');self.click('Save source')
        self.fill('Search source passages','memory');self.click('Find evidence')
        self.page.get_by_text('Lecture · line 2',exact=True).wait_for()

    def test_responsive_width(self):
        for width in [390,768,1024]:
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'),width)
