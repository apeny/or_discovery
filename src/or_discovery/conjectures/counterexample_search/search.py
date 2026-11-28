"""Finite-domain searches with independent numerical witness re-computation."""
import copy
import hashlib
import sqlite3
from pathlib import Path
from uuid import uuid4

from ...experiments.models import ExperimentRecord
from ...experiments.provenance import capture_provenance
from ...optimization.dp import SolverConfig
from ...optimization.base import model_hash
from ...optimization.inventory import create_inventory
from .. import validation as v
from ..contracts import EvidenceBundle
from ..review_models import validate_projection, version_ref
from ..review_registry import ReviewRegistry
from ..generation_models import record_ref, secret_present, walk
from ..critic import CriticContext
from ..paths import SourcePolicy, _path
from ..ast import EPSILON_KEY, STRICT_KEY
from .models import SearchSpec, SearchIssue
from .domain import DomainBuilder
from .evaluator import SafeASTEvaluator, EvaluationBudget, EvaluationLimit, InfeasiblePoint, UnsupportedExpression
from .optimizer import DPOptimizer, OptimizationFunctions
from .storage import SearchStorage, make_search_record
from .verifier import CounterexampleVerifier


def _read(value):
    if isinstance(value,(str,Path)):
        path=_path(value); policy=SourcePolicy([str(path.parent)],[str(path.parent)],None)
        raw=policy.read(path)
        return v.strict_json_loads(raw),{'location':str(path),'kind':'file_bytes','sha256':hashlib.sha256(raw).hexdigest()}
    data=value.to_dict() if hasattr(value,'to_dict') else copy.deepcopy(value)
    return data,{'location':'explicit_in_memory_record','kind':'canonical_json','sha256':v.canonical_hash(data)}


def _normalized_evaluation(evaluation):
    def clean(value):
        if isinstance(value,dict): return {k:clean(x) for k,x in value.items() if k not in {'experiment_id','optimizer_kind','evaluations'}}
        if isinstance(value,list): return [clean(x) for x in value]
        return value
    return clean(evaluation)


