"""Run the V4 contract review experiment."""
from src.cli import run
from src.methods.multipass_review import FUSE, NAME, plan

if __name__ == "__main__":
    run(NAME, plan, FUSE)
