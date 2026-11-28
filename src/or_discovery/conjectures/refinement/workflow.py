"""Bounded counterexample -> proposal -> new version -> Critic -> DP loop."""
import copy
from pathlib import Path
from uuid import uuid4

from ...storage import write_json_new
from .. import validation as v
from ..ast import validate_ast
from ..generation_models import candidate_hash, projections, render_ast, record_ref
from ..counterexample_search.storage import SearchStorage
from .analysis import CounterexampleAnalyzer, RestrictionCatalog
from .models import (RefinementError, version_ref, validate_versioned_candidate,
    validate_refinement, rehash)
from .generator import RefinementProposer
from .registry import RefinementRegistry
from .regression import VersionedCritic, VersionedCounterexampleSearchService, verify_versioned_run


class ConjectureRefinementService:
    def __init__(self,adapter=None,optimizer=None):
        self.proposer=RefinementProposer(adapter); self.optimizer=optimizer

    def refine(self,*,search_run,registry_root,output_root,max_iterations=1,max_total_chars=200000,search_budget=None):
        v._integer(max_iterations,'iteration budget',1,3)
        budget=search_budget or {}
        if type(budget) is not dict or set(budget)-{'max_evaluations','max_solver_runs','timeout_seconds'}:
            raise ValueError('Regression overrides are limited to explicit work/time budgets.')
        output=Path(output_root).absolute(); registry_path=Path(registry_root).absolute()
        if output==registry_path or output.is_relative_to(registry_path) or registry_path.is_relative_to(output):
            raise ValueError('Version registry and output roots must be disjoint.')
        # Each turn gets a new child output. No root file or old result is overwritten.
        output.mkdir(parents=True,exist_ok=False)
        attempts=[]; current=Path(search_run).absolute(); result=None
        for number in range(1,max_iterations+1):
            result=self._once(search_run=current,registry_root=registry_path,output_root=output/f'iteration-{number:02d}',
                max_total_chars=max_total_chars,search_budget=budget)
            attempts.append({'iteration':number,'status':result['status'],'report_path':result['report_path'],
                'candidate':version_ref(result['candidate']) if result['candidate'] else None})
            if result['status']!='counterexample_retained' or number==max_iterations: break
            current=Path(result['regression']['run_path'])
        result['iterations']=attempts
        write_json_new(output/'verification.json',{'schema_version':1,'iterations':attempts,'status':result['status'],
            'formal_verification':False,'human_approvals_created':0,'real_api_calls':0})
        return result

    def _once(self,*,search_run,registry_root,output_root,max_total_chars,search_budget):
        storage=SearchStorage(output_root,[search_run]); registry=RefinementRegistry(registry_root)
        result={'status':'failed','candidate':None,'critic':None,'regression':None,'report':None,'report_path':None}
        data=None; catalog=[]; selected=[]; generated=None; outcome=None; refinement=None; committed=None; error=None
        try:
            data=CounterexampleAnalyzer().analyze(search_run); data['registry_root']=str(registry_root)
            parent=data['candidate']; project=parent['project_id']; p=parent['payload']; cid=p['conjecture_id']
            current=registry.register_base(data)
            if current['payload']!=p: raise RefinementError('stale_parent_version','stale')
            registry.validate_originals(project,cid)
            storage.save('analysis.json',data['analysis'],'counterexample_analysis')
            snapshot=v.make_record('refinement_counterexample_snapshot',project,{
                'candidate':version_ref(parent),'search_run_artifact':data['analysis']['payload']['source_run'],
                'witness_artifacts':data['witness_artifacts'],'formal_verification':False})
            storage.save('source-snapshot.json',snapshot,'source_snapshot')
            catalog=RestrictionCatalog().build(data); storage.save('restriction-catalog.json',catalog,'restriction_catalog')
            if not any(r['eligible'] for r in catalog): raise RefinementError('no_nonvacuous_model_condition','no_supported_refinement')
            run_id=str(uuid4()); generated=self.proposer.propose(data,catalog,storage,run_id=run_id,max_total_chars=max_total_chars)
            if generated['status']!='completed':
                outcome=self.proposer.finish(generated,storage)
                raise RefinementError(generated['error'],generated['status'])
            selected=generated['proposal']['restrictions']
            ast=RestrictionCatalog.apply(p['formal_ast'],selected)
            validate_ast(ast,sources=data['context'].sources,catalog=data['context'].catalog)
            cp=copy.deepcopy(p); cp.update(origin='refinement',version=p['version']+1,parent_version=version_ref(parent),
                generation_run_id=run_id,formal_ast=ast,mathematical_statement=render_ast(ast),
                natural_language='Unproved conjecture on the listed finite domain: '+render_ast(ast),
                title='Finite-domain refinement: '+p['title'],status='schema_validated',as_of_event_seq=p['as_of_event_seq']+4)
            cp['variables'],cp['quantifiers'],cp['conclusion']=projections(ast)
            cp['uncertainties']=list(dict.fromkeys([*p['uncertainties'],*generated['proposal']['raw']['uncertainties'],
                'Model-derived domain conditions are not proofs of optimized DP sufficiency; post-hoc finite evidence only.']))
            cp['candidate_content_hash']=candidate_hash(cp)
            candidate=v.make_record('conjecture_candidate',project,cp); validate_versioned_candidate(candidate)
            storage.save('proposal-candidate.json',candidate,'uncommitted_candidate_proposal')
            outcome=self.proposer.finish(generated,storage,candidate)
            changes=[]
            for field,kind in [('formal_ast','quantifier'),('mathematical_statement','wording'),('natural_language','wording'),
                ('variables','quantifier'),('quantifiers','quantifier'),('conclusion','conclusion')]:
                if p[field]!=cp[field]: changes.append({'path':'/'+field,'before_subtree_hash':v.canonical_hash(p[field]),
                    'after_subtree_hash':v.canonical_hash(cp[field]),'change_kind':kind,
                    'reason':'Select the exact finite domain of supplied model-derived conditions; retain the complete original predicate and all evidence.'})
            refinement_id=str(uuid4())
            refinement=v.make_record('conjecture_refinement',project,{'refinement_id':refinement_id,'conjecture_id':cid,
                'original_version':version_ref(parent),'new_version':version_ref(candidate),'changes':changes,
                'reason':generated['proposal']['raw']['rationale'],'trigger':'counterexample',
                'triggering_record_refs':[record_ref(snapshot),record_ref(data['analysis'])],
                'original_bundle_ref':p['bundle_ref'],'new_bundle_ref':cp['bundle_ref'],'new_evidence_ref_ids':[],
                'retained_conflict_ref_ids':cp['contradicting_evidence'],'generation_run_id':run_id,
                'author':{'kind':'system','identifier':'phase4b-offline-refinement'},'new_status':'draft'},refinement_id)
            validate_refinement(refinement)
            audited=VersionedCritic().evaluate(candidate,data,snapshot)
            storage.save('critic.json',audited,'versioned_critic')
            CounterexampleAnalyzer().analyze(search_run)  # freshness after provider response, before publication
            committed=registry.commit(parent=parent,candidate=candidate,refinement=refinement,critic=audited['report'],
                generation_outcome=outcome,restrictions=selected,analysis=data['analysis'],source_snapshot=snapshot)
            candidate=committed['candidate']; result.update(candidate=candidate,critic=audited['report'])
            storage.save('candidate.json',candidate,'new_candidate'); storage.save('refinement.json',refinement,'refinement_record')
            if audited['report']['payload']['verdict']!='pass_with_limits': raise RefinementError('revision_critic_blocked','critic_blocked')
            spec=copy.deepcopy(data['source_spec']); spec.update(search_mode='conjecture_domain',variable_domains={},parameter_domains={},
                extension_acknowledged=False,stop_on_first_witness=False)
            spec['authorization']={'mode':'refinement_regression','registry_path':committed['commit_path'],
                'critic_report_ref':record_ref(audited['report']),'human_review_ref':None}
            spec['approved_source_roots']=list(dict.fromkeys([*spec['approved_source_roots'],str(registry_root)]))
            spec.update(search_budget)
            regression=VersionedCounterexampleSearchService(optimizer=self.optimizer).search(candidate=candidate,
                evidence_bundle=data['bundle_path'],search_spec=spec,output_root=storage.root/'regression')
            result['regression']=regression; status=regression['run']['search_status']
            if not verify_versioned_run(regression['run_path'])['valid']: raise RefinementError('regression_artifact_invalid','failed')
            if status=='no_counterexample_in_tested_domain' and regression['run']['payload']['complete']: result['status']='completed'
            elif status=='witness_validated': result['status']='counterexample_retained'
            elif status=='stale': result['status']='stale'
            else: result['status']='regression_inconclusive'
        except RefinementError as exc: result['status']=exc.status; error=exc.code
        except (ValueError,TypeError,KeyError,OSError,OverflowError): result['status']='failed'; error='refinement_validation_or_storage_failed'
        if generated is not None and outcome is None and 'outcome' not in generated:
            generated['status']='output_invalid'; generated['error']=error or 'invalid_restriction'
            outcome=self.proposer.finish(generated,storage)
        storage.register_tree(storage.root/'generation')
        project=data['candidate']['project_id'] if data else self._safe_project(search_run)
        report=v.make_record('conjecture_refinement_report',project,{'status':result['status'],'error_code':error,
            'original_version':version_ref(data['candidate']) if data else None,
            'new_version':version_ref(result['candidate']) if result['candidate'] else None,
            'analysis_ref':record_ref(data['analysis']) if data else None,'refinement_ref':record_ref(refinement) if refinement else None,
            'generation_outcome_ref':record_ref(outcome) if outcome else None,'restrictions':selected,
            'source_search_run':str(search_run),'registry_commit_path':committed['commit_path'] if committed else None,
            'critic_report_ref':record_ref(result['critic']) if result['critic'] else None,
            'regression_run_path':result['regression']['run_path'] if result['regression'] else None,
            'regression_status':result['regression']['run']['search_status'] if result['regression'] else None,
            'witness_membership':audited['witness_membership'] if committed else [],
            'retained_conflict_ref_ids':data['analysis']['payload']['retained_conflict_ref_ids'] if data else [],
            'human_approvals_created':0,'evidence_level':'experimentally_observed','formal_verification':False,
            'limitations':['A narrowed finite statement does not repair or prove the original claim.',
                'Post-hoc structural conditions are hypotheses; no independent holdout or continuous parameter generalization.',
                'Automatic regression is a bounded controller capability, not a human acceptance or proof-handoff authorization.']})
        ref=storage.save('refinement-report.json',report,'refinement_report'); result.update(report=report,report_path=ref['path'])
        storage.save('verification.json',{'status':result['status'],'report_path':ref['path'],'report_sha256':ref['file_sha256'],
            'candidate':version_ref(result['candidate']) if result['candidate'] else None,
            'artifact_manifest':storage.artifacts.copy(),'formal_verification':False},'iteration_verification')
        return result

    @staticmethod
    def _safe_project(search_run):
        from .analysis import read
        record=read(search_run); v._uuid(record['project_id'],'project'); return record['project_id']
