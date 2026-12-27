"""Run: PYTHONPATH=src python3 examples/demo.py"""
from swarm650.orchestrator import Captain650
print(Captain650(10000).run_goal("Design a public AI research lab"))
