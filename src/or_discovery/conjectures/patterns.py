"""Deterministic mining of finite numerical evidence; no experiments or LLM."""
from collections import defaultdict
import copy
import hashlib
import json
import math
from pathlib import Path
from uuid import uuid4

from ..storage import write_json_new
from .contracts import EvidenceBundle, _Contract
from .evidence import EvidenceClosureService
from .paths import SourcePolicy
from . import validation as v
from .property_mapping import TEMPLATES, map_property, row_template
from .ast import (ASTError, validate_ast, integer, variable, finite_set, quantified,
                  observed, NAT, STATE, REAL, VALUE_KEY, EPSILON_KEY, SIGNATURES)

MINER_VERSION = '1.0.0'
DEDUP_KEY = 'experiment_model_period_state_stencil_tolerance'
PATTERN_KEYS = {'pattern_id','bundle_ref','pattern_fingerprint','property_type','mathematical_expression',
    'formal_ast','model_scope','parameter_domain','detector_configuration','supporting_report_refs',
    'contradicting_report_refs','inconclusive_report_refs','counterexample_refs','coverage','evidence_status',
    'limitations','miner_version','miner_source_hash','evidence_level','formal_verification'}
COVERAGE_KEYS = {'checked_stencil_count','participating_state_count','tested_periods','decision_stencil_count',
    'terminal_stencil_count','missing_stencil_count','coverage_ref_ids','deduplication_key'}


def source_hash():
    directory = Path(__file__).parent
    return v.canonical_hash({name:v.file_sha256(directory/name) for name in
            ('patterns.py','property_mapping.py','ast.py','contracts.py','validation.py','evidence.py','paths.py')})


def _tolerance(value):
    if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=0.01:
        raise ValueError('Tolerance must be a finite number in [0,.01].')


