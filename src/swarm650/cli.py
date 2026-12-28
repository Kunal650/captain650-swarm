import argparse, json, sys
from .agents import generate_roster
from .ledger import verify, verify_anchored
from .orchestrator import Captain650
from .dashboard import write_dashboard
from .release import verify_release, write_release
from .board import Board, CHOICES, STATUSES
from .reputation import reputation_report
from .workers import LocalModelWorker
from .audit import render_audit_markdown, run_audit
from .target_audit import (render_target_audit_markdown,
                           run_target_audit)
from .audit_render import (audit_to_sarif, render_audit_badge,
                           render_audit_html)
from .benchmark import run_benchmark
from .simulate import SCENARIO_NAMES, run_simulation
from .export import write_export
from .registry import (DEFAULT_REGISTRY, build_worker, list_workers,
                       load_registry, select_worker)
from .templates import (DEFAULT_TEMPLATES, get_template, instantiate,
                        list_templates, load_templates, run_template,
                        template_hash)
from .commerce import (CURRENCIES, DEFAULT_OFFERS, DEFAULT_REVENUE,
                       ORDER_STATUSES, OrderBook, get_offer,
                       list_offers, load_offers, make_quote)
from .intake import intake_template, summarize_intake


def _add_worker_args(parser):
    """Worker choice flags shared by `work` and `template run`."""
    parser.add_argument("--worker", choices=["mock", "local"],
                        default="mock",
                        help="mock = deterministic dry-run, no keys; "
                             "local = OpenAI-compatible model on your "
                             "own machine")
    parser.add_argument("--registry-worker", default=None,
                        metavar="NAME",
                        help="select this worker from the public "
                             "registry instead (budget and endpoint "
                             "policy still enforced)")
    parser.add_argument("--registry", default=DEFAULT_REGISTRY,
                        help="worker registry JSON file")
    parser.add_argument("--model", default="llama3.1",
                        help="local worker: model name at the endpoint")
    parser.add_argument("--endpoint", default=None,
                        help="local worker: operator-configured "
                             "endpoint (default "
                             "http://localhost:11434/v1, loopback "
                             "only unless --allow-remote)")
    parser.add_argument("--timeout", type=float, default=60,
                        help="local worker: per-task timeout in seconds")
    parser.add_argument("--allow-remote", action="store_true",
                        help="local worker: allow a non-loopback "
                             "endpoint (task prompts will leave "
                             "this machine)")


def _cli_worker(args, budget_credits, required_roles):
    """Build the CLI-selected worker; return (worker, selection_meta).

    Raises ValueError (caller exits 2) before anything runs or is
    logged if the selection violates budget, endpoint policy, or
    role coverage. A registry listing grants no trust: construction
    only works for the built-in kinds, and the orchestrator's hard
    budget cap still applies to every task.
    """
    if args.registry_worker:
        registry = load_registry(args.registry)
        selection = select_worker(
            registry, name=args.registry_worker,
            budget_credits=budget_credits, endpoint=args.endpoint,
            allow_remote=args.allow_remote)
        entry = selection["selected"]
        missing = [r for r in required_roles if r not in entry["roles"]]
        if missing:
            raise ValueError(
                f"registered worker {entry['name']!r} does not serve "
                f"roles {missing} needed by this run")
        worker = build_worker(entry, model=args.model,
                              endpoint=args.endpoint,
                              timeout=args.timeout,
                              allow_remote=args.allow_remote)
        meta = {"source": "registry", "registry": args.registry,
                "selected": entry["name"], "kind": entry["kind"],
                "budget_credits": budget_credits,
                "endpoint": args.endpoint,
                "allow_remote": args.allow_remote,
                "note": selection["note"]}
        return worker, meta
    if args.worker == "local":
        return LocalModelWorker(
            model=args.model,
            endpoint=args.endpoint or "http://localhost:11434/v1",
            timeout=args.timeout,
            allow_remote=args.allow_remote), None
    return None, None  # orchestrator default: deterministic mock

