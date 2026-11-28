import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw, ImageFont
from coding import git, propose
from media import ocr,visual_chat


def sample():
    img=Image.new('RGB',(600,100),'white')
    ImageDraw.Draw(img).text((15,15),'Memory and recall',fill='black',font=ImageFont.truetype('DejaVuSans.ttf',40))
    f=io.BytesIO();img.save(f,'PNG');return f.getvalue()


class MediaCoding(unittest.TestCase):
    def test_real_ocr(self):
        self.assertIn('Memory and recall',ocr(sample()))
    def test_vision_image_in_last_message(self):
        def infer(path,body):
            if path=='show':return {'capabilities':['vision']}
            self.assertTrue(body['messages'][-1]['images'][0])
            return {'message':{'content':'fixture'}}
        self.assertEqual(visual_chat(sample(),[{'role':'user','content':'Describe'}],[(1,'local')],infer)['text'],'fixture')
    def test_remote_vision_refused(self):
        with self.assertRaises(ValueError):
            visual_chat(sample(),[],[(1,'local')],lambda *args:{'capabilities':['vision'],'remote_host':'remote.example'})
    def test_patch_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            git(d,'init','-q');git(d,'remote','add','origin','https://github.com/Abia2746/Al-Ilm-.git')
            f=Path(d)/'README.md';f.write_text('before\n');git(d,'add','README.md')
            with patch('coding.models',return_value=[(10,'local')]),patch('coding.ollama',side_effect=[{}, {'message':{'content':json.dumps({'replacement':'after\n'})}}]):
                result=propose(d,'README.md','update')
            self.assertIn('+after',result);self.assertEqual(f.read_text(),'before\n')
            git(d,'remote','set-url','origin','https://example.org/unrelated')
            with self.assertRaises(ValueError):propose(d,'README.md','update')
