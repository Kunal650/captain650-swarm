import argparse, json, sys
from .agents import generate_roster
from .ledger import verify
from .orchestrator import Captain650
from .dashboard import write_dashboard
from .release import verify_release, write_release

def main(argv=None):
    p = argparse.ArgumentParser(prog="swarm650")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo"); d.add_argument("--agents", type=int, default=10000)
    d.add_argument("--goal", required=True); d.add_argument("--ledger", default="transparency/ledger.jsonl")
    v = sub.add_parser("verify"); v.add_argument("--ledger", default="transparency/ledger.jsonl")
    a = sub.add_parser("agents"); a.add_argument("--count", type=int, default=10000)
    db = sub.add_parser("dashboard"); db.add_argument("--agents", type=int, default=10000)
    db.add_argument("--ledger", default="transparency/ledger.jsonl"); db.add_argument("--out", default="docs/index.html")
    w = sub.add_parser("work", help="run a goal through worker adapters under a hard budget cap")
    w.add_argument("--agents", type=int, default=10000)
    w.add_argument("--goal", required=True)
    w.add_argument("--budget", type=int, default=100, help="hard cap, in credits")
    w.add_argument("--worker", choices=["mock"], default="mock",
                   help="mock = deterministic dry-run, no keys (real providers plug in as adapters)")
    w.add_argument("--constraint", action="append", default=[])
    w.add_argument("--deadline", default="")
    w.add_argument("--ledger", default="transparency/ledger.jsonl")
    r = sub.add_parser("release", help="generate the release manifest and anchor it in the ledger, or --verify it")
    r.add_argument("--root", default=".")
    r.add_argument("--manifest", default="transparency/release-manifest.json")
    r.add_argument("--ledger", default="transparency/ledger.jsonl")
    r.add_argument("--verify", action="store_true",
                   help="verify shipped files against the manifest and ledger anchor")
    args = p.parse_args(argv)
    if args.cmd == "demo":
        print(json.dumps(Captain650(args.agents, args.ledger).run_goal(args.goal), indent=2))
    elif args.cmd == "verify":
        ok, n = verify(args.ledger)
        print(json.dumps({"valid": ok, "entries": n}))
        return 0 if ok else 1
    elif args.cmd == "agents":
        roster = generate_roster(args.count)
        print(json.dumps({"agents": len(roster), "squads": len({x.squad for x in roster}),
                          "first": roster[0].to_dict(), "last": roster[-1].to_dict()}, indent=2))
    elif args.cmd == "dashboard":
        print(json.dumps({"dashboard": write_dashboard(args.out, args.agents, args.ledger)}))
    elif args.cmd == "work":
        result = Captain650(args.agents, args.ledger).run_goal_with_workers(
            args.goal, budget_credits=args.budget,
            constraints=tuple(args.constraint), deadline=args.deadline)
        print(json.dumps(result, indent=2))
        return 0 if result["accepted"] else 2
    elif args.cmd == "release":
        if args.verify:
            ok, errors = verify_release(args.root, args.manifest, args.ledger)
            print(json.dumps({"valid": ok, "errors": errors}, indent=2))
            for e in errors:
                print(f"release verification failed: {e}", file=sys.stderr)
            return 0 if ok else 1
        print(json.dumps(write_release(args.root, manifest_rel=args.manifest,
                                       ledger_rel=args.ledger), indent=2))
    return 0
