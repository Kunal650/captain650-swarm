"""End to end, in a throwaway directory: propose -> vote -> close ->
dispatch (task template + registry worker, hard budget cap) ->
earned reputation -> public export.

    PYTHONPATH=src python3 examples/end_to_end.py

Everything runs against a temporary board and ledger created for
this example and deleted afterwards: the real board/tasks.json and
transparency/ledger.jsonl are never touched, and the three votes
below are example IDs on that throwaway board, not real votes.
The worker is the registry's deterministic `mock` (no model, no
keys, no network), so the output is identical on every run and
every machine. Walkthrough: docs/END_TO_END.md.
"""
import json
import tempfile
from pathlib import Path

from swarm650.board import Board
from swarm650.export import write_export
from swarm650.ledger import verify
from swarm650.registry import build_worker, load_registry, select_worker
from swarm650.reputation import reputation_report

REPO_ROOT = Path(__file__).resolve().parents[1]
TITLE = "Write a research brief on public AI transparency"
BUDGET = 100


def main() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        board_path = tmp / "board.json"
        ledger_path = tmp / "ledger.jsonl"
        board = Board(board_path, ledger_path)

        # 1. Propose a goal on the (throwaway) community board.
        goal = board.propose(
            TITLE, proposer="example-proposer",
            description="Survey what public transparency proves, "
                        "and what it does not.")
        print(f"1. proposed {goal['id']} status={goal['status']}")

        # 2. Three example voters approve: quorum is 3. These are
        #    self-asserted IDs on a throwaway board, for the demo.
        for voter in ("example-alice", "example-bob", "example-carol"):
            goal = board.vote(goal["id"], voter, "approve")
        tally = goal["tally"]
        print(f"2. votes approve={tally['approve']} "
              f"reject={tally['reject']} quorum_met={tally['quorum_met']}")

        # 3. Captain650 closes voting: strict majority accepts.
        goal = board.close(goal["id"])
        print(f"3. voting closed status={goal['status']}")

        # 4. Select a worker from the public registry. Selection
        #    respects the budget cap and endpoint policy; a listing
        #    grants no trust and loads no code.
        registry = load_registry(REPO_ROOT / "registry" / "workers.json")
        selection = select_worker(registry, name="mock",
                                  budget_credits=BUDGET)
        worker = build_worker(selection["selected"])
        print(f"4. registry selected worker={worker.name} "
              f"constructible={selection['constructible_here']}")

        # 5. Dispatch the accepted goal as the research-brief
        #    template through that worker, under the hard cap.
        goal = board.dispatch(
            goal["id"], budget_credits=BUDGET, worker=worker,
            template_id="research-brief",
            templates_path=REPO_ROOT / "templates" / "tasks.json",
            worker_selection={
                "source": "registry",
                "selected": selection["selected"]["name"],
                "kind": selection["selected"]["kind"],
                "budget_credits": BUDGET,
                "note": selection["note"]})
        result = goal["result"]
        print(f"5. dispatched template={result['template']['id']} "
              f"tasks={result['completed_tasks']}/"
              f"{result['planned_tasks']} "
              f"spent={result['budget']['spent_credits']}/"
              f"{result['budget']['limit_credits']} credits "
              f"accepted={result['accepted']} status={goal['status']}")

        # 6. The five workers now have earned reputation, replayed
        #    from the throwaway ledger alone.
        reputation = reputation_report(ledger_path, top=5)
        print(f"6. reputation agents_with_track_record="
              f"{reputation['agents_with_track_record']} "
              f"top_earned_score="
              f"{reputation['top_earned'][0]['earned_score']}")

        # 7. Verify the chain and export the public state.
        valid, entries = verify(ledger_path)
        export = write_export(tmp / "export", ledger_path=ledger_path,
                              board_path=board_path)
        print(f"7. ledger valid={valid} entries={entries} "
              f"export_files={len(export['files'])} "
              f"board_goals={export['board_goals']}")

        summary = {
            "goal_id": goal["id"],
            "status": goal["status"],
            "template": result["template"]["id"],
            "worker": result["worker"],
            "completed_tasks": result["completed_tasks"],
            "planned_tasks": result["planned_tasks"],
            "spent_credits": result["budget"]["spent_credits"],
            "budget_credits": result["budget"]["limit_credits"],
            "reviewer_approvals": result["reviewer_approvals"],
            "reviewer_voters": result["reviewer_voters"],
            "agents_with_track_record":
                reputation["agents_with_track_record"],
            "ledger_valid": valid,
            "ledger_entries": entries,
            "export_files": export["files"],
        }
        print(json.dumps(summary, indent=2, sort_keys=True))
        return summary


if __name__ == "__main__":
    main()