def validate_pattern(record):
    """Closed Phase 0 schema. Cross-source/AST semantic validation is in mine()."""
    v.validate_envelope(record,record_type='pattern_candidate')
    p=v._obj(record['payload'],PATTERN_KEYS,'PatternCandidate')
    v._literal(p['pattern_id'],record['record_id'],'pattern_id')
    ref=v._obj(p['bundle_ref'],{'record_type','record_id','content_sha256'},'bundle_ref')
    v._literal(ref['record_type'],'evidence_bundle','bundle_ref.type'); v._uuid(ref['record_id'],'bundle id'); v._sha(ref['content_sha256'],'bundle hash')
    v._enum(p['property_type'],set(TEMPLATES),'property_type')
    v._text(p['mathematical_expression'],'mathematical_expression')
    for key in ('miner_version','miner_source_hash','pattern_fingerprint'):
        (v._text if key=='miner_version' else v._sha)(p[key],key)
    v._literal(p['evidence_level'],'experimentally_observed','evidence_level')
    v._literal(p['formal_verification'],False,'formal_verification')
    v._enum(p['evidence_status'],{'observed_support','observed_conflict','mixed','inconclusive'},'evidence_status')
    for key,limit in (('supporting_report_refs',1000),('contradicting_report_refs',1000),('inconclusive_report_refs',1000),('counterexample_refs',10000)):
        for rid in v._array(p[key],key,maximum=limit,unique=True): v._refid(rid,key)
    categories=[set(p[k]) for k in ('supporting_report_refs','contradicting_report_refs','inconclusive_report_refs')]
    if any(categories[i]&categories[j] for i in range(3) for j in range(i)) or not set.union(*categories):
        raise ValueError('Report evidence categories must be nonempty in union and disjoint.')
    expected = 'mixed' if categories[0] and categories[1] else ('observed_conflict' if categories[1] else 'observed_support' if categories[0] else 'inconclusive')
    if expected != p['evidence_status'] or bool(p['counterexample_refs']) != bool(categories[1]):
        raise ValueError('Evidence status / counterexample refs differ from classifications.')
    coverage=v._obj(p['coverage'],COVERAGE_KEYS,'Coverage')
    for key in COVERAGE_KEYS-{'tested_periods','coverage_ref_ids','deduplication_key'}: v._integer(coverage[key],key)
    v._array(coverage['tested_periods'],'tested_periods',maximum=31,unique=True)
    for t in coverage['tested_periods']: v._integer(t,'period',maximum=30)
    if coverage['tested_periods']!=sorted(coverage['tested_periods']): raise ValueError('Periods must be sorted.')
    if coverage['checked_stencil_count'] != coverage['decision_stencil_count']+coverage['terminal_stencil_count']:
        raise ValueError('Period coverage does not sum to checked stencils.')
    for rid in v._array(coverage['coverage_ref_ids'],'coverage_ref_ids',1,1000,unique=True): v._refid(rid,'coverage ref')
    if set(coverage['coverage_ref_ids'])!=set.union(*categories): raise ValueError('Coverage refs must retain all report lineage.')
    v._literal(coverage['deduplication_key'],DEDUP_KEY,'deduplication_key')
    detector=v._obj(p['detector_configuration'],{'axis','direction','mode','periods','tolerance'},'detector_configuration')
    if detector['axis'] is not None: v._integer(detector['axis'],'axis',0,1)
    if detector['direction'] is not None: v._enum(detector['direction'],{'nonincreasing','nondecreasing'},'direction')
    if detector['mode'] is not None: v._enum(detector['mode'],{'order_threshold','own_order','cross_substitution','cross_complement'},'mode')
    _tolerance(detector['tolerance'])
    v._array(detector['periods'],'detector periods',maximum=30,unique=True)
    if detector['periods'] != coverage['tested_periods']: raise ValueError('Detector periods differ from actual checked periods.')
    scope=v._obj(p['model_scope'],{'scope_kind','model_id','model_versions','model_hashes','definition_ref_ids','configuration_refs','assumption_ids','semantic_bindings','precision','scope_status'},'ModelScope')
    v._enum(scope['scope_kind'],{'single_model','explicit_model_family'},'scope kind'); v._text(scope['model_id'],'model id')
    for item in v._array(scope['model_versions'],'versions',1,16,unique=True): v._text(item,'model version')
    for item in v._array(scope['model_hashes'],'hashes',1,100,unique=True): v._sha(item,'model hash')
    for key in ('definition_ref_ids','configuration_refs'):
        for rid in v._array(scope[key],key,1,100,unique=True): v._refid(rid,key)
    v._literal(scope['assumption_ids'],[],'assumption_ids')
    v._enum(scope['scope_status'],{'resolved','unresolved'},'scope_status')
    for binding in v._array(scope['semantic_bindings'],'semantic_bindings',1,128):
        v._obj(binding,{'symbol_id','semantic_key','definition_ref_ids','parameter_path','bound_value'},'SemanticBinding')
        v._text(binding['symbol_id'],'symbol_id'); v._text(binding['semantic_key'],'semantic_key')
        for rid in v._array(binding['definition_ref_ids'],'definition refs',1,16,unique=True): v._refid(rid,'definition ref')
        if not set(binding['definition_ref_ids'])<=set(scope['definition_ref_ids']):
            raise ValueError('Semantic bindings must use the selected model definition references.')
        if binding['parameter_path'] is not None:
            from ..discovery.data import axis_path
            axis_path(binding['parameter_path'])
        v._json_tree(binding['bound_value'])
    precision=v._obj(scope['precision'],{'semantics','source_tolerances','comparison_tolerance','certified_error_bound'},'Precision')
    v._literal(precision['semantics'],'binary64_observation','precision semantics')
    v._literal(precision['certified_error_bound'],False,'certified_error_bound'); _tolerance(precision['comparison_tolerance'])
    if precision['comparison_tolerance']!=detector['tolerance']: raise ValueError('Precision tolerance differs.')
    exps={}
    for item in v._array(precision['source_tolerances'],'source tolerances',1,100):
        v._obj(item,{'experiment_ref_id','absolute_tolerance'},'SourceTolerance'); v._refid(item['experiment_ref_id'],'experiment ref'); _tolerance(item['absolute_tolerance'])
        if item['experiment_ref_id'] in exps: raise ValueError('Duplicate source precision.')
        exps[item['experiment_ref_id']]={'binding':{'model_hash':next((x['model_hash'] for x in p['parameter_domain']['tested_points'] if x['experiment_ref_id']==item['experiment_ref_id']),None)}}
    v._validate_domain(p['parameter_domain'],exps)
    if set(exps)!=set(scope['configuration_refs']) or set(scope['model_hashes'])!={x['model_hash'] for x in p['parameter_domain']['tested_points']}:
        raise ValueError('Scope/configuration point identities differ.')
    if scope['scope_kind']=='single_model' and len(scope['model_hashes'])!=1:
        raise ValueError('A single model cannot silently cover multiple model hashes.')
    if scope['scope_status']=='resolved' and p['formal_ast'] is None:
        raise ValueError('Unmapped AST semantics cannot be marked resolved.')
    for text in v._array(p['limitations'],'limitations',1,100): v._text(text,'limitation')
    if p['formal_ast'] is not None:
        # Closed AST/type/scope checks on deserialization, full source/domain checks
        # additionally run while mining the verified Bundle (not an authenticity claim).
        known={rid:None for rid in set(scope['definition_ref_ids'])|set.union(*categories)}
        catalog={b['symbol_id']:{'semantic_key':b['semantic_key'],'definition_ref':b['definition_ref_ids'][0]}
                 for b in scope['semantic_bindings']}
        validate_ast(p['formal_ast'],sources=known,catalog=catalog,_structure_only=True)
    expected=v.canonical_hash({k:val for k,val in p.items() if k not in {'pattern_id','pattern_fingerprint'}})
    if expected!=p['pattern_fingerprint']: raise ValueError('Pattern fingerprint mismatch.')
    return record


