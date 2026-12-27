import argparse, json
from .agents import generate_roster
from .ledger import verify
from .orchestrator import Captain650
from .dashboard import write_dashboard

def main(argv=None):
    p = argparse.ArgumentParser(prog="swarm650")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo"); d.add_argument("--agents", type=int, default=10000)
    d.add_argument("--goal", required=True); d.add_argument("--ledger", default="transparency/ledger.jsonl")
    v = sub.add_parser("verify"); v.add_argument("--ledger", default="transparency/ledger.jsonl")
    a = sub.add_parser("agents"); a.add_argument("--count", type=int, default=10000)
    db = sub.add_parser("dashboard"); db.add_argument("--agents", type=int, default=10000)
    db.add_argument("--ledger", default="transparency/ledger.jsonl"); db.add_argument("--out", default="docs/index.html")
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
    return 0
