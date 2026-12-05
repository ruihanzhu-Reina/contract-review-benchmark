"""Archive validated findings alongside model answers that need inspection."""
from .workflow import review_contract


def capture_contract(contract, tasks, ask, fuse, prompts):
    return review_contract(contract, tasks, ask, fuse, prompts, archive=True)
