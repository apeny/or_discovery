"""Offline verification of documentation, complete CLI help and runnable examples."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote,urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent

def save(name,data):
    with (OUT/name).open('x',encoding='utf-8') as stream: json.dump(data,stream,ensure_ascii=False,indent=2); stream.write('\n')

def fences(text):
    result=[]; opened=None; content=[]
    for number,line in enumerate(text.splitlines(),1):
        if line.startswith('```'):
            if opened is None: opened=(line[3:].strip(),number); content=[]
            else: result.append((opened[0],opened[1],'\n'.join(content))); opened=None
        elif opened is not None: content.append(line)
    if opened: raise ValueError('Unclosed fence')
    return result

def links(paths,*,allow_pending_audit=False):
    result=[]; broken=[]
    for path in paths:
        body=re.sub(r'^```[^\n]*\n.*?^```\s*$', '',path.read_text(encoding='utf-8'),flags=re.M|re.S)
        body=re.sub(r'`[^`\n]+`','',body)
        for match in re.finditer(r'\[[^\]\n]*\]\(([^)\n]+)\)',body):
            target=match.group(1).strip().strip('<>')
            if urlsplit(target).scheme or target.startswith('//'): continue
            target_file=unquote(target.split('#',1)[0]); resolved=(path.parent/target_file).resolve() if target_file else path
            exists=resolved.exists() or (allow_pending_audit and resolved==ROOT/'DOCUMENTATION_AUDIT.md')
            item={'source':str(path.relative_to(ROOT)),'target':target,'exists':exists}; result.append(item)
            if not exists: broken.append(item)
    return result,broken

paths=[ROOT/'README.md',*sorted((ROOT/'docs').glob('*.md'))]
link_results,broken=links(paths,allow_pending_audit=True)
blocks=[]; python_blocks=0; json_blocks=0; diagrams=0; ps_blocks=[]
for path in paths:
    for language,line,source in fences(path.read_text(encoding='utf-8')):
        if language=='python': ast.parse(source); python_blocks+=1
        if language=='json': json.loads(source); json_blocks+=1
        if language=='mermaid':
            assert source.splitlines()[0] in {'flowchart LR','flowchart TD','sequenceDiagram','stateDiagram-v2'}
            assert '```' not in source; diagrams+=1
        if language=='powershell': ps_blocks.append({'path':str(path.relative_to(ROOT)),'line':line,'source':source})
        blocks.append({'path':str(path.relative_to(ROOT)),'line':line,'language':language})
save('powershell-blocks.json',ps_blocks)
save('static-checks.json',{'links':link_results,'broken_links':broken,'pending_audit_allowed':True,'fenced_blocks':blocks,
    'python_syntax_blocks':python_blocks,'json_syntax_blocks':json_blocks,'mermaid_structural_checks':diagrams,
    'mermaid_rendered':False,'powershell_blocks':len(ps_blocks)})
assert not broken,broken

logs=OUT/'cli-help'; logs.mkdir(exist_ok=False)
temp=OUT/'process-temp'; temp.mkdir(exist_ok=False)
system=os.environ.get('SystemRoot',r'C:\Windows')
env={'SystemRoot':system,'WINDIR':system,'PATH':str(Path(sys.executable).parent)+os.pathsep+str(Path(system)/'System32'),
    'TEMP':str(temp),'TMP':str(temp),'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONPATH':str(ROOT/'src'),
    'OR_DISCOVERY_LLM_PROVIDER':'mock','OR_DISCOVERY_LLM_MODEL':'mock-v1','COLUMNS':'80'}
commands=json.loads((OUT/'cli-index.json').read_text(encoding='utf-8')); results=[]
for index,item in enumerate(commands):
    command=[sys.executable,'-m',item['entry'],*item['command'],'--help']; log=logs/(str(index).zfill(3)+'.log')
    with log.open('xb') as stream: process=subprocess.run(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,timeout=30,shell=False)
    text=log.read_text(encoding='utf-8'); same=' '.join(text.split())==' '.join(item['help'].split())
    results.append({'entry':item['entry'],'command':item['command'],'exit_code':process.returncode,'matches_parser_help':same,'log':str(log.relative_to(ROOT))})
    assert process.returncode==0 and same,results[-1]
save('cli-help-results.json',{'count':len(results),'all_passed':True,'results':results})

# Execute a bounded example API flow in a completely new directory.
from or_discovery.models import ResearchProject
from or_discovery.ingest import import_dataset
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_memory import ResearchMemory
from or_discovery.llm import MockLLMAdapter
from or_discovery.experiments.engine import ExperimentEngine
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.discovery.data import PropertyDataExtractor
from or_discovery.discovery.detectors import MonotonicityDetector
from or_discovery.discovery.storage import PropertyStore
smoke=OUT/'python-smoke'; smoke.mkdir(exist_ok=False)
project=ResearchProject('Documentation isolated smoke','Offline documentation example, not a research conclusion')
project.add_dataset(import_dataset(ROOT/'examples/sample.csv'))
memory=ResearchMemory(smoke/'memory'); session=memory.create_session(project)
agent=ResearchAgent(memory,adapter=MockLLMAdapter()); first=agent.ask(session.id,'Describe the supplied data and assumptions.')
second=ResearchAgent(ResearchMemory(smoke/'memory'),adapter=MockLLMAdapter()).ask(session.id,'Restate the first question with uncertainty.')
assert first.status==second.status=='completed' and len(memory.turns(session.id))==2
config=json.loads((ROOT/'examples/optimization/two-product-minimal.json').read_text(encoding='utf-8'))
engine=ExperimentEngine(ExperimentStore(smoke/'experiments')); record=engine.run(config,project=project)
reproduced=engine.reproduce(record.experiment_id); assert reproduced['matches']
engine.export(record.experiment_id,smoke/'export')
data=PropertyDataExtractor().from_file(engine.store.path(record.experiment_id)); report=MonotonicityDetector().detect(data)
report_path=PropertyStore(smoke/'properties').save(report)
save('python-smoke-results.json',{'session_id':session.id,'turns':len(memory.turns(session.id)),'provider':second.response.provider,
    'experiment_id':record.experiment_id,'reproduction_matches':reproduced['matches'],'property_id':report.property_id,
    'property_status':report.status,'property_path':str(report_path),'formal_verification':False,'real_api_calls':0})
print(json.dumps({'links':len(link_results),'cli_help':len(results),'python_blocks':python_blocks,'mermaid':diagrams,'api_smoke':'passed'},ensure_ascii=True))
