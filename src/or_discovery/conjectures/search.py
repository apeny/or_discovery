"""Independent Phase 4A CLI and public search API; frozen root CLI unchanged."""
from .counterexample_search.search import CounterexampleSearchService
from .counterexample_search.cli import main

__all__=['CounterexampleSearchService','main']

if __name__=='__main__': raise SystemExit(main())
