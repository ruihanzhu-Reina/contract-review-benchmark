"""Run the baseline-v2 experiment."""
from src.cli import run
from src.methods.hybrid_review import FUSE, NAME, plan

if __name__ == "__main__":
    run(NAME, plan, FUSE)
