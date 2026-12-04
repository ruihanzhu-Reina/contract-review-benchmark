from src.common.parser import slices
from src.workflow import checklist_tasks

NAME = "optimized-v3"
FUSE = True


def plan(rows, rules):
    yield from checklist_tasks(rows, rules)
    yield "full", {"paragraphs": rows}
    for part in slices(rows):
        yield "local", part