class PatternCandidate(_Contract):
    _validate=staticmethod(validate_pattern)


def _experiment_identity(record):
    """Identical saved results/reproductions are one observation, not extra votes."""
    return v.canonical_hash({k:record[k] for k in ('model_hash','configuration','code_provenance','result_hash','numerical_tolerance')})


def _fixed_condition(record, axes):
    configuration=copy.deepcopy(record['configuration'])
    for axis in axes:
        parts=axis.split('.')
        if parts[0] not in configuration:
            raise ValueError('Derived demand moment axes require a separately confirmed family mapping; unsupported in Phase 1B.')
        if len(parts)==1: configuration[parts[0]]='<explicitly varied>'
        else: configuration[parts[0]][int(parts[1])]='<explicitly varied>'
    value={'configuration':configuration,'model_id':record['model_id'],'model_version':record['model_version'],
           'assumptions':record['model_description']['assumptions'],'code_provenance':record['code_provenance'],
           'solver_config':record['solver_config'],'random_seed':record['random_seed'],
           'numerical_tolerance':record['numerical_tolerance']}
    if not axes: value['model_hash']=record['model_hash']
    return value


def _missing_count(units, identities):
    """Deduplicate complete missing witnesses; truncated previews cannot be unioned."""
    by_identity=defaultdict(dict)
    for unit in units:
        coverage=unit['coverage']; count=coverage.get('missing_stencils')
        if type(count) is not int or count<0: raise ValueError('Unknown missing_stencil_count; not zero.')
        missing=coverage.get('missing_stencil_examples')
        descriptor={'count':count,'examples':missing,
                    'checked':[{'period':i['row']['period'],'states':i['row']['states'],
                                'coefficients':i['row'].get('coefficients'),'step':i['row'].get('step')}
                               for i in unit['rows']],
                    'requested_periods':coverage.get('requested_periods')}
        by_identity[identities[unit['experiment_id']]][v.canonical_hash(descriptor)]=(count,missing)
    total=0
    for summaries in by_identity.values():
        values=list(summaries.values())
        if len(values)==1:
            total+=values[0][0]
        elif all(type(examples) is list and len(examples)==n for n,examples in values):
            total+=len({v.canonical_hash(example) for _,examples in values for example in examples})
        else:
            raise ValueError('Missing-stencil previews overlap ambiguously; exact union count is unknown.')
    return total


def _symbol(name, sort, kind='variable', ref=None, key=None):
    return {'symbol_id':name,'display_name':name,'kind':kind,'sort':sort,'definition_ref':ref,
            'binding':'quantified' if kind=='variable' else 'declared_function','semantic_key':key}


def _tuple(state): return {'node_type':'Tuple','items':[integer(x) for x in state]}


