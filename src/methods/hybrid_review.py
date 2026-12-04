from src.workflow import checklist_tasks

NAME = "baseline-v2"
FUSE = True


def plan(rows, rules):
    yield from checklist_tasks(rows, rules)
    yield "full", {"paragraphs": rows}
