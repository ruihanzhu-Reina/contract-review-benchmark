from src.workflow import checklist_tasks

NAME = "baseline-v1"
FUSE = False


def plan(rows, rules):
    yield from checklist_tasks(rows, rules)