def _build_ast(rows, mapping, sources, experiments, exp_refs, tolerance):
    symbols, catalog, bindings, clauses = [],{},[],[]
    def function(key, eid):
        rid=exp_refs[eid]; name=('V_' if key==VALUE_KEY else 'A_')+rid[2:18]
        if name not in catalog:
            args,result=SIGNATURES[key]
            symbols.append(_symbol(name,{'name':'Function','arguments':args,'result':result},'function',rid,key))
            catalog[name]={'definition_ref':rid,'semantic_key':key,'allowed_calls':set()}
            bindings.append({'symbol_id':name,'semantic_key':key,'definition_ref_ids':[rid],
                             'parameter_path':None,'bound_value':{'experiment_id':eid,'model_hash':experiments[eid]['model_hash']}})
        return name
    def call(key,eid,period,state,report_id):
        name=function(key,eid)
        args=[integer(period),_tuple(state)]
        if key==EPSILON_KEY: args.append(observed(tolerance,report_id))
        catalog[name]['allowed_calls'].add(v.canonical_hash(args))
        return {'node_type':'FunctionApplication','function_id':name,'arguments':args}
    if len(rows)>64:
        raise ValueError('Finite AST encoding exceeds 64 clauses; evidence is retained with formal_ast=null.')
    for i,item in enumerate(rows):
        row=item['row']; eid=row['experiment_id']; rid=item['report_ref']; period=row['period']
        if row['difference'] is None: raise ValueError('An undecided row has no supported numeric predicate.')
        if mapping['underlying_property']=='threshold_structure':
            response=1-mapping['axis'] if mapping['mode'].startswith('cross_') else mapping['axis']
            a,b=f'a{i}',f'b{i}'
            symbols.extend([_symbol(a,STATE),_symbol(b,STATE)])
            component=lambda name: {'node_type':'IndexedVariable','base':variable(name),'index':integer(response)}
            body={'node_type':'Inequality','operator':'ge' if mapping['mode']=='cross_substitution' else 'le',
                  'left':{'node_type':'Subtraction','left':component(b),'right':component(a)},'right':integer(0)}
            body=quantified('ForAll',b,call(EPSILON_KEY,eid,period,row['states'][1],rid),body)
            body=quantified('ForAll',a,call(EPSILON_KEY,eid,period,row['states'][0],rid),body)
        else:
            terms=[]
            for coefficient,state in zip(row['coefficients'],row['states']):
                term=call(VALUE_KEY,eid,period,state,rid)
                if coefficient!=1: term={'node_type':'Multiplication','factors':[integer(coefficient),term]}
                terms.append(term)
            le=row['inequality']=='difference <= tolerance'
            bound=observed(tolerance,rid)
            if not le: bound={'node_type':'Subtraction','left':integer(0),'right':bound}
            body={'node_type':'Inequality','operator':'le' if le else 'ge','left':{'node_type':'Addition','terms':terms},'right':bound}
        clauses.append({'node_type':'Implication','antecedent':{'node_type':'Comparison','operator':'eq','left':variable('stencil'),'right':integer(i)},'consequent':body})
    if not clauses: raise ValueError('No checked stencil; an empty quantified domain is not support.')
    symbols.append(_symbol('stencil',NAT))
    body=clauses[0] if len(clauses)==1 else {'node_type':'LogicalAnd','operands':clauses}
    ast={'schema_version':1,'record_type':'mathematical_expression','symbols':sorted(symbols,key=lambda s:s['symbol_id']),
         'expression':quantified('ForAll','stencil',finite_set([integer(i) for i in range(len(clauses))],NAT),body)}
    validate_ast(ast,sources=sources,catalog=catalog)
    return ast,bindings


