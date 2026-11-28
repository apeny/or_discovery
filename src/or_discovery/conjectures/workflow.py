"""Phase 2 orchestration: immutable requests/outcomes, at most schema_validated."""
import copy
import hashlib
import inspect
from pathlib import Path
from uuid import uuid4

from ..agent_models import now, message_chars
from ..llm import LLMResponse, OpenAICompatibleAdapter
from ..storage import write_json_new
from . import validation as v
from .ast import validate_ast
from .paths import SourcePolicy, _path
from .generation import ConjectureGenerator, ProposalError
from .prompts import load_context, ConjecturePromptBuilder, PromptBudgetError, PROMPT_VERSION, SYSTEM_PROMPT
from .generation_models import (ConjectureCandidate, MathematicalAssumption, GenerationRun, candidate_hash,
    record_ref, safe_error, secret_present, sanitized, projections, render_ast, RENDERER_VERSION, walk)


def _artifact(policy,path,data):
    path=policy.output(path); write_json_new(path,data)
    raw=path.read_bytes(); snapshot=policy.output(path.parent/'snapshots'/path.name)
    snapshot.parent.mkdir(parents=True,exist_ok=True)
    with snapshot.open('xb') as stream: stream.write(raw)
    sha=hashlib.sha256(raw).hexdigest()
    return {'path':str(path),'file_sha256':sha,'snapshot_path':str(snapshot),'snapshot_file_sha256':sha,
            'media_type':'application/json','hash_kind':'file_bytes'}


def _usage(response):
    usage=response.usage if type(response.usage) is dict else {}
    def token(*keys):
        for key in keys:
            value=usage.get(key)
            if type(value) is int and 0<=value<=10**12: return value
        return None
    a,b=token('prompt_tokens','input_tokens'),token('completion_tokens','output_tokens')
    return {'input_tokens':a,'output_tokens':b,'reported_by_provider':a is not None or b is not None}