class CounterexampleSearchService:
    def __init__(self,optimizer=None): self.optimizer=optimizer or DPOptimizer()

    def _candidate_contract(self,candidate): return validate_projection(candidate)

    def _spec_contract(self,spec): return SearchSpec.from_dict(spec).to_dict()

    def _record(self,*args,**kwargs): return make_search_record(*args,**kwargs)

    @staticmethod
    def _authorize(candidate,spec):
        auth=spec['authorization']; roots=spec['approved_source_roots']
        policy=SourcePolicy(roots,roots,None); path=policy.source(auth['registry_path'])
        registry=ReviewRegistry(path); p=candidate['payload']; project=candidate['project_id']
        current=registry.get_candidate(project,p['conjecture_id'])
        if current['payload']!=p: raise SearchIssue('candidate_projection_stale','stale')
        critic=registry.latest_critic(project,p['conjecture_id'])['report']
        if record_ref(critic)!=auth['critic_report_ref']: raise SearchIssue('critic_authorization_stale','stale')
        if auth['mode']=='diagnostic_existing_conflict':
            if spec['search_mode']!='conjecture_domain' or p['status']!='critic_reviewed' or critic['payload']['checks']['counterexample_conflict']['status']!='fail':
                raise SearchIssue('diagnostic_authorization_does_not_allow_this_search')
        else:
            if p['status']!='human_reviewed' or auth['human_review_ref'] is None: raise SearchIssue('human_search_authorization_required')
            review=registry.get_record(project,auth['human_review_ref'])['payload']
            if review['decision']!='accept' or review['scope']!='review_for_testing' or review['critic_report_ref']!=record_ref(critic) or review['candidate']!=version_ref(candidate):
                raise SearchIssue('human_review_scope_mismatch')
        pattern=registry.get_record(project,spec['pattern_ref'])
        if spec['pattern_ref'] not in p['pattern_refs']: raise SearchIssue('pattern_not_linked_to_candidate')
        return registry,pattern,path

    def search(self,*,candidate,evidence_bundle,search_spec,output_root,bundle_path=None):
        candidate,candidate_source=_read(candidate); bundle,bundle_source=_read(evidence_bundle)
        spec,spec_source=_read(search_spec); spec=self._spec_contract(spec)
        self._candidate_contract(candidate); EvidenceBundle.from_dict(bundle)
        p=candidate['payload']; project=candidate['project_id']; run_id=str(uuid4())
        physical_bundle=_path(bundle_path or (bundle_source['location'] if bundle_source['kind']=='file_bytes' else ''))
        if not bundle_path and bundle_source['kind']!='file_bytes': raise ValueError('A real saved bundle_path is required for source closure checks.')
        input_roots=[physical_bundle.parent.parent,_path(spec['authorization']['registry_path'])]
        if candidate_source['kind']=='file_bytes': input_roots.append(Path(candidate_source['location']))
        if spec_source['kind']=='file_bytes': input_roots.append(Path(spec_source['location']))
        storage=SearchStorage(output_root,input_roots)
        source_hashes={'candidate':candidate_source,'bundle':bundle_source,'search_spec':spec_source}
        metadata={'project_id':project,'candidate_ref':version_ref(candidate),'bundle_ref':p['bundle_ref'],'pattern_ref':spec['pattern_ref'],
            'search_spec_hash':v.canonical_hash(spec),'model_hash':p['model_scope']['model_hashes'][0],
            'search_domain_hash':v.canonical_hash({'unresolved_explicit_spec':spec}),'source_hashes':source_hashes}
        storage.save('inputs/candidate.json',candidate,'input_candidate'); storage.save('inputs/bundle.json',bundle,'input_bundle')
        storage.save('inputs/search-spec.json',spec,'input_search_spec')
        budget=EvaluationBudget(spec['max_evaluations'],spec['timeout_seconds']); solver_runs=0
        evaluations=[]; witnesses=[]; witness_refs=[]; errors=[]; status='failed'; complete=False
        domain=None; context=None; registry=None; scope_verified=False
        def solve(case,label):
            nonlocal solver_runs
            if solver_runs>=spec['max_solver_runs'] or budget.remaining<=0: raise SearchIssue('solver_or_time_budget_exhausted','inconclusive')
            solver_runs+=1; folder=storage.root/'experiments'/f'{solver_runs:04d}-{label}'
            need_actions=any(s.get('semantic_key') in {EPSILON_KEY,STRICT_KEY} for s in p['formal_ast']['symbols'])
            try:
                solved=self.optimizer.solve(case['configuration'],output_root=folder,
                    solver_config=SolverConfig.from_dict(base_record['solver_config']),project_snapshot=base_record['project_snapshot'],
                    random_seed=spec['random_seed'],timeout_seconds=budget.remaining,
                    need_actions={'epsilon':spec['numerical_tolerance']} if need_actions else None)
            finally:
                if folder.is_dir(): storage.register_tree(folder)
            if solved.model_hash!=case['model_hash'] or solved.record.model_hash!=model_hash(create_inventory(case['configuration'])):
                raise SearchIssue('computed_model_hash_mismatch','stale')
            if solved.record.project_id!=project or solved.record.configuration!=case['configuration']: raise SearchIssue('computed_model_scope_mismatch','stale')
            return solved
        try:
            if spec['candidate_id']!=p['conjecture_id'] or spec['project_id']!=project: raise SearchIssue('project_or_candidate_mismatch')
            if spec['bundle_ref']!=record_ref(bundle) or p['bundle_ref']!=record_ref(bundle): raise SearchIssue('bundle_identity_mismatch')
            if spec['numerical_tolerance']!=p['model_scope']['precision']['comparison_tolerance']: raise SearchIssue('comparison_tolerance_changes_statement')
            registry,pattern,registry_path=self._authorize(candidate,spec)
            source_hashes['registry']={'location':str(registry_path),'kind':'file_bytes','sha256':v.file_sha256(registry_path)}
            storage.save('inputs/pattern.json',pattern,'input_pattern')
            source_hashes['pattern']={'kind':'canonical_record','sha256':pattern['content_sha256'],'location':'authorized_registry_record'}
            context=CriticContext.load(physical_bundle,[pattern],approved_source_roots=spec['approved_source_roots'])
            if record_ref(context.bundle)!=record_ref(bundle): raise SearchIssue('saved_bundle_changed','stale')
            if not context.health['valid'] or context.health['freshness']!='current': raise SearchIssue('original_sources_stale_or_unavailable','stale')
            scope_verified=True
            source_hashes['closed_evidence']={rid:{'file_sha256':ref['artifact']['file_sha256'],
                'selected_payload_sha256':ref['selected_payload_sha256']} for rid,ref in context.refs.items()}
            source_hashes['search_implementation']={file.name:v.file_sha256(file) for file in sorted(Path(__file__).parent.glob('*.py'))}
            source_records={rid:data for rid,data in context.sources.items() if context.refs[rid]['kind']=='experiment'}
            base_record=source_records[p['model_scope']['configuration_refs'][0]]
            if base_record['code_provenance']['source_tree_hash']!=capture_provenance()['source_tree_hash']: raise SearchIssue('optimization_code_stale','stale')
            domain=DomainBuilder.build(candidate,source_records,spec); metadata['search_domain_hash']=v.canonical_hash(domain)
            storage.save('inputs/search-domain.json',domain,'search_domain')
            # Type/symbol/source checks before allocating a solver run.
            SafeASTEvaluator(p['formal_ast'],sources=context.sources,catalog=context.catalog,budget=budget)
            for case_index,case in enumerate(domain['configurations']):
                solved=solve(case,'search')
                provider=OptimizationFunctions(p['formal_ast'],solved,spec['period_scope'])
                evaluation=SafeASTEvaluator(p['formal_ast'],sources=context.sources,catalog=context.catalog,function_provider=provider,budget=budget).evaluate(
                    variable_domains=spec['variable_domains'],stop_on_first_witness=spec['stop_on_first_witness'],
                    allow_extension=spec['search_mode']=='exploratory_extension')
                artifact=storage.save(f'evaluations/{case_index:04d}-search.json',evaluation,'full_ast_evaluation')
                evaluations.append({'configuration':case['configuration'],'model_hash':case['model_hash'],
                    'in_original_model_domain':case['in_original_model_domain'],'evaluation_artifact':artifact,
                    'truth':evaluation['truth'],'complete':evaluation['complete'],'numeric_fingerprint':v.canonical_hash(_normalized_evaluation(evaluation))})
                if evaluation['budget_exhausted']: raise SearchIssue('ast_evaluation_budget_exhausted','inconclusive')
                if evaluation['truth'] is False:
                    for assignment in evaluation['counterexample_bindings']:
                        witness_id=str(uuid4()); verification=None; verification_error=None; second=None; repeated=None
                        verification_failure_status='inconclusive'
                        try:
                            repeated=solve(case,'verification')
                            restricted=copy.deepcopy(spec['variable_domains'])
                            variable_sorts={s['symbol_id']:s['sort'] for s in p['formal_ast']['symbols'] if s['kind']=='variable'}
                            for name,value in assignment.items(): restricted[name]={'sort':variable_sorts[name],'values':[value]}
                            second=SafeASTEvaluator(p['formal_ast'],sources=context.sources,catalog=context.catalog,
                                function_provider=OptimizationFunctions(p['formal_ast'],repeated,spec['period_scope']),budget=budget).evaluate(
                                    variable_domains=restricted,stop_on_first_witness=True,
                                    allow_extension=spec['search_mode']=='exploratory_extension')
                            verification=storage.save(f'evaluations/{witness_id}-verification.json',second,'independent_witness_verification')
                            if second['budget_exhausted']: verification_error='verification_evaluation_budget_exhausted'
                        except SearchIssue as exc:
                            verification_error=exc.code; verification_failure_status=exc.status
                        except (ValueError,TypeError,KeyError,OSError,OverflowError):
                            verification_error='independent_verification_failed'; verification_failure_status='failed'
                        verification_details=CounterexampleVerifier.verify(evaluation,second,assignment=assignment,
                            tolerance=spec['numerical_tolerance'],expected_model_hash=case['model_hash'],
                            initial_model_hash=solved.model_hash,repeated_model_hash=repeated.model_hash if repeated else None)
                        confirmed=verification_details['status']=='validated_numerical_witness'
                        historical=self._historical_refs(evaluation,assignment,case,context,p['formal_ast'])
                        in_original=case['in_original_model_domain'] and spec['search_mode']=='conjecture_domain'
                        payload={'status':'validated_numerical_witness' if confirmed else 'unconfirmed_numerical_candidate',
                            'configuration':case['configuration'],'demand_distribution':case['demand_distribution'],'horizon':case['horizon'],
                            'ast_variable_assignment':assignment,'evaluation_artifact':artifact,'verification_artifact':verification,
                            'verification_error':verification_error,'verification':verification_details,'historical_ref_ids':historical,
                            'discovery_origin':'historical_counterexample_recheck' if historical else 'exploratory_extension' if not in_original else 'new_numerical_search',
                            'violates_original_conjecture':in_original,'scope_classification':'original_conjecture_domain' if in_original else 'exploratory_only',
                            'numerical_tolerance':spec['numerical_tolerance'],'optimizer_kind':solved.optimizer_kind,
                            'experiment_path':str(solved.path),'formal_verification':False,
                            'verification_experiment_path':str(repeated.path) if repeated else None,
                            'limitations':['Repeated floating-point violation is numerical evidence, not an exact mathematical counterexample proof.']}
                        wm={**metadata,'model_hash':case['model_hash']}
                        witness=self._record('counterexample_witness',wm,'witness_validated' if confirmed else 'counterexample_found',payload,witness_id)
                        witness_artifact=storage.save(f'witnesses/{witness_id}.json',witness,'counterexample_witness')
                        witnesses.append(witness); witness_refs.append(witness_artifact)
                        if verification_error: raise SearchIssue(verification_error,verification_failure_status)
                        if spec['stop_on_first_witness']: break
                if witnesses and spec['stop_on_first_witness']: break
            complete=len(evaluations)==len(domain['configurations']) and all(e['complete'] for e in evaluations)
            if any(w['payload']['status']=='validated_numerical_witness' for w in witnesses): status='witness_validated'
            elif witnesses: status='counterexample_found'
            elif complete: status='no_counterexample_in_tested_domain'
            else: status='inconclusive'
            # Re-check the active approval and current sources without modifying
            # authorization, candidate bodies or lifecycle projections.
            self._authorize(candidate,spec)
            fresh=CriticContext.load(physical_bundle,[pattern],approved_source_roots=spec['approved_source_roots'])
            if not fresh.health['valid'] or fresh.health['freshness']!='current': raise SearchIssue('sources_changed_during_search','stale')
            if budget.remaining<=0: raise SearchIssue('time_budget_exhausted','inconclusive')
        except UnsupportedExpression as exc:
            status='unsupported'; errors.append({'code':str(exc),'stage':'ast','safe_message':'The AST contains unsupported execution semantics.'})
        except InfeasiblePoint as exc:
            status='failed'; errors.append({'code':str(exc),'stage':'domain','safe_message':'A requested state, action or period is not feasible; no interpolation was used.'})
        except SearchIssue as exc:
            status=exc.status; errors.append({'code':exc.code,'stage':'search','safe_message':'The bounded numerical search did not complete this request.'})
        except (ValueError,TypeError,KeyError,OSError,OverflowError,sqlite3.Error):
            status='failed'; errors.append({'code':'source_or_search_validation_failed','stage':'validation','safe_message':'A type, source, authorization or finite model validation failed.'})
        if errors: complete=False
        confirmed=sum(w['payload']['status']=='validated_numerical_witness' for w in witnesses)
        fingerprint=v.canonical_hash({'candidate_content_hash':p['candidate_content_hash'],'search_spec_hash':metadata['search_spec_hash'],
            'domain_hash':metadata['search_domain_hash'],'status':status,'evaluations':[{k:e[k] for k in ('configuration','model_hash','truth','complete','numeric_fingerprint')} for e in evaluations],
            'witnesses':[{'assignment':w['payload']['ast_variable_assignment'],'model_hash':w['model_hash'],'status':w['payload']['status'],
                          'origin':w['payload']['discovery_origin']} for w in witnesses]})
        audit=self._record('counterexample_search_audit',metadata,status,{'errors':errors,'search_spec':spec,
            'source_scope_verified':scope_verified,'solver_runs':solver_runs,'ast_evaluations':budget.used,
            'registry_modified':False,'candidate_modified':False,'formal_verification':False})
        storage.save(f'audits/{run_id}.json',audit,'search_audit')
        run=self._record('counterexample_search_run',metadata,status,{'search_spec':spec,'domain':domain,
            'evaluations':evaluations,'witness_refs':witness_refs,'witnesses_found':len(witnesses),'witnesses_validated':confirmed,
            'original_conjecture_new_witnesses':sum(w['payload']['discovery_origin']=='new_numerical_search' for w in witnesses),
            'historical_rechecks':sum(bool(w['payload']['historical_ref_ids']) for w in witnesses),
            'complete':complete,'errors':errors,'solver_runs':solver_runs,'ast_evaluations':budget.used,
            'determinism_fingerprint':fingerprint,'artifact_manifest':list(storage.artifacts),
            'formal_verification':False,'interpretation':'Finite numerical search only. Neither a validated witness nor absence of witnesses is a mathematical proof.'},run_id)
        run_path=storage.root/'search-runs'/f'{run_id}.json'; storage.save(run_path.relative_to(storage.root),run,'search_run')
        storage.save('verification.json',{'record_id':run_id,'search_status':status,'run_path':str(run_path),
            'run_file_sha256':v.file_sha256(run_path),'witnesses_found':len(witnesses),'witnesses_validated':confirmed,'formal_verification':False},'run_verification')
        return {'run':run,'run_path':str(run_path),'witnesses':witnesses,'audit':audit}

    @staticmethod
    def _historical_refs(evaluation,assignment,case,context,ast):
        if not case['in_original_model_domain']: return []
        from ..critic import _clauses, _descriptor, _row_matches
        try:
            quantifier,domain,clauses=_clauses(ast); selected=domain
            name=ast['expression']['symbol_id']
            if name in assignment: selected={assignment[name]}
            descriptors=[_descriptor(clauses[i],ast,context) for i in selected]
            result=[]
            for rid in context.bundle['payload']['counterexample_refs']:
                ref=context.refs[rid]; report=context.sources[rid]; row=v.resolve_pointer(report,ref['locator']['json_pointer'])
                if any(_row_matches(d,row,report,context) for d in descriptors): result.append(rid)
            return sorted(result)
        except (ValueError,KeyError,TypeError): return []