class MathematicalPatternMiner:
    def __init__(self):
        self.audit={}

    def mine(self, evidence_bundle, config=None):
        config=dict(config or {})
        if set(config)-{'bundle_path','varying_axes','approved_source_roots','experiments_roots'}:
            raise ValueError('Unknown miner configuration; no implicit generalization is allowed.')
        path=Path(evidence_bundle if isinstance(evidence_bundle,(str,Path)) else config.get('bundle_path',''))
        if not isinstance(evidence_bundle,(str,Path)) and not config.get('bundle_path'):
            raise ValueError('A Phase 1A saved bundle_path is required; an unchecked dictionary is not evidence.')
        service=EvidenceClosureService()
        checked=service.revalidate(path,approved_source_roots=config.get('approved_source_roots'),experiments_roots=config.get('experiments_roots'))
        if not checked['valid']: raise ValueError('Phase 1A validation failed: '+str(checked['errors']))
        root=path.absolute().parent.parent
        policy=SourcePolicy([str(root)],[str(root)],None)
        bundle=EvidenceBundle.from_dict(v.strict_json_loads(policy.read(path.absolute()))).to_dict()
        if bundle['content_sha256']!=checked['bundle_content_sha256']:
            raise ValueError('Bundle changed after Phase 1A revalidation.')
        if not isinstance(evidence_bundle,(str,Path)):
            supplied=evidence_bundle.to_dict() if hasattr(evidence_bundle,'to_dict') else evidence_bundle
            if supplied!=bundle: raise ValueError('Input object differs from its validated saved Bundle.')
        payload=bundle['payload']
        self._project_id=bundle['project_id']
        if payload['freshness']!='current' or payload['completeness']=='failed': raise ValueError('Failed/stale bundles cannot be mined.')
        self.audit={'miner_version':MINER_VERSION,'miner_source_hash':source_hash(),
            'bundle_ref':{'record_type':'evidence_bundle','record_id':bundle['record_id'],'content_sha256':bundle['content_sha256']},
            'validation':checked,'supported_templates':list(TEMPLATES),'unsupported':[], 'issues':[],
            'groups':[],'deduplication':{'key':DEDUP_KEY,'raw_rows':0,'unique_stencils':0},
            'limitations':['Numerical evidence on saved finite points only; no proof or continuous extrapolation.',
                           'Original source freshness is rechecked only with explicit approved_source_roots.']}
        if payload['completeness']!='complete_for_explicit_request':
            self.audit['issues'].append({'code':'incomplete_bundle','details':'Phase 1A completeness is partial; no candidate is emitted.'})
            return []
        sources={}; refs={r['ref_id']:r for r in payload['refs']}
        for rid in payload['experiment_refs']+payload['property_report_refs']:
            artifact=refs[rid]['artifact']; raw=policy.read(artifact['snapshot_path'])
            if hashlib.sha256(raw).hexdigest()!=artifact['snapshot_file_sha256']:
                raise ValueError('Snapshot changed after Phase 1A verification.')
            sources[rid]=v.strict_json_loads(raw)
        experiments={sources[rid]['experiment_id']:sources[rid] for rid in payload['experiment_refs']}
        exp_refs={sources[rid]['experiment_id']:rid for rid in payload['experiment_refs']}
        identities={eid:_experiment_identity(record) for eid,record in experiments.items()}
        counter={(r['binding']['property_id'],r['binding']['row_index']):rid for rid,r in refs.items() if r['kind']=='counterexample'}
        groups=defaultdict(list)
        varying=config.get('varying_axes',[])
        if type(varying) is not list or len(varying)>12: raise ValueError('varying_axes must be an explicit list of at most 12 axes.')
        for rid in sorted(payload['property_report_refs']):
            report=sources[rid]; mapping=map_property(report,varying_axes=varying)
            if mapping['status']=='unsupported':
                self.audit['unsupported'].append({'report_ref':rid,'reasons':mapping['reasons']}); continue
            if not mapping['coverage_available']:
                self.audit['issues'].append({'code':'unknown_coverage','report_ref':rid,'details':'Missing counts are unknown, not zero.'}); continue
            for claim in report['tested_experiments']:
                eid=claim['experiment_id']; record=experiments[eid]
                selected=[{'row':row,'row_index':i,'report_ref':rid} for i,row in enumerate(report['difference_values']) if row['experiment_id']==eid]
                coverage=report['coverage']
                if report['property_type']=='parameter_sensitivity':
                    per=next(x for x in report['metadata']['per_experiment_results'] if x['experiment_id']==eid)
                    coverage=per['coverage']
                domain=[{'period':t,'role':'terminal' if t==record['horizon'] else 'decision',
                         'states':sorted({tuple(s) for r in selected if r['row']['period']==t for s in r['row']['states']})}
                        for t in sorted({r['row']['period'] for r in selected})]
                # JSON roundtrip makes tuple state sets a canonical finite JSON projection.
                domain=v.strict_json_loads(json.dumps(domain))
                try: fixed=_fixed_condition(record,mapping['varying_axes'])
                except ValueError as exc:
                    self.audit['unsupported'].append({'report_ref':rid,'reasons':[str(exc)]}); continue
                conditions={'fixed_conditions':fixed,'property_type':mapping['property_type'],
                    'template':mapping['underlying_property'],'axis':mapping['axis'],'direction':mapping['direction'],
                    'mode':mapping['mode'],'tolerance':report['tolerance'],'quantifier':mapping['quantifier'],
                    'action_semantics':mapping['action_semantics'],'actual_tested_domain':domain,'varying_axes':mapping['varying_axes']}
                key=v.canonical_hash(conditions)
                groups[key].append({'report_ref':rid,'report':report,'mapping':mapping,'experiment_id':eid,
                                    'rows':selected,'coverage':coverage,'conditions':conditions,'domain':domain})
        result=[]
        for group_id, units in sorted(groups.items()):
            try:
                pattern, audit=self._group(bundle,group_id,units,experiments,exp_refs,identities,counter,sources)
                result.append(pattern); self.audit['groups'].append(audit)
            except (ValueError,KeyError,TypeError) as exc:
                self.audit['issues'].append({'code':'unresolved_group','group_id':group_id,'details':str(exc)})
        self.audit['pattern_count']=len(result)
        return result

    def _group(self,bundle,group_id,units,experiments,exp_refs,identities,counter,sources):
        mapping=units[0]['mapping']; conditions=units[0]['conditions']; tol=units[0]['report']['tolerance']
        lineage=[]; unique={}; unsupported=[]
        categories=defaultdict(set); counter_refs=set()
        for unit in units:
            report=unit['report']; rid=unit['report_ref']
            # An aggregate sensitivity report's original status is retained in audit;
            # its per-experiment statuses are used in separately partitioned groups.
            states=[item['row']['status'] for item in unit['rows']]
            status='violated' if 'violated' in states else 'inconclusive' if not states or 'inconclusive' in states else 'holds_on_tested_domain'
            categories[status].add(rid)
            for item in unit['rows']:
                row=item['row']; eid=row['experiment_id']
                if row['difference'] is not None and 'coefficients' in row:
                    difference=math.fsum(c*x for c,x in zip(row['coefficients'],row['values']))
                    if difference!=row['difference']:
                        raise ValueError('Saved difference disagrees with its actual numerical stencil.')
                    expected=('violated' if (difference>tol if row['inequality']=='difference <= tolerance' else difference < -tol)
                              else 'holds_on_tested_domain')
                    if row['status']!='inconclusive' and expected!=row['status']:
                        raise ValueError('Saved status disagrees with its numerical inequality.')
                stencil={k:row.get(k) for k in ('states','coefficients','step','inequality')}
                key=v.canonical_hash({'experiment':identities[eid],'model':experiments[eid]['model_hash'],
                    'period':row['period'],'state':row['states'][0],'stencil':stencil,'tolerance':tol})
                lineage.append({'deduplication_hash':key,'report_ref':rid,'row_pointer':f"/difference_values/{item['row_index']}",
                                'experiment_ref':exp_refs[eid],'experiment_id':eid,'status':row['status']})
                if row['status']=='violated': counter_refs.add(counter[(report['property_id'],item['row_index'])])
                reason=row_template(row,mapping,tol)
                if reason: unsupported.append(reason)
                elif mapping['underlying_property']=='threshold_structure' and row['difference'] is not None:
                    violation=row['difference']<0 if mapping['mode']=='cross_substitution' else row['difference']>0
                    if row['status']!='inconclusive' and (row['status']=='violated')!=violation:
                        raise ValueError('Action status differs from the saved response inequality.')
                previous=unique.get(key)
                if previous and any(previous['row'].get(k)!=row.get(k) for k in ('values','difference','status','action_values')):
                    raise ValueError('Duplicate observation has inconsistent numeric judgments; no independent support is inferred.')
                unique.setdefault(key,item)
        # A single report may cover several explicitly varied experiments with conflicting statuses.
        # Assign its report ref to the strongest status, while retaining all row lineage.
        conflicts=categories['violated']; undecided=categories['inconclusive']-conflicts
        support=categories['holds_on_tested_domain']-conflicts-undecided
        evidence_status='mixed' if support and conflicts else 'observed_conflict' if conflicts else 'observed_support' if support else 'inconclusive'
        rows=[unique[k] for k in sorted(unique)]
        periods=sorted({r['row']['period'] for r in rows})
        if len(periods)>30: raise ValueError('Frozen detector_configuration permits at most 30 periods; no truncation.')
        participants={(identities[r['row']['experiment_id']],r['row']['period'],tuple(s)) for r in rows for s in r['row']['states']}
        decision=sum(r['row']['period']<experiments[r['row']['experiment_id']]['horizon'] for r in rows)
        coverage={'checked_stencil_count':len(rows),'participating_state_count':len(participants),
            'tested_periods':periods,'decision_stencil_count':decision,'terminal_stencil_count':len(rows)-decision,
            'missing_stencil_count':_missing_count(units,identities),'coverage_ref_ids':sorted(support|conflicts|undecided),'deduplication_key':DEDUP_KEY}
        exp_ids=sorted({u['experiment_id'] for u in units}); selected_refs=sorted(exp_refs[e] for e in exp_ids)
        points=[copy.deepcopy(p) for p in bundle['payload']['parameter_domain']['tested_points'] if p['experiment_ref_id'] in selected_refs]
        points.sort(key=lambda p:p['experiment_ref_id'])
        fixed_hash=v.canonical_hash(conditions['fixed_conditions'])
        parameter_domain={'tested_points':points,'proposed_domain':None,'domain_kind':'finite_tested_points',
            'varying_axes':mapping['varying_axes'],'compatibility':{'status':'compatible',
            'groups':[{'group_id':group_id,'experiment_ref_ids':selected_refs,'fixed_condition_hash':fixed_hash,'varying_axes':mapping['varying_axes']}],
            'reason':'Exact fixed conditions, provenance, tolerance, quantifier, periods and finite participating-state domain agree; checked stencils retain separate lineage.'},
            'extrapolation':{'proposed':False,'reason':None,'verified':False}}
        ast=None; bindings=[]
        if not unsupported:
            try: ast,bindings=_build_ast(rows,mapping,sources,experiments,exp_refs,tol)
            except (ValueError,ASTError) as exc: unsupported.append(str(exc))
        if not bindings:
            bindings=[{'symbol_id':'V_'+exp_refs[e][2:18],'semantic_key':VALUE_KEY,
                       'definition_ref_ids':[exp_refs[e]],'parameter_path':None,
                       'bound_value':{'experiment_id':e,'model_hash':experiments[e]['model_hash']}} for e in exp_ids]
        limits=['Only the listed finite parameter points and saved reachable stencils were tested; no theorem or interpolation.',
                'Duplicate reports and identical saved experiment results are not independent support votes.',
                'Float comparison tolerance is not a certified error bound.',
                'Original source freshness was not rechecked unless explicitly authorized in mining configuration.']
        limits.extend(sorted(set(text for u in units for text in u['report']['limitations'])))
        if coverage['terminal_stencil_count']: limits.append('Terminal stencils are explicitly retained; terminal-only evidence says nothing about decision periods.')
        if undecided: limits.append('Inconclusive reports remain unresolved even when other reports provide support.')
        limits.extend('Unsupported AST: '+reason for reason in sorted(set(unsupported)))
        if len(limits)>100: raise ValueError('Limitations exceed the frozen count limit; no truncation.')
        scope={'scope_kind':'explicit_model_family' if len({experiments[e]['model_hash'] for e in exp_ids})>1 else 'single_model',
            'model_id':experiments[exp_ids[0]]['model_id'],'model_versions':sorted({experiments[e]['model_version'] for e in exp_ids}),
            'model_hashes':sorted({experiments[e]['model_hash'] for e in exp_ids}),'definition_ref_ids':selected_refs,
            'configuration_refs':selected_refs,'assumption_ids':[],'semantic_bindings':bindings,
            'precision':{'semantics':'binary64_observation','source_tolerances':[{'experiment_ref_id':exp_refs[e],
                'absolute_tolerance':experiments[e]['numerical_tolerance']} for e in sorted(exp_ids,key=lambda e:exp_refs[e])],
                'comparison_tolerance':tol,'certified_error_bound':False},'scope_status':'resolved' if ast is not None else 'unresolved'}
        role_text='/'.join(sorted({entry['role'] for entry in conditions['actual_tested_domain']})) or 'no checked period'
        inequality='>= -epsilon' if mapping['underlying_property'] in {'discrete_convexity','supermodularity'} or mapping['direction']=='nondecreasing' else '<= epsilon'
        description=f"{mapping['property_type']} ({mapping['underlying_property']}): forall listed checked stencils in {role_text} periods {periods}; "
        if mapping['underlying_property']=='threshold_structure':
            if mapping['mode']=='order_threshold':
                description+=f"order/no-order invariance and forced-indicator comparisons on epsilon-optimal sets, axis={mapping['axis']}; ambiguous states remain unresolved."
            else:
                description+=f"all epsilon-optimal action pairs, mode={mapping['mode']}, axis={mapping['axis']}; not existence of a global selection."
        else: description+=f"stored finite difference {inequality}, axis={mapping['axis']}; steps and exact locations are in the AST/lineage."
        pid=str(uuid4())
        payload={'pattern_id':pid,'bundle_ref':self.audit['bundle_ref'],'pattern_fingerprint':'0'*64,
            'property_type':mapping['property_type'],'mathematical_expression':description,'formal_ast':ast,
            'model_scope':scope,'parameter_domain':parameter_domain,'detector_configuration':{'axis':mapping['axis'],
             'direction':mapping['direction'],'mode':mapping['mode'],'periods':periods,'tolerance':tol},
            'supporting_report_refs':sorted(support),'contradicting_report_refs':sorted(conflicts),
            'inconclusive_report_refs':sorted(undecided),'counterexample_refs':sorted(counter_refs),'coverage':coverage,
            'evidence_status':evidence_status,'limitations':limits,'miner_version':MINER_VERSION,
            'miner_source_hash':self.audit['miner_source_hash'],'evidence_level':'experimentally_observed','formal_verification':False}
        payload['pattern_fingerprint']=v.canonical_hash({k:val for k,val in payload.items() if k not in {'pattern_id','pattern_fingerprint'}})
        candidate=PatternCandidate.from_dict(v.make_record('pattern_candidate',bundle['project_id'],payload,pid))
        self.audit['deduplication']['raw_rows']+=len(lineage)
        self.audit['deduplication']['unique_stencils']+=len(rows)
        audit={'group_id':group_id,'grouping_basis':conditions,'lineage':lineage,'coverage':coverage,
            'supporting_report_refs':sorted(support),'contradicting_report_refs':sorted(conflicts),'inconclusive_report_refs':sorted(undecided),
            'counterexample_refs':sorted(counter_refs),'original_report_statuses':{u['report_ref']:u['report']['status'] for u in units},
            'unsupported_ast_reasons':sorted(set(unsupported)),'generator_eligible':ast is not None and not undecided and not conflicts,
            'limitations':limits,'pattern_fingerprint':payload['pattern_fingerprint']}
        return candidate,audit

    def save(self, evidence_bundle, output_root, config=None):
        """Exclusive immutable JSON delivery; no Registry/database writes."""
        patterns=self.mine(evidence_bundle,config)
        bundle_path=Path(evidence_bundle if isinstance(evidence_bundle,(str,Path)) else config['bundle_path']).absolute()
        output=Path(output_root).absolute()
        # SourcePolicy rejects aliases, traversal, reparse points and input/output overlap.
        policy=SourcePolicy([str(bundle_path.parent.parent)],[str(bundle_path.parent.parent)],str(output))
        policy.output(output)
        output.mkdir(parents=True,exist_ok=False)
        saved=[]
        for pattern in patterns:
            record=pattern.to_dict(); path=policy.output(output/'patterns'/(record['record_id']+'.json'))
            write_json_new(path,record)
            saved.append({'path':str(path),'content_sha256':record['content_sha256'],'pattern_fingerprint':record['payload']['pattern_fingerprint']})
        # The project scope comes from the already validated source, no new raw read.
        audit=v.make_record('pattern_mining_audit',self._project_id,self.audit)
        write_json_new(policy.output(output/'audits/pattern-mining-audit.json'),audit)
        counts={key:sum(p.to_dict()['payload']['evidence_status']==key for p in patterns) for key in ('observed_support','observed_conflict','mixed','inconclusive')}
        result={'status':'partial' if self.audit['issues'] or self.audit['unsupported'] or any(g['unsupported_ast_reasons'] for g in self.audit['groups']) else 'passed',
            'pattern_count':len(patterns),'evidence_status_counts':counts,'patterns':saved,
            'bundle_ref':self.audit['bundle_ref'],'miner_version':MINER_VERSION,'miner_source_hash':self.audit['miner_source_hash'],
            'unsupported':self.audit['unsupported'],'issues':self.audit['issues'],
            'evidence_level':'experimentally_observed','formal_verification':False}
        write_json_new(policy.output(output/'verification.json'),result)
        return result

