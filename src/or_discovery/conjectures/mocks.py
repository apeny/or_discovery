"""Structured offline Mock using the same LLMAdapter.complete protocol."""
import copy
import json

from ..llm import LLMResponse
from .validation import strict_json_loads


class ConjectureMockAdapter:
    model='conjecture-mock-v1'

    def complete(self,messages):
        data=strict_json_loads(messages[-1].content)
        maximum=data['request']['max_candidates']
        proposals=[]
        for pattern in data['patterns'][:maximum]:
            p=pattern['payload']
            proposals.append({'title':'Unproved finite-domain '+p['property_type']+' hypothesis',
                'natural_language':'Conjecture: the displayed numerical predicate holds on precisely the listed saved domain, conditional on the supplied model configuration. Known conflicts remain unresolved.',
                'formal_ast':copy.deepcopy(p['formal_ast']),'assumption_ids':[],'proposed_assumptions':[],
                'supporting_evidence':p['supporting_report_refs'],
                'contradicting_evidence':sorted(set(p['contradicting_report_refs']+p['counterexample_refs'])),
                'related_theorem_ref_ids':[],'proposed_domain':None,
                'rationale':'A deterministic structured Mock proposes the supplied pattern as an explicit unproved hypothesis; this is an integration fixture, not mathematical discovery by an actual LLM.',
                'unresolved_questions':['Do the recorded numerical conflicts apply to this hypothesis? Further review has not been performed.'],
                'uncertainties':['Numerical observations are finite and do not prove the conjecture.','This Mock has no reasoning or novelty guarantee.']})
        return LLMResponse(json.dumps({'schema_version':1,'record_type':'conjecture_proposal','proposals':proposals},ensure_ascii=False),self.model,'mock')

