from contextlib import redirect_stdout, redirect_stderr
import io
import json
from unittest.mock import patch

from tests.helpers import FileTestCase
from tests.test_conjecture_refinement import RUNS
from tests.test_conjecture_search_service import ReplayOptimizer, inputs
from or_discovery.conjectures.refinement.cli import main


class RefinementCLITests(FileTestCase):
    def call(self,args):
        output=io.StringIO()
        with redirect_stdout(output),redirect_stderr(output): code=main(args)
        return code,output.getvalue()

    def test_run_show_verify_and_output_collision(self):
        args=['run','--search-run',str(RUNS['monotonicity']),'--registry-root',str(self.root/'registry'),
            '--output-root',str(self.root/'output')]
        with patch('or_discovery.conjectures.counterexample_search.search.DPOptimizer',return_value=ReplayOptimizer(inputs()[4])):
            code,text=self.call(args)
        self.assertEqual(code,0,text); result=json.loads(text)
        self.assertEqual(result['candidate']['version'],2)
        code,text=self.call(['verify','--run',result['regression_run_path']]); self.assertEqual(code,0,text)
        self.assertTrue(json.loads(text)['valid'])
        code,text=self.call(['show','--registry-root',str(self.root/'registry'),'--project-id',result['project_id'],
            '--conjecture-id',result['candidate']['conjecture_id'],'--version','2'])
        self.assertEqual(code,0,text); self.assertEqual(len(json.loads(text)['history']),2)
        self.assertEqual(self.call(args)[0],2)
