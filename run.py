"""Run the baseline-v1 experiment."""
from src.cli import run
from src.methods.checklist_review import FUSE, NAME, plan

if __name__ == "__main__":
    run(NAME, plan, FUSE)
