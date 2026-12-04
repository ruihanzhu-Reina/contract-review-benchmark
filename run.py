"""Run the optimized-v3 experiment."""
from src.cli import run
from src.methods.multipass_review import FUSE, NAME, plan

if __name__ == "__main__":
    run(NAME, plan, FUSE)
