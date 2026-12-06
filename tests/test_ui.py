"""Actual Streamlit widget interactions using AppTest."""
import os
from pathlib import Path
import tempfile
import unittest
import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]


class UITests(unittest.TestCase):
    def test_invalid_project_input_is_shown_and_does_not_crash(self):
        with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{'DB_PATH':str(Path(temp)/'ui.sqlite3')}):
            app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=20).run()
            app.text_area[0].input('{not json').run()
            app.button(key='update_project').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.error)
            self.assertEqual(app.metric[0].value,'0 / 7')

    def test_valid_project_edit_and_version_switch(self):
        with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{'DB_PATH':str(Path(temp)/'ui.sqlite3')}):
            app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=20).run()
            raw=json.loads(app.text_area[0].value)
            raw['tasks']=[{'id':'only','subject':'OS','title':'單一單元','minutes':60,'deadline':max(raw['capacities'])}]
            app.text_area[0].input(json.dumps(raw,ensure_ascii=False)).run()
            app.button(key='update_project').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[0].value,'0 / 1')
            app.selectbox(key='version').select('作業二：基礎排程').run()
            app.selectbox(key='provider').select('規則排程（除錯）').run()
            app.button(key='generate').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.success)

    def test_generate_adopt_and_complete(self):
        with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{'DB_PATH':str(Path(temp)/'ui.sqlite3')}):
            app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=20).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[0].value,'0 / 7')
            self.assertEqual(app.selectbox(key='provider').value,'開源模型 Qwen3-0.6B')
            app.selectbox(key='provider').select('規則排程（除錯）').run()
            app.button(key='generate').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.success)
            app.button(key='adopt').click().run()
            self.assertFalse(app.exception)
            app.checkbox(key='done_os-1').check().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[0].value,'1 / 7')
            restarted=AppTest.from_file(str(ROOT/'app.py'),default_timeout=20).run()
            self.assertFalse(restarted.exception)
            self.assertEqual(restarted.metric[0].value,'1 / 7')


if __name__=='__main__':unittest.main()
