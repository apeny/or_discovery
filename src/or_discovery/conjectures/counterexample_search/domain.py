"""Explicit finite model grids; conjecture scope never silently grows."""
import copy
from itertools import product

from ...optimization.inventory import create_inventory
from ...optimization.base import model_hash
from ..generation_models import walk
from ..ast import _sort
from .. import validation as v
from .models import SearchIssue
from .evaluator import typed_domain_value


class DomainBuilder:
    @staticmethod
    def build(candidate,source_records,spec):
        p=candidate['payload']; refs=p['model_scope']['configuration_refs']
        if not refs or any(r not in source_records for r in refs): raise SearchIssue('model_binding_unavailable','stale')
        configurations={v.canonical_hash(source_records[r]['configuration']):source_records[r]['configuration'] for r in refs}
        if len(configurations)!=1: raise SearchIssue('multiple_fixed_model_bindings_not_supported','unsupported')
        base=next(iter(configurations.values())); original_hashes=set(p['model_scope']['model_hashes'])
        for rid in refs:
            record=source_records[rid]
            if model_hash(create_inventory(record['configuration']))!=record['model_hash'] or record['model_hash'] not in original_hashes:
                raise SearchIssue('source_model_hash_mismatch','stale')
        symbols={s['symbol_id']:s for s in p['formal_ast']['symbols'] if s['kind']=='variable'}
        for name,domain in spec['variable_domains'].items():
            if name not in symbols or domain['sort']!=symbols[name]['sort']: raise SearchIssue('variable_domain_type_or_scope_mismatch')
            _sort(domain['sort'])
            for value in domain['values']: typed_domain_value(value,domain['sort'])
        paths=sorted(spec['parameter_domains']); choices=[spec['parameter_domains'][path] for path in paths]
        count=1
        for items in choices: count*=len(items)
        if count>100: raise SearchIssue('explicit_parameter_grid_limit','inconclusive')
        cases={}
        for combination in product(*choices) if paths else [()]:
            config=copy.deepcopy(base)
            for path,value in zip(paths,combination):
                parts=path.split('.')
                allowed={'capacity','horizon','initial_inventory','order_cost','holding_cost','lost_sales_cost','terminal_inventory_cost'}
                if parts[0] in allowed and len(parts)==1: config[parts[0]]=copy.deepcopy(value)
                elif parts[0] in allowed-{'capacity','horizon'} and len(parts)==2 and parts[1] in ('0','1'):
                    config[parts[0]][int(parts[1])]=copy.deepcopy(value)
                elif parts[0]=='demand' and len(parts) in (2,3) and parts[1] in ('0','1'):
                    index=int(parts[1])
                    if len(parts)==2: config['demand'][index]=copy.deepcopy(value)
                    elif parts[2] in config['demand'][index] and parts[2]!='family': config['demand'][index][parts[2]]=copy.deepcopy(value)
                    else: raise SearchIssue('unsupported_demand_parameter','unsupported')
                else: raise SearchIssue('unregistered_parameter_path','unsupported')
            try: model=create_inventory(config)
            except (ValueError,TypeError,KeyError): raise SearchIssue('infeasible_model_configuration') from None
            config=model.configuration(); mh=model_hash(model)
            in_original=mh in original_hashes and any(point['configuration']==config for point in p['parameter_domain']['tested_points'])
            if spec['search_mode']=='conjecture_domain' and not in_original: raise SearchIssue('parameter_extension_requires_explicit_mode')
            if any(t>model.horizon for t in spec['period_scope']): raise SearchIssue('period_outside_model_horizon')
            cases[mh]={'configuration':config,'model_hash':mh,'in_original_model_domain':in_original,
                'parameter_values':dict(zip(paths,combination)),'horizon':model.horizon,
                'demand_distribution':model.describe()['demand_distribution'],
                'decision_periods':[t for t in spec['period_scope'] if t<model.horizon],
                'terminal_periods':[t for t in spec['period_scope'] if t==model.horizon]}
        quantifiers=[{'node_path':path,'quantifier':n['node_type'],'symbol_id':n['symbol_id'],'declared_domain':n['domain']}
            for path,n in walk(p['formal_ast']['expression']) if n['node_type'] in {'ForAll','Exists'}]
        return {'schema_version':1,'search_mode':spec['search_mode'],'configurations':[cases[k] for k in sorted(cases)],
            'variable_domains':spec['variable_domains'],'quantified_domains':quantifiers,'period_scope':spec['period_scope'],
            'state_domain':'Only states in the newly solved exact reachable layers; no interpolation.',
            'action_domain':'All nonnegative integer order pairs with q1+q2<=capacity.',
            'enumeration':'deterministic finite explicit parameter Cartesian product; no inferred continuous ranges',
            'random_seed':spec['random_seed'],'random_sampling':False}

