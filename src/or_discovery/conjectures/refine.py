"""Public Phase 4B API and standalone CLI."""
from .refinement.workflow import ConjectureRefinementService
from .refinement.cli import main

__all__=['ConjectureRefinementService','main']

if __name__=='__main__': raise SystemExit(main())
