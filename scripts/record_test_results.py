"""Run tests and save the real unittest summary for submission evidence."""
import io
import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'results/unit_tests.txt').write_text(stream.getvalue(),encoding='utf-8')
    (ROOT/'results/unit_tests.json').write_text(json.dumps({'tests_run':result.testsRun,'failures':len(result.failures),
        'errors':len(result.errors),'successful':result.wasSuccessful()},indent=2),encoding='utf-8')
    print(stream.getvalue());sys.exit(not result.wasSuccessful())
