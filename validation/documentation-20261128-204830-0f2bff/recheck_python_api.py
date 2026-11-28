"""Repeat the API example under explicit Python UTF-8, without Git decode warnings."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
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

ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent/'api-verified'; OUT.mkdir(exist_ok=False)
assert sys.flags.utf8_mode==1
project=ResearchProject('Documentation API verification','Offline fixture, not a mathematical conclusion')
project.add_dataset(import_dataset(ROOT/'examples/sample.csv'))
memory=ResearchMemory(OUT/'memory'); session=memory.create_session(project)
first=ResearchAgent(memory,adapter=MockLLMAdapter()).ask(session.id,'Describe the evidence and limits.')
second=ResearchAgent(ResearchMemory(OUT/'memory'),adapter=MockLLMAdapter()).ask(session.id,'Continue the prior discussion.')
assert first.status==second.status=='completed' and len(memory.turns(session.id))==2
configuration=json.loads((ROOT/'examples/optimization/two-product-minimal.json').read_text(encoding='utf-8'))
engine=ExperimentEngine(ExperimentStore(OUT/'experiments')); record=engine.run(configuration,project=project)
reproduction=engine.reproduce(record.experiment_id); assert reproduction['matches']
engine.export(record.experiment_id,OUT/'export')
report=MonotonicityDetector().detect(PropertyDataExtractor().from_file(engine.store.path(record.experiment_id)))
PropertyStore(OUT/'properties').save(report)
result={'status':'passed','utf8_mode':True,'project_id':project.id,'session_id':session.id,'turns':2,
    'experiment_id':record.experiment_id,'reproduction_matches':True,'property_id':report.property_id,
    'property_status':report.status,'provider':second.response.provider,'real_api_calls':0,'formal_verification':False}
with (OUT/'results.json').open('x',encoding='utf-8') as stream: json.dump(result,stream,indent=2)
print(json.dumps(result))
