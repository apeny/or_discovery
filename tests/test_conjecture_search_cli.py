"""Independent search CLI; old root CLI is untouched."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.test_conjecture_search_service import inputs, ReplayOptimizer
from or_discovery.storage import write_json_new
from or_discovery.conjectures.counterexample_search.cli import main


class SearchCLITests(FileTestCase):
    def call(self,argv):
        stream=io.StringIO()
        with redirect_stdout(stream),redirect_stderr(stream): code=main(argv)
        return code,stream.getvalue()

    def test_run_verify_show_and_immutable_collision(self):
        candidate,bundle,bundle_path,spec,record=inputs()
        cp=self.root/'inputs'/'candidate.json'; sp=self.root/'inputs'/'spec.json'
        write_json_new(cp,candidate); write_json_new(sp,spec)
        args=['run','--candidate',str(cp),'--bundle',str(bundle_path),'--search-spec',str(sp),'--output-root',str(self.root/'new-run')]
        with patch('or_discovery.conjectures.counterexample_search.search.DPOptimizer',return_value=ReplayOptimizer(record)):
            code,text=self.call(args)
        self.assertEqual(code,0,text); result=json.loads(text)
        code,text=self.call(['verify','--run',result['run_path']]); self.assertEqual(code,0,text)
        self.assertTrue(json.loads(text)['valid'])
        code,text=self.call(['show','--run',result['run_path']]); self.assertEqual(code,0,text)
        self.assertEqual(json.loads(text)['search_status'],'witness_validated')
        witness=json.loads(text)['payload']['witness_refs'][0]['path']
        code,text=self.call(['show','--witness',witness]); self.assertEqual(code,0,text)
        self.assertIn('initial_violations',json.loads(text)['payload']['verification'])
        code,text=self.call(args); self.assertEqual(code,2,text)
        with open(witness,'ab') as output: output.write(b' ')
        code,text=self.call(['verify','--run',result['run_path']]); self.assertEqual(code,2,text)
        self.assertFalse(json.loads(text)['valid'])
