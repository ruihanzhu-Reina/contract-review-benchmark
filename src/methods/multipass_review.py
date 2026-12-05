from src.common.parser import slices
from src.workflow import checklist_tasks

NAME = "optimized-v3"
FUSE = True


def plan(rows, rules):
    yield from checklist_tasks(rows, rules)
    yield "full", {"paragraphs": rows}
    # Each request owns a set of target clauses; references are read-only context.
    yield from (("local", packet) for packet in slices(rows))
