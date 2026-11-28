"""Phase 4A finite numerical searches; no conjecture editing or proofs."""


def __getattr__(name):
    if name=='CounterexampleSearchService':
        from .search import CounterexampleSearchService
        return CounterexampleSearchService
    raise AttributeError(name)