def main(argv=None):
    """CLI entry point. Exit codes (docs/API.md): 0 success/accepted,
    1 verification failed or I/O error, 2 usage/validation error or
    a worker run that was not accepted."""
    try:
        return _main(argv)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    except OSError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


def _main(argv=None):
    p = argparse.ArgumentParser(prog="swarm650")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo"); d.add_argument("--agents", type=int, default=10000)
    d.add_argument("--goal", required=True); d.add_argument("--ledger", default="transparency/ledger.jsonl")
    v = sub.add_parser("verify"); v.add_argument("--ledger", default="transparency/ledger.jsonl")
    v.add_argument("--expect-head", default=None, metavar="HASH",
                   help="anchored head hash to compare against "
                        "(detects truncation / rewritten history, "
                        "which the chain alone cannot see; v1.1)")
    v.add_argument("--expect-entries", type=int, default=None,
                   metavar="N",
                   help="anchored entry count to compare against")
    a = sub.add_parser("agents"); a.add_argument("--count", type=int, default=10000)
    db = sub.add_parser("dashboard"); db.add_argument("--agents", type=int, default=10000)
    db.add_argument("--ledger", default="transparency/ledger.jsonl"); db.add_argument("--out", default="docs/index.html")
    db.add_argument("--board", default="board/tasks.json")
    db.add_argument("--registry", default=DEFAULT_REGISTRY)
    db.add_argument("--templates", default=DEFAULT_TEMPLATES)
    db.add_argument("--offers", default=DEFAULT_OFFERS)
    db.add_argument("--revenue", default=DEFAULT_REVENUE)
    db.add_argument("--sample-audit", default="docs/sample-audit.json")
    w = sub.add_parser("work", help="run a goal through worker adapters under a hard budget cap")
    w.add_argument("--agents", type=int, default=10000)
    w.add_argument("--goal", required=True)
    w.add_argument("--budget", type=int, default=100, help="hard cap, in credits")
    _add_worker_args(w)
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
    bd.add_argument("--id", required=True)
    bd.add_argument("--budget", type=int, default=None,
                    help="hard cap in credits (default: 100, or the "
                         "template's suggested budget with --template)")
    bd.add_argument("--agents", type=int, default=10000)
    bd.add_argument("--template", default=None, metavar="ID",
                    help="run the goal as this task template instead "
                         "of the default task plan")
    bd.add_argument("--templates", default=DEFAULT_TEMPLATES,
                    help="task template library JSON file")
    _add_worker_args(bd)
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
    sm = sub.add_parser("simulate", help="adversarial/chaos "
                        "simulation: attack budget caps, votes, "
                        "registry and ledger in throwaway state "
                        "(v1.1)")
    sm.add_argument("--seed", default="captain650",
                    help="deterministic scenario seed")
    sm.add_argument("--agents", type=int, default=10000)
    sm.add_argument("--scenario", action="append", default=None,
                    metavar="NAME",
                    help="run only this scenario (repeatable); "
                         "default: all of " + ", ".join(SCENARIO_NAMES))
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
    rg = sub.add_parser("registry", help="worker plugin registry: "
                        "public descriptions, never trust (v0.9)")
    rgsub = rg.add_subparsers(dest="registry_cmd", required=True)
    rgl = rgsub.add_parser("list")
    rgl.add_argument("--role", default=None)
    rgl.add_argument("--capability", default=None)
    rgv = rgsub.add_parser("validate")
    rgs = rgsub.add_parser("select", help="select a worker by "
                           "role/capability under budget + endpoint "
                           "policy")
    rgs.add_argument("--name", default=None)
    rgs.add_argument("--role", default=None)
    rgs.add_argument("--capability", default=None)
    rgs.add_argument("--budget", type=int, default=None,
                     help="hard cap in credits; a worker whose "
                          "cheapest task exceeds it is not selected")
    rgs.add_argument("--endpoint", default=None)
    rgs.add_argument("--allow-remote", action="store_true")
    for rg_ in (rgl, rgv, rgs):
        rg_.add_argument("--registry", default=DEFAULT_REGISTRY)
    tp = sub.add_parser("template", help="task template library: "
                        "versioned public plans (v0.9)")
    tpsub = tp.add_subparsers(dest="template_cmd", required=True)
    tpl = tpsub.add_parser("list")
    tps = tpsub.add_parser("show"); tps.add_argument("--id", required=True)
    tpi = tpsub.add_parser("instantiate", help="print the plan for a "
                           "goal (records nothing; recording happens "
                           "on run)")
    tpi.add_argument("--id", required=True)
    tpi.add_argument("--goal", required=True)
    tpr = tpsub.add_parser("run", help="run a template through "
                           "Captain650 under a hard budget cap; the "
                           "instantiation is ledger-recorded")
    tpr.add_argument("--id", required=True)
    tpr.add_argument("--goal", required=True)
    tpr.add_argument("--budget", type=int, default=None,
                     help="hard cap in credits (default: the "
                          "template's suggested budget)")
    tpr.add_argument("--agents", type=int, default=10000)
    tpr.add_argument("--ledger", default="transparency/ledger.jsonl")
    tpr.add_argument("--constraint", action="append", default=[])
    tpr.add_argument("--deadline", default="")
    _add_worker_args(tpr)
    for tp_ in (tpl, tps, tpi, tpr):
        tp_.add_argument("--templates", default=DEFAULT_TEMPLATES)
    cm = sub.add_parser("commerce", help="earning engine: public "
                        "offers, deterministic quotes, privacy-safe "
                        "order book, public revenue ledger (v1.2)")
    cmsub = cm.add_subparsers(dest="commerce_cmd", required=True)
    cmo = cmsub.add_parser("offers", help="list or validate the "
                           "public offer catalogue")
    cmo.add_argument("--validate", action="store_true",
                     help="validate only; print the offer ids")
    cmq = cmsub.add_parser("quote", help="deterministic quote for "
                           "an offer (not a charge; no payment is "
                           "processed here)")
    cmq.add_argument("--offer", required=True, metavar="ID")
    cmq.add_argument("--currency", choices=CURRENCIES, default="INR")
    cmq.add_argument("--quantity", type=int, default=1)
    cmq.add_argument("--issued-on", default=None, metavar="YYYY-MM-DD",
                     help="quote issue date (default: today); the "
                          "quote is valid for 14 days")
    cmr = cmsub.add_parser("revenue", help="public revenue summary "
                           "computed from the order book")
    cmord = cmsub.add_parser("orders", help="privacy-safe order book "
                             "(customers only as a salted hash)")
    cmordsub = cmord.add_subparsers(dest="orders_cmd", required=True)
    cmol = cmordsub.add_parser("list")
    cmol.add_argument("--status", choices=ORDER_STATUSES, default=None)
    cmorec = cmordsub.add_parser(
        "record", help="maintainer: record an order (record paid "
        "only after verifying the receipt outside this repo; see "
        "docs/EARNING.md)")
    cmorec.add_argument("--offer", required=True, metavar="ID")
    cmorec.add_argument("--currency", choices=CURRENCIES,
                        default="INR")
    cmorec.add_argument("--amount", type=int, required=True,
                        help="whole rupees/dollars; must equal the "
                             "catalogue total for the quantity")
    cmorec.add_argument("--quantity", type=int, default=1)
    cmorec.add_argument("--customer-hash", required=True,
                        metavar="SHA256",
                        help="salted SHA-256 of the customer "
                             "identity; never a name or email")
    cmorec.add_argument("--quote-sha256", required=True,
                        metavar="SHA256")
    cmorec.add_argument("--status", choices=["quoted", "paid"],
                        default="quoted")
    cmorec.add_argument("--recorded-on", default=None,
                        metavar="YYYY-MM-DD")
    cmot = cmordsub.add_parser("transition", help="move an order "
                               "along quoted -> paid -> delivered "
                               "(refunded/cancelled per the rules)")
    cmot.add_argument("--id", required=True, metavar="ORD-...")
    cmot.add_argument("--to", choices=ORDER_STATUSES, required=True,
                      dest="to_status")
    cmot.add_argument("--note", default=None,
                      help="public note (no personal data)")
    cmot.add_argument("--recorded-on", default=None,
                      metavar="YYYY-MM-DD")
    for cm_ in (cmo, cmq):
        cm_.add_argument("--offers", default=DEFAULT_OFFERS)
    for cm_ in (cmr, cmol, cmorec, cmot):
        cm_.add_argument("--offers", default=DEFAULT_OFFERS)
        cm_.add_argument("--revenue", default=DEFAULT_REVENUE)
    au = sub.add_parser("audit", help="sample/self-audit report: "
                        "run the audit methodology on this repo's "
                        "public artifacts (v1.3)")
    au.add_argument("--root", default=".",
                    help="repository root to audit; other paths "
                         "are relative to it unless absolute")
    au.add_argument("--agents", type=int, default=10000)
    au.add_argument("--ledger", default="transparency/ledger.jsonl")
    au.add_argument("--board", default="board/tasks.json")
    au.add_argument("--registry", default=DEFAULT_REGISTRY)
    au.add_argument("--templates", default=DEFAULT_TEMPLATES)
    au.add_argument("--offers", default=DEFAULT_OFFERS)
    au.add_argument("--revenue", default=DEFAULT_REVENUE)
    au.add_argument("--manifest",
                    default="transparency/release-manifest.json")
    au_format = au.add_mutually_exclusive_group()
    au_format.add_argument("--markdown", action="store_true",
                    help="print the Markdown rendering instead of JSON")
    au_format.add_argument("--html", action="store_true",
                    help="print a standalone accessible HTML report "
                         "(inline CSS, no JS, no external assets; "
                         "v1.8)")
    au_format.add_argument("--badge", action="store_true",
                    help="print a shields-style SVG badge with the "
                         "verdict and counts (v1.8)")
    au_format.add_argument("--sarif", action="store_true",
                    help="print SARIF 2.1.0 for the GitHub Security "
                         "tab (v1.8)")
    au.add_argument("--target", default=None, metavar="DIR",
                    help="audit any local agent-project directory "
                         "instead of this repo: read-only, offline, "
                         "deterministic free Transparency Scan "
                         "(v1.7); other audit options are ignored")
    ik = sub.add_parser("intake", help="client intake kit: "
                        "non-sensitive scoping in, deterministic "
                        "offer suggestion out; local only, records "
                        "nothing (v1.5)")
    iksub = ik.add_subparsers(dest="intake_cmd", required=True)
    ikt = iksub.add_parser("template", help="print a blank intake "
                           "JSON to edit (placeholder values)")
    ikv = iksub.add_parser("validate", help="validate a filled "
                           "intake and print the scoping summary + "
                           "suggested offer/quote inputs")
    ikv.add_argument("--record", required=True,
                     help="path to the intake JSON file, or - "
                          "for stdin")
    ikv.add_argument("--offers", default=DEFAULT_OFFERS)
    args = p.parse_args(argv)
    if args.cmd == "demo":
        print(json.dumps(Captain650(args.agents, args.ledger).run_goal(args.goal), indent=2))
    elif args.cmd == "verify":
        try:
            if args.expect_head is not None \
                    or args.expect_entries is not None:
                out = verify_anchored(
                    args.ledger, expect_head=args.expect_head,
                    expect_entries=args.expect_entries)
                print(json.dumps(out))
                return 0 if out["valid"] else 1
            ok, n = verify(args.ledger)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(json.dumps({"valid": False, "entries": 0,
                              "error": str(exc)}))
            return 1
        print(json.dumps({"valid": ok, "entries": n}))
        return 0 if ok else 1
    elif args.cmd == "agents":
        roster = generate_roster(args.count)
        print(json.dumps({"agents": len(roster), "squads": len({x.squad for x in roster}),
                          "first": roster[0].to_dict(), "last": roster[-1].to_dict()}, indent=2))
    elif args.cmd == "dashboard":
        print(json.dumps({"dashboard": write_dashboard(
            args.out, args.agents, args.ledger, args.board,
            registry=args.registry, templates=args.templates,
            offers=args.offers, revenue=args.revenue,
            sample_audit=args.sample_audit)}))
    elif args.cmd == "work":
        from .orchestrator import TASK_PLAN
        try:
            worker, selection = _cli_worker(
                args, args.budget,
                required_roles=[role for role, _ in TASK_PLAN])
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        result = Captain650(args.agents, args.ledger).run_goal_with_workers(
            args.goal, budget_credits=args.budget, worker=worker,
            constraints=tuple(args.constraint), deadline=args.deadline,
            worker_selection=selection)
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
            else:  # dispatch
                budget = args.budget
                if args.template:
                    template = get_template(
                        load_templates(args.templates), args.template)
                    required_roles = [step["role"]
                                      for step in template["roles"]]
                    if budget is None:
                        budget = template["budget_guidance"][
                            "suggested_credits"]
                else:
                    from .orchestrator import TASK_PLAN
                    required_roles = [role for role, _ in TASK_PLAN]
                if budget is None:
                    budget = 100
                # Selection is validated before anything is logged.
                worker, selection = _cli_worker(
                    args, budget, required_roles=required_roles)
                out = board.dispatch(
                    args.id, budget_credits=budget, agents=args.agents,
                    worker=worker, template_id=args.template,
                    templates_path=args.templates,
                    worker_selection=selection)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
        if args.board_cmd == "dispatch" \
                and not out["result"]["accepted"]:
            # Like `work` and `template run`: the dispatch executed
            # and is recorded, but the run was not accepted.
            return 2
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
    elif args.cmd == "simulate":
        try:
            out = run_simulation(seed=args.seed, agents=args.agents,
                                 scenarios=args.scenario)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
        return 0 if out["all_held"] else 1
    elif args.cmd == "export":
        try:
            out = write_export(args.out, agents=args.agents,
                               ledger_path=args.ledger,
                               board_path=args.board, top=args.top)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
    elif args.cmd == "registry":
        try:
            registry = load_registry(args.registry)
            if args.registry_cmd == "list":
                workers = list_workers(registry, role=args.role,
                                       capability=args.capability)
                out = {"registry": args.registry,
                       "format": registry["format"],
                       "version": registry["version"],
                       "workers": workers, "count": len(workers),
                       "note": "Descriptions, not trust: the budget "
                               "cap and loopback policy are enforced "
                               "at run time."}
            elif args.registry_cmd == "validate":
                out = {"valid": True, "registry": args.registry,
                       "format": registry["format"],
                       "version": registry["version"],
                       "workers": sorted(
                           w["name"] for w in registry["workers"])}
            else:
                out = select_worker(
                    registry, role=args.role,
                    capability=args.capability,
                    budget_credits=args.budget,
                    endpoint=args.endpoint,
                    allow_remote=args.allow_remote, name=args.name)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
    elif args.cmd == "template":
        try:
            library = load_templates(args.templates)
            if args.template_cmd == "list":
                out = {"templates_file": args.templates,
                       "format": library["format"],
                       "version": library["version"],
                       "templates": list_templates(library)}
            elif args.template_cmd == "show":
                template = get_template(library, args.id)
                out = {**template,
                       "template_sha256": template_hash(template)}
            elif args.template_cmd == "instantiate":
                out = instantiate(get_template(library, args.id),
                                  args.goal)
                out["recorded"] = False
                out["note"] = ("Instantiation only prints the plan. "
                               "Run it with `template run` to record "
                               "a template_instantiated event in the "
                               "ledger and execute under the budget "
                               "cap.")
            else:
                template = get_template(library, args.id)
                budget = args.budget if args.budget is not None \
                    else template["budget_guidance"]["suggested_credits"]
                worker, selection = _cli_worker(
                    args, budget,
                    required_roles=[step["role"]
                                    for step in template["roles"]])
                result = run_template(
                    library, args.id, args.goal,
                    budget_credits=budget, worker=worker,
                    worker_selection=selection, agents=args.agents,
                    ledger_path=args.ledger,
                    extra_constraints=tuple(args.constraint),
                    deadline=args.deadline)
                print(json.dumps(result, indent=2))
                return 0 if result["accepted"] else 2
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
    elif args.cmd == "commerce":
        try:
            if args.commerce_cmd == "offers":
                catalogue = load_offers(args.offers)
                if args.validate:
                    out = {"valid": True, "offers_file": args.offers,
                           "format": catalogue["format"],
                           "version": catalogue["version"],
                           "offers": sorted(
                               o["id"] for o in catalogue["offers"])}
                else:
                    offers = list_offers(catalogue)
                    out = {"offers_file": args.offers,
                           "format": catalogue["format"],
                           "version": catalogue["version"],
                           "offers": offers, "count": len(offers),
                           "note": "The open-source core is free; "
                                   "these prices are for Captain650's "
                                   "service. A quote is not a charge "
                                   "and no payment is processed here "
                                   "(docs/EARNING.md)."}
            elif args.commerce_cmd == "quote":
                out = make_quote(load_offers(args.offers), args.offer,
                                 currency=args.currency,
                                 quantity=args.quantity,
                                 issued_on=args.issued_on)
            elif args.commerce_cmd == "revenue":
                out = OrderBook(args.revenue, args.offers).summary()
            else:  # orders
                book = OrderBook(args.revenue, args.offers)
                if args.orders_cmd == "list":
                    orders = book.list(args.status)
                    out = {"orders": orders, "count": len(orders),
                           "note": "Customers appear only as a "
                                   "salted hash; no names or "
                                   "contact details are recorded."}
                elif args.orders_cmd == "record":
                    out = book.record(
                        args.offer, args.currency, args.amount,
                        args.customer_hash, args.quote_sha256,
                        quantity=args.quantity, status=args.status,
                        recorded_on=args.recorded_on)
                else:  # transition
                    out = book.transition(
                        args.id, args.to_status, note=args.note,
                        recorded_on=args.recorded_on)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
    elif args.cmd == "audit":
        try:
            if args.target:
                out = run_target_audit(args.target)
            else:
                out = run_audit(root=args.root, agents=args.agents,
                                ledger=args.ledger, board=args.board,
                                registry=args.registry,
                                templates=args.templates,
                                offers=args.offers,
                                revenue=args.revenue,
                                manifest=args.manifest)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        if args.markdown:
            render = (render_target_audit_markdown if args.target
                      else render_audit_markdown)
            print(render(out), end="")
        elif args.html:
            print(render_audit_html(out), end="")
        elif args.badge:
            print(render_audit_badge(out), end="")
        elif args.sarif:
            print(json.dumps(audit_to_sarif(out), indent=2))
        else:
            print(json.dumps(out, indent=2))
        return 1 if out["verdict"] == "fail" else 0
    elif args.cmd == "intake":
        try:
            if args.intake_cmd == "template":
                out = intake_template()
            else:  # validate
                if args.record == "-":
                    raw = sys.stdin.read()
                else:
                    with open(args.record, encoding="utf-8") as fh:
                        raw = fh.read()
                try:
                    record = json.loads(raw)
                except ValueError as exc:
                    raise ValueError(
                        f"intake record is not valid JSON: {exc}")
                out = summarize_intake(record,
                                       offers_path=args.offers)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2))
    return 0