class ConjectureWorkflow:
    def __init__(self,registry,*,adapter=None):
        self.registry=registry
        self.generator=ConjectureGenerator(adapter)

    def generate(self,*,bundle_path,pattern_paths,research_question,output_root,max_total_chars=200000,
                 max_source_chars=64000,max_attempts=1,max_candidates=1,provider='mock',model=None):
        if isinstance(self.generator.adapter,OpenAICompatibleAdapter):
            raise ValueError('Real LLM transport has not been approved; direct adapter execution is disabled.')
        for value,label,maximum in ((max_total_chars,'max_total',1000000),(max_source_chars,'max_per_source',1000000),
                                    (max_attempts,'max_attempts',3),(max_candidates,'max_candidates',20)):
            v._integer(value,label,1,maximum)
        v._enum(provider,{'mock','openai-compatible'},'provider')
        v._text(research_question,'research question')
        model=model or getattr(self.generator.adapter,'model','injected-offline-adapter')
        v._text(model,'model')
        if secret_present([research_question,model]): raise ValueError('Credential-like input cannot be sent or persisted.')
        context=load_context(bundle_path,pattern_paths)
        if secret_present([context.bundle,*context.patterns]): raise ValueError('Credential-like source record cannot be persisted.')
        project=context.bundle['project_id']
        request={'project_id':project,'research_question':research_question,'bundle_ref':record_ref(context.bundle),
            'pattern_refs':[record_ref(p) for p in context.patterns],'assumption_refs':[],'knowledge_ref_ids':[],
            'prompt_version':PROMPT_VERSION,'max_candidates':max_candidates,'max_attempts':max_attempts,
            'character_budget':{'max_total':max_total_chars,'max_per_source':max_source_chars}}
        budget_error=None
        try: messages=ConjecturePromptBuilder().build(context,request)
        except PromptBudgetError as exc: messages=exc.messages; budget_error=safe_error('required_context_exceeds_budget','prompt')
        roots=[str(Path(bundle_path).absolute().parent.parent)]+[str(Path(p).absolute().parent) for p in pattern_paths]
        output=_path(output_root)
        policy=SourcePolicy(roots,roots,str(output)); output=policy.output(output)
        output.mkdir(parents=True,exist_ok=False)
        self.registry.put_inputs([context.bundle,*context.patterns])
        parent=None
        for attempt in range(1,max_attempts+1):
            run_id=str(uuid4()); directory=policy.output(output/'attempts'/run_id)
            message_data=[{'role':m.role,'content':m.content} for m in messages]
            request_hash=v.canonical_hash({'model':model,'messages':message_data})
            input_artifact=_artifact(policy,directory/'input.json',{'generation_request':request,'messages':message_data,
                'model_guards':context.model_guards,'rendered_ref_ids':context.rendered_refs,'omitted_ref_ids':context.omitted_refs,
                'selection_audit':{'policy':'Selected pattern/model ancestors and all saved witnesses for those exact experiments are mandatory; no required block is silently trimmed.',
                    'omissions':[{'ref_id':rid,'reason':'Outside the explicitly selected pattern/model evidence closure; not sent to the adapter.'} for rid in context.omitted_refs]},
                'token_estimate':{'approximate':True,'characters_divided_by_four':message_chars(messages)/4}})
            try: adapter_source=inspect.getsource(type(self.generator.adapter))
            except (OSError,TypeError): adapter_source=type(self.generator.adapter).__module__+'.'+type(self.generator.adapter).__name__
            start_time=now()
            start_payload={'generation_run_id':run_id,'parent_run_ref':parent,'attempt':attempt,'run_event_seq':1,
                'previous_run_event_ref':None,'research_question_hash':v.canonical_hash(research_question),
                'bundle_ref':record_ref(context.bundle),'pattern_refs':[record_ref(p) for p in context.patterns],
                'assumption_refs':[],'input_candidate':None,'provider':provider,'model_requested':model,
                'model_returned':{'knowledge':'unknown','reason':'No provider response yet.'},'prompt_version':PROMPT_VERSION,
                'prompt_template_sha256':hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
                'adapter_source_hash':hashlib.sha256(adapter_source.encode()).hexdigest(),'request_payload_sha256':request_hash,
                'input_artifact':input_artifact,'output_artifact':None,'input_summary':'Finite numerical model, typed patterns, assumptions and all recorded same-model witnesses.',
                'output_summary':{'knowledge':'unknown','reason':'No output yet.'},'rendered_ref_ids':context.rendered_refs,
                'omitted_ref_ids':context.omitted_refs,'character_budget':{'max_total':max_total_chars,'max_per_source':max_source_chars,'actual_total':message_chars(messages)},
                'usage':{'input_tokens':None,'output_tokens':None,'reported_by_provider':False},
                'status':'budget_failed' if budget_error else 'started','started_at':start_time,'completed_at':now() if budget_error else None,
                'error':budget_error,'candidate_versions':[],'formal_verification':False}
            start=v.make_record('conjecture_generation_run',project,start_payload); GenerationRun.from_dict(start)
            self.registry.start_run(start)
            write_json_new(policy.output(directory/'started.json'),start)
            if budget_error:
                result={'generation_run_ref':record_ref(start),'candidates':[],'issues':[budget_error]}
                write_json_new(policy.output(output/'result.json'),result); return result
            outcome_payload=copy.deepcopy(start_payload)
            outcome_payload.update(run_event_seq=2,previous_run_event_ref=record_ref(start))
            candidates=[]; assumptions=[]; issues=[]; error=None; status='completed'
            try:
                try: response=self.generator.generate(messages)
                except Exception: raise ProposalError('provider_call_failed','provider') from None
                if not isinstance(response,LLMResponse) or type(response.content) is not str or not response.content.strip():
                    raise ProposalError('provider_response_invalid','provider')
                if response.provider!=provider or type(response.model) is not str or not response.model.strip() or secret_present(response.model):
                    raise ProposalError('provider_metadata_invalid','provider')
                outcome_payload['model_returned']={'knowledge':'known','value':response.model}
                outcome_payload['usage']=_usage(response)
                if len(response.content.encode('utf-8'))>1024*1024:
                    outcome_payload['output_summary']={'knowledge':'known','value':'Oversized response withheld.'}
                    raise ProposalError('response_size_limit','parse')
                contaminated=secret_present(response.content)
                safe_content=sanitized(response.content)
                outcome_payload['output_artifact']=_artifact(policy,directory/'output.json',{'untrusted_text':safe_content,'redacted':contaminated})
                outcome_payload['output_summary']={'knowledge':'known','value':'Structured untrusted output saved after credential screening.' if not contaminated else 'Credential-like output redacted and rejected.'}
                if contaminated: raise ProposalError('credential_like_output','parse')
                proposals=self.generator.decode(response.content,max_candidates,set(context.rendered_refs))
                candidates,assumptions,issues=self._candidates(context,proposals,run_id)
            except ProposalError as exc:
                error=exc.error; issues=[error]; status='provider_failed' if error['stage']=='provider' else 'output_invalid'
            except (ValueError,KeyError,TypeError,UnicodeError,OverflowError):
                error=safe_error('mathematical_contract_invalid','schema'); issues=[error]; status='output_invalid'
            outcome_payload.update(status=status,completed_at=now(),error=error,candidate_versions=[
                {'conjecture_id':c['payload']['conjecture_id'],'version':1,'candidate_content_hash':c['payload']['candidate_content_hash']} for c in candidates])
            outcome=v.make_record('conjecture_generation_run',project,outcome_payload); GenerationRun.from_dict(outcome)
            saved=self.registry.finish_run(outcome,candidates,assumptions)
            write_json_new(policy.output(directory/'outcome.json'),outcome)
            write_json_new(policy.output(directory/'validation.json'),{'validator_version':'phase-2-math-source-v1',
                'checks':['strict proposal contract','rendered reference allowlist','AST types/scopes/saved domains',
                          'AST-derived variables/quantifiers/rendering','unchanged source model assumptions','new assumption bindings','all known input witnesses retained'],
                'results':{'model_scope':{'status':'passed','source_guard_sha256':v.canonical_hash(context.model_guards),
                                         'guards':context.model_guards},
                           'ast_types_scopes_domains':'passed' if saved else 'not_completed',
                           'quantifier_and_renderer_projection':'passed' if saved else 'not_completed',
                           'rendered_reference_allowlist':'passed' if saved else 'not_completed',
                           'additional_assumptions':'pending' if any(c['payload']['status']=='generated' for c in saved) else 'passed' if saved else 'not_completed'},
                'issues':issues,'critic_executed':False,'counterexample_search_executed':False,'formal_verification':False})
            for candidate in saved: write_json_new(policy.output(directory/'candidates'/(candidate['payload']['conjecture_id']+'.json')),candidate)
            for assumption in assumptions: write_json_new(policy.output(directory/'assumptions'/(assumption['record_id']+'.json')),assumption)
            if saved or attempt==max_attempts or (error is not None and not error['retryable']):
                result={'generation_run_ref':record_ref(outcome),'candidates':saved,'issues':issues}
                write_json_new(policy.output(output/'result.json'),result); return result
            parent=record_ref(outcome)

    @staticmethod
    def _candidates(context,proposals,run_id):
        result=[]; assumptions=[]; issues=[]
        first=context.patterns[0]['payload']; visible=set(context.rendered_refs)
        for proposal in proposals:
            ast=proposal['formal_ast']
            try:
                validate_ast(ast,sources=context.sources,catalog=context.catalog)
                if not any(n['node_type']=='FunctionApplication' for _,n in walk(ast['expression'])):
                    raise ValueError('A model-dependent conjecture requires a source-bound numerical function.')
                for _,node in walk(ast['expression']):
                    if node['node_type'] in {'ForAll','Exists'} and v.canonical_hash(node['domain']) not in context.domains.get(node['symbol_id'],set()):
                        raise ValueError('Quantifier domain is outside the exact saved template scope.')
                for symbol in ast['symbols']:
                    if symbol['definition_ref'] is not None and symbol['definition_ref'] not in visible: raise ValueError('Unrendered definition.')
            except (ValueError,KeyError,TypeError): raise ProposalError('ast_type_scope_or_domain_invalid','schema') from None
            scope=copy.deepcopy(first['model_scope'])
            proposed=proposal['proposed_assumptions']; ids=[str(uuid4()) for _ in proposed]
            scope['assumption_ids']=ids; scope_hash=v.canonical_hash(scope)
            bindings=[]; candidate_assumptions=[]; unresolved=False
            for item,aid in zip(proposed,ids):
                formal=item['formal_ast']; bound=False
                if formal is not None:
                    try: validate_ast(formal,sources=context.sources,catalog=context.catalog)
                    except (ValueError,KeyError,TypeError): raise ProposalError('unsupported_assumption_ast','schema') from None
                    for path,node in walk(ast['expression']):
                        if node['node_type']=='Implication' and node['antecedent']==formal['expression']:
                            bindings.append({'assumption_id':aid,'node_path':path+'/antecedent','subtree_sha256':v.canonical_hash(node['antecedent'])}); bound=True; break
                if not bound: unresolved=True
                ap={'assumption_id':aid,'statement':item['statement'],'formal_ast':formal,'category':item['category'],
                    'source_ref_ids':item['source_ref_ids'],'source_claim_locator':None,'confirmation_status':'proposed',
                    'confirmation_record_ref':None,'introduced_by':'generator','model_scope_hash':scope_hash,
                    'assumption_content_hash':'0'*64,'limitations':['Proposed by an offline generation run; not confirmed or proved.']}
                ap['assumption_content_hash']=v.canonical_hash({k:ap[k] for k in ('statement','formal_ast','category','source_ref_ids','source_claim_locator','model_scope_hash')})
                record=v.make_record('mathematical_assumption',context.bundle['project_id'],ap,aid)
                MathematicalAssumption.from_dict(record); assumptions.append(record); candidate_assumptions.append(record_ref(record))
            variables,quantifiers,conclusion=projections(ast)
            cid=str(uuid4()); status='generated' if unresolved else 'schema_validated'
            if unresolved: issues.append(safe_error('assumption_semantics_unresolved','schema'))
            uncertainty=list(proposal['uncertainties'])
            uncertainty.append('Input numerical conflicts are retained as unresolved evidence, not a Critic finding or formal disproof.')
            cp={'conjecture_id':cid,'title':proposal['title'],'natural_language':proposal['natural_language'],
                'mathematical_statement':render_ast(ast),'formal_ast':ast,'variables':variables,'quantifiers':quantifiers,
                'assumptions':candidate_assumptions,'assumption_bindings':bindings,'conclusion':conclusion,'model_scope':scope,
                'parameter_domain':copy.deepcopy(first['parameter_domain']),
                'supporting_evidence':sorted(set(proposal['supporting_evidence'])),
                'contradicting_evidence':sorted(set(proposal['contradicting_evidence'])|set(context.required_conflicts)),
                'related_theorems':[],'bundle_ref':record_ref(context.bundle),'pattern_refs':[record_ref(p) for p in context.patterns],
                'generation_run_id':run_id,'origin':'llm','version':1,'parent_version':None,'status':status,
                'as_of_event_seq':2 if unresolved else 3,'candidate_content_hash':'0'*64,'renderer_version':RENDERER_VERSION,
                'open_questions':proposal['unresolved_questions'],'uncertainties':uncertainty,
                'evidence_level':'experimentally_observed','formal_verification':False}
            cp['candidate_content_hash']=candidate_hash(cp)
            record=v.make_record('conjecture_candidate',context.bundle['project_id'],cp); ConjectureCandidate.from_dict(record)
            result.append(record)
        return result,assumptions,issues

