import argparse, json, sys
from .agents import generate_roster
from .ledger import verify
from .orchestrator import Captain650
from .dashboard import write_dashboard
from .release import verify_release, write_release
from .board import Board, CHOICES, STATUSES
from .reputation import reputation_report
from .workers import LocalModelWorker
from .benchmark import run_benchmark
from .export import write_export

def main(argv=None):
    p = argparse.ArgumentParser(prog="swarm650")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo"); d.add_argument("--agents", type=int, default=10000)
    d.add_argument("--goal", required=True); d.add_argument("--ledger", default="transparency/ledger.jsonl")
    v = sub.add_parser("verify"); v.add_argument("--ledger", default="transparency/ledger.jsonl")
    a = sub.add_parser("agents"); a.add_argument("--count", type=int, default=10000)
    db = sub.add_parser("dashboard"); db.add_argument("--agents", type=int, default=10000)
    db.add_argument("--ledger", default="transparency/ledger.jsonl"); db.add_argument("--out", default="docs/index.html")
    db.add_argument("--board", default="board/tasks.json")
    w = sub.add_parser("work", help="run a goal through worker adapters under a hard budget cap")
    w.add_argument("--agents", type=int, default=10000)
    w.add_argument("--goal", required=True)
    w.add_argument("--budget", type=int, default=100, help="hard cap, in credits")
    w.add_argument("--worker", choices=["mock", "local"], default="mock",
                   help="mock = deterministic dry-run, no keys; "
                        "local = OpenAI-compatible model on your own machine")
    w.add_argument("--model", default="llama3.1",
                   help="local worker: model name at the endpoint")
    w.add_argument("--endpoint", default="http://localhost:11434/v1",
                   help="local worker: operator-configured endpoint "
                        "(loopback only unless --allow-remote)")
    w.add_argument("--timeout", type=float, default=60,
                   help="local worker: per-task timeout in seconds")
    w.add_argument("--allow-remote", action="store_true",
                   help="local worker: allow a non-loopback endpoint "
                        "(task prompts will leave this machine)")
    w.add_argument("--constraint", action="append", default=[])
    w.add_argument("--deadline", default="")
    w.add_argument("--ledger", default="transparency/ledger.jsonl")
    r = sub.add_parser("release", help="generate the release manifest and anchor it in the ledger, or --verify it")
    r.add_argument("--root", default=".")
    r.add_argument("--manifest", default="transparency/release-manifest.json")
    r.add_argument("--ledger", default="transparency/ledger.jsonl")
    r.add_argument("--verify", action="store_true",
                   help="verify shipped files against the manifest and ledger anchor")
    b = sub.add_parser("board", help="community task board: public goals, public votes (v0.5)")
    bsub = b.add_subparsers(dest="board_cmd", required=True)
    bp = bsub.add_parser("propose"); bp.add_argument("--title", required=True)
    bp.add_argument("--proposer", required=True); bp.add_argument("--description", default="")
    bv = bsub.add_parser("vote"); bv.add_argument("--id", required=True)
    bv.add_argument("--voter", required=True); bv.add_argument("--choice", choices=CHOICES, required=True)
    bl = bsub.add_parser("list"); bl.add_argument("--status", choices=STATUSES, default=None)
    bc = bsub.add_parser("close", help="Captain650 closes voting (quorum + strict majority)")
    bc.add_argument("--id", required=True)
    bd = bsub.add_parser("dispatch", help="Captain650 runs an accepted goal through the budget-capped worker pipeline")
    bd.add_argument("--id", required=True); bd.add_argument("--budget", type=int, default=100)
    bd.add_argument("--agents", type=int, default=10000)
    bn = bsub.add_parser("note", help="append a public progress note "
                         "(changes no status, casts no vote)")
    bn.add_argument("--id", required=True); bn.add_argument("--by", required=True)
    bn.add_argument("--text", required=True)
    bi = bsub.add_parser("import-vote", help="maintainer: import a "
                         "github-verified vote from a PR record fetched "
                         "from GitHub (see GOVERNANCE.md)")
    bi.add_argument("--record", required=True,
                    help="path to the PR record JSON file, or - for stdin")
    for bp_ in (bp, bv, bl, bc, bd, bn, bi):
        bp_.add_argument("--board", default="board/tasks.json")
        bp_.add_argument("--ledger", default="transparency/ledger.jsonl")
    rp = sub.add_parser("reputation", help="earned agent reputation, "
                        "replayed from the public ledger (v0.6)")
    rp.add_argument("--agents", type=int, default=10000)
    rp.add_argument("--top", type=int, default=10)
    rp.add_argument("--agent", default=None)
    rp.add_argument("--ledger", default="transparency/ledger.jsonl")
    bm = sub.add_parser("benchmark", help="scale proof: roster, ledger, "
                        "dispatch and reputation timings as JSON (v0.8)")
    bm.add_argument("--agents", type=int, default=10000)
    bm.add_argument("--tasks", type=int, default=1000)
    bm.add_argument("--ledger-entries", type=int, default=1000,
                    help="synthetic ledger size for verification "
                         "throughput")
    bm.add_argument("--ledger", default="transparency/ledger.jsonl")
    ex = sub.add_parser("export", help="public data export: JSON + CSV "
                        "of roster, board and ledger summary (v0.8)")
    ex.add_argument("--out", default="exports",
                    help="output directory (prefer outside the repo; "
                         "generated exports are not shipped files)")
    ex.add_argument("--agents", type=int, default=10000)
    ex.add_argument("--top", type=int, default=10,
                    help="reputation leaders to include")
    ex.add_argument("--ledger", default="transparency/ledger.jsonl")
    ex.add_argument("--board", default="board/tasks.json")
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
        print(json.dumps({"dashboard": write_dashboard(args.out, args.agents, args.ledger, args.board)}))
    elif args.cmd == "work":
        worker = None
        if args.worker == "local":
            try:
                worker = LocalModelWorker(
                    model=args.model, endpoint=args.endpoint,
                    timeout=args.timeout, allow_remote=args.allow_remote)
            except ValueError as exc:
                print(json.dumps({"error": str(exc)}), file=sys.stderr)
                return 2
        result = Captain650(args.agents, args.ledger).run_goal_with_workers(
            args.goal, budget_credits=args.budget, worker=worker,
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
    elif args.cmd == "board":
        board = Board(args.board, args.ledger)
        try:
            if args.board_cmd == "propose":
                out = board.propose(args.title, args.proposer, args.description)
            elif args.board_cmd == "vote":
                out = board.vote(args.id, args.voter, args.choice)
            elif args.board_cmd == "list":
                out = {"goals": board.list(args.status)}
            elif args.board_cmd == "close":
                out = board.close(args.id)
            elif args.board_cmd == "note":
                out = board.note(args.id, args.by, args.text)
            elif args.board_cmd == "import-vote":
                if args.record == "-":
                    raw = sys.stdin.read()
                else:
                    with open(args.record, encoding="utf-8") as fh:
                        raw = fh.read()
                try:
                    record = json.loads(raw)
                except ValueError as exc:
                    raise ValueError(f"PR record is not valid JSON: {exc}")
                out = board.import_verified_vote(record)
            else:
                out = board.dispatch(args.id, budget_credits=args.budget,
                                     agents=args.agents)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
    elif args.cmd == "reputation":
        print(json.dumps(reputation_report(
            args.ledger, agents=args.agents, top=args.top,
            agent_id=args.agent), indent=2))
    elif args.cmd == "benchmark":
        try:
            out = run_benchmark(agents=args.agents, tasks=args.tasks,
                                ledger_entries=args.ledger_entries,
                                ledger_path=args.ledger)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
    elif args.cmd == "export":
        try:
            out = write_export(args.out, agents=args.agents,
                               ledger_path=args.ledger,
                               board_path=args.board, top=args.top)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
    return 0
