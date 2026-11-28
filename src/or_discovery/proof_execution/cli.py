"""M4.6 entry point; no M4.5 command or package is modified."""
import argparse
import json
import sys

from .backends import capabilities, reject_native_execution
from .config import load_settings
from .service import ProofExecutionService


def parser():
    p = argparse.ArgumentParser(prog="python -m or_discovery.proof_execution",
                                description="Automatic local proof-file handoff and independent Lean checking; no model calls.")
    p.add_argument("--env-file", default=".env")
    commands = p.add_subparsers(dest="command", required=True)
    s = commands.add_parser("capabilities")
    s.add_argument("--backend", choices=["danus", "archon"], required=True)
    for name in ("dispatch", "run"):
        s = commands.add_parser(name)
        s.add_argument("--package", required=True)
        s.add_argument("--backend", choices=["danus", "archon"], required=True)
        s.add_argument("--output-root", required=True)
        s.add_argument("--allow-test-fixture", action="store_true")
        s.add_argument("--native", action="store_true", help="Request native execution (currently refused; model calls are disabled).")
        if name == "run":
            s.add_argument("--proof", required=True)
            s.add_argument("--environment", required=True)
    s = commands.add_parser("receive")
    s.add_argument("--job", required=True)
    s.add_argument("--proof", required=True)
    s.add_argument("--allow-test-fixture", action="store_true")
    s = commands.add_parser("collect")
    s.add_argument("--job", required=True)
    s.add_argument("--environment", required=True)
    s.add_argument("--wait-seconds", type=float, default=0)
    s.add_argument("--allow-test-fixture", action="store_true")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        settings = load_settings(env_file=args.env_file)
        service = ProofExecutionService(settings)
        if args.command == "capabilities":
            result = capabilities(args.backend)
        elif args.command in {"dispatch", "run"}:
            if args.native:
                reject_native_execution(args.backend)
            if args.command == "dispatch":
                result = service.dispatch(args.package, args.backend, args.output_root,
                                          allow_test_fixture=args.allow_test_fixture)
            else:
                result = service.run(args.package, args.backend, args.proof, args.output_root, args.environment,
                                     allow_test_fixture=args.allow_test_fixture)
        elif args.command == "receive":
            result = service.receive(args.job, args.proof, allow_test_fixture=args.allow_test_fixture)
        else:
            result = service.collect(args.job, args.environment, wait_seconds=args.wait_seconds,
                                     allow_test_fixture=args.allow_test_fixture)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
        status = result.get("status")
        if status == "waiting_for_proof":
            return 3
        if status in {"proof_compile_failed", "attestation_invalid", "result_rejected", "stale", "blocked"}:
            return 5
        return 0
    except (OSError, ValueError, KeyError, TypeError, UnicodeError) as exc:
        # Never echo exception/provider/source content or credentials.
        result = {"status": getattr(exc, "status", "input_invalid"),
                  "error": getattr(exc, "code", "execution_input_invalid"),
                  "kernel_checked": False, "formal_verification": False, "native_agent_executed": False}
        print(json.dumps(result, ensure_ascii=False))
        return 4 if result["error"] == "native_agent_execution_not_available_without_model_calls" else 2


if __name__ == "__main__":
    sys.exit(main())
