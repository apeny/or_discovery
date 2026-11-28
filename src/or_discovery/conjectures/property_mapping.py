"""Closed mappings of the frozen M4.3 detectors, never formula-string parsing."""
from ..discovery.data import axis_path

TEMPLATES = ('monotonicity', 'discrete_convexity', 'submodularity',
             'supermodularity', 'threshold_structure', 'parameter_sensitivity')
ALIASES = {'convexity': 'discrete_convexity', 'threshold': 'threshold_structure'}


def map_property(report, *, varying_axes=()):
    kind = report.get('property_type')
    metadata = report.get('metadata', {})
    options = metadata
    axes = []
    reasons = []
    underlying = kind
    if kind == 'parameter_sensitivity':
        underlying = ALIASES.get(metadata.get('underlying_property'), metadata.get('underlying_property'))
        options = metadata.get('detector_options', {})
        try:
            axes = sorted({axis_path(a) for a in varying_axes})
            declared = sorted({axis_path(a) for a in report.get('tested_parameter_domain', {}).get('varying_axes', [])})
            if not axes or axes != declared:
                reasons.append('Sensitivity requires explicit varying_axes equal to the saved report declaration.')
        except (ValueError, TypeError):
            reasons.append('Unsupported varying axis.')
    if kind not in TEMPLATES or underlying not in TEMPLATES[:-1]:
        reasons.append('Unsupported structured property type.')
    axis = options.get('axis', 0 if kind == 'parameter_sensitivity' else None)
    direction = options.get('direction', 'nonincreasing' if kind == 'parameter_sensitivity' else None)
    mode = options.get('mode', 'order_threshold' if kind == 'parameter_sensitivity' else None)
    if underlying in {'monotonicity', 'discrete_convexity', 'threshold_structure'}:
        if type(axis) is not int or axis not in (0, 1):
            reasons.append('Explicit inventory axis is missing or invalid.')
    else:
        axis = None
    if underlying == 'monotonicity':
        if direction not in {'nonincreasing', 'nondecreasing'}:
            reasons.append('Explicit monotonicity direction is missing or invalid.')
    else:
        direction = None
    if underlying == 'threshold_structure':
        if mode not in {'order_threshold', 'own_order', 'cross_substitution', 'cross_complement'}:
            reasons.append('Unknown threshold mode.')
        # The frozen detector ALWAYS uses optimal_actions, including epsilon=0.
        if metadata.get('action_set_semantics', 'epsilon') != 'epsilon':
            reasons.append('The saved detector does not establish strict-optimal-set semantics.')
    else:
        mode = None
    coverage = report.get('coverage', {})
    if kind == 'parameter_sensitivity':
        parts = metadata.get('per_experiment_results', [])
        coverage_available = bool(parts) and all(type(p.get('coverage', {}).get('missing_stencils')) is int for p in parts)
    else:
        coverage_available = all(type(coverage.get(k)) is int and coverage[k] >= 0
                                 for k in ('checked_stencils', 'missing_stencils'))
    return {'status': 'unsupported' if reasons else 'supported', 'reasons': reasons,
            'property_type': kind, 'underlying_property': underlying, 'axis': axis,
            'direction': direction, 'mode': mode, 'quantifier': 'forall',
            'action_semantics': 'epsilon' if underlying == 'threshold_structure' else None,
            'varying_axes': axes, 'extrapolation': False, 'coverage_available': coverage_available}


def row_template(row, mapping, tolerance):
    """Validate stored stencils against the fixed template; do not run a detector."""
    states = row['states']
    kind = mapping['underlying_property']
    axis = mapping['axis']
    if kind == 'threshold_structure':
        if mapping['mode'] == 'order_threshold':
            return 'order_threshold invariance/ambiguous indicators are not in this AST slice.'
        if len(states) != 2 or not row.get('action_values'):
            return 'Missing paired action-set witnesses.'
        if states[0][1-axis] != states[1][1-axis] or states[1][axis] <= states[0][axis]:
            return 'Action stencil does not follow the declared inventory axis.'
        response = 1-axis if mapping['mode'].startswith('cross_') else axis
        decreasing = mapping['mode'] != 'cross_substitution'
        expected_text = 'all numerical optimal response differences '+('<= 0' if decreasing else '>= 0')
        if row.get('inequality') != expected_text:
            return 'Stored action quantifier/direction does not match the template.'
        choices = []
        for state, witness in zip(states, row['action_values']):
            if witness.get('state') != state or witness.get('period') != row['period']:
                return 'Action witness location differs.'
            actions = witness.get('optimal_actions')
            if not actions or witness.get('precision', {}).get('absolute_tolerance') != tolerance:
                return 'Action witness optimal set / epsilon is unavailable.'
            q_values=witness.get('q_values', [])
            if not q_values:
                return 'Full saved Q witnesses are unavailable.'
            minimum=min(x['q_value'] for x in q_values)
            expected_actions=sorted(x['action'] for x in q_values if x['q_value']-minimum<=tolerance)
            if sorted(actions)!=expected_actions or witness.get('minimum_q_value')!=minimum:
                return 'Epsilon optimal set differs from the saved Q table.'
            choices.append([a[response] for a in actions])
        difference = max(choices[1])-min(choices[0]) if decreasing else min(choices[1])-max(choices[0])
        if row['difference'] is not None and row['difference'] != difference:
            return 'Action response extremum differs from its all-epsilon witness.'
        return None
    coefficients = {'monotonicity': [-1, 1], 'discrete_convexity': [1, -2, 1],
                    'submodularity': [1, -1, -1, 1], 'supermodularity': [1, -1, -1, 1]}.get(kind)
    if coefficients is None or row.get('coefficients') != coefficients or len(states) != len(coefficients):
        return 'Missing or incompatible stored difference coefficients.'
    x = states[0]
    if kind == 'monotonicity':
        step = row.get('step')
        if type(step) is not int or step < 1:
            return 'Monotonicity requires the actual positive observed step.'
        expected = [x, [s+(step if i == axis else 0) for i, s in enumerate(x)]]
    elif kind == 'discrete_convexity':
        expected = [[s+(k if i == axis else 0) for i, s in enumerate(x)] for k in (0,1,2)]
        if row.get('step') != 1:
            return 'Coordinate convexity requires unit-spaced triplets.'
    else:
        expected = [x, [x[0]+1,x[1]], [x[0],x[1]+1], [x[0]+1,x[1]+1]]
        if row.get('step') != 1:
            return 'Cross differences require present unit squares.'
    if states != expected:
        return 'Stored stencil geometry differs from metadata.'
    le = kind == 'submodularity' or (kind == 'monotonicity' and mapping['direction'] == 'nonincreasing')
    if row.get('inequality') != ('difference <= tolerance' if le else 'difference >= -tolerance'):
        return 'Stored inequality differs from the fixed template.'
    return None

