"""Read DOCX paragraphs and form clause-aligned windows."""
import re
from collections import defaultdict
import xml.etree.ElementTree as ET
from zipfile import ZipFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
NUMBER = r"[〇零一二三四五六七八九十百千万两0-9]+"
CHAPTER = re.compile(rf"^第{NUMBER}[章节]")
ARTICLE = re.compile(rf"^第{NUMBER}条|^[一二三四五六七八九十百]+[、．]")
REFERENCE = re.compile(rf"第{NUMBER}条")


def paragraphs(path):
    with ZipFile(path) as archive:
        body = ET.fromstring(archive.read("word/document.xml")).find(W + "body")
    rows = []
    ordinal = 0

    def visit(node, location, table_header=False):
        nonlocal ordinal
        if node.tag in (W + "del", W + "moveFrom"):
            return
        if node.tag == W + "tr":
            flag = node.find(f"{W}trPr/{W}tblHeader")
            table_header = flag is not None and flag.get(W + "val", "1") not in {"0", "false", "off"}
        if node.tag == W + "p":
            ordinal += 1
            pieces = []
            for part in node.iter():
                if part.tag == W + "t":
                    pieces.append(part.text or "")
                elif part.tag == W + "tab":
                    pieces.append("\t")
                elif part.tag in (W + "br", W + "cr"):
                    pieces.append("\n")
            text = "".join(pieces)
            if text.strip():
                row = dict(paragraph_id=ordinal, location=location, text=text)
                if table_header:
                    row["table_header"] = True
                rows.append(row)
            return
        counts = {}
        for child in node:
            tag = child.tag.rsplit("}", 1)[-1]
            counts[tag] = counts.get(tag, 0) + 1
            visit(child, f"{location}/{tag}[{counts[tag]}]", table_header)

    visit(body, "body")
    if not rows:
        raise ValueError(f"Empty contract: {path.name}")
    section = ""
    in_contents = False
    contents_labels = set()
    for row in rows:
        text = row["text"].strip()
        heading = CHAPTER.match(text)
        if "".join(text.split()) == "目录":
            in_contents = True
            contents_labels.clear()
        elif in_contents and heading and heading.group() not in contents_labels:
            contents_labels.add(heading.group())
        else:
            in_contents = False
        row["contents"] = in_contents
        if heading and not in_contents:
            section = text
        row["section"] = section
        match = ARTICLE.match(text)
        row["clause_start"] = bool(match or CHAPTER.match(text))
        row["references"] = REFERENCE.findall(text[match.end():] if match else text)
    return rows


APPENDIX = re.compile(r"^(?:附件|附录)\s*([〇零一二三四五六七八九十百0-9]+)(?:\s*$|[：:\s、])")
TABLE_PATH = re.compile(r"(.*/tbl\[\d+\])/tr\[\d+\]")
ARTICLE_LABEL = re.compile(r"^第\s*([〇零一二三四五六七八九十百千万两0-9]+)\s*条")
EXTERNAL_REF = re.compile(r"(?:》|法|条例|办法|细则|规定)\s*(?:的)?\s*$")


def clause_index(rows):
    """Build clause boundaries, parent context and unambiguous in-document references."""
    blocks, headings, headers = [], {}, defaultdict(list)
    labels = defaultdict(list)
    scope, section = None, None
    has_numbered_article = False
    for row in rows:
        if row.get("contents"):
            continue
        pid, text = row["paragraph_id"], row["text"].strip()
        chapter, appendix = CHAPTER.match(text), APPENDIX.match(text)
        if chapter or appendix:
            has_numbered_article = False
        if appendix:
            scope, section = pid, None
        if chapter:
            section = pid
        table = TABLE_PATH.search(row.get("location", ""))
        if table and row.get("table_header"):
            headers[table.group(1)].append(row)
        label = ARTICLE_LABEL.match(text)
        starts_article = label or row["clause_start"] and not has_numbered_article
        if not blocks or chapter or appendix or starts_article:
            blocks.append({"section": section, "scope": scope, "rows": []})
            if label:
                has_numbered_article = True
                labels[scope, label.group(1)].append(blocks[-1])
        block = blocks[-1]
        block["rows"].append(row)
        if chapter or appendix:
            headings[pid] = row
    links, unresolved = defaultdict(set), defaultdict(set)
    for block in blocks:
        for i, row in enumerate(block["rows"]):
            text = row["text"].strip()
            label = ARTICLE.match(text) if i == 0 else None
            for match in REFERENCE.finditer(text, label.end() if label else 0):
                name = match.group()
                key = name[1:-1]
                if EXTERNAL_REF.search(text[:match.start()]):
                    unresolved[row["paragraph_id"]].add(name)
                    continue
                choices = labels.get((block["scope"], key), [])
                if len(choices) == 1:
                    links[row["paragraph_id"]].update(r["paragraph_id"] for r in choices[0]["rows"])
                else:
                    unresolved[row["paragraph_id"]].add(name)
    return blocks, headings, headers, links, unresolved


def reference_targets(rows):
    return clause_index(rows)[3]


def _pieces(rows, limit):
    """Keep normal paragraphs intact. Preserve source offsets for exceptionally long ones."""
    for row in rows:
        text = row["text"]
        start = 0
        while len(text) - start > limit:
            stop = start + limit
            boundary = max(text.rfind(mark, start, stop) for mark in ("。", "；", "\n"))
            if boundary >= start:
                stop = boundary + 1
            yield {**row, "text": text[start:stop], "start": start}
            start = stop
        yield {**row, "text": text[start:], "start": start} if start else row


def slices(rows, soft_limit=1500):
    """Yield related target clauses, with disjoint ownership and separately budgeted context."""
    if soft_limit <= 0:
        raise ValueError("Text budget must be positive")
    blocks, headings, headers, links, unresolved = clause_index(rows)
    by_id = {r["paragraph_id"]: r for r in rows}
    packets, packet, size = [], [], 0
    for block in blocks:
        family = (block["scope"], block["section"])
        parts = list(_pieces(block["rows"], soft_limit))
        width = sum(len(r["text"]) for r in parts)
        # A document title or preamble belongs in the first chapter's request.
        prior_section = packet[-1][0] if packet else None
        entering_first_chapter = prior_section == (None, None) and family[0] is None
        section_break = packet and prior_section != family and not entering_first_chapter
        if packet and (section_break or size + width > soft_limit):
            packets.append(packet)
            packet, size = [], 0
        anchor = block["rows"][0]["paragraph_id"]
        for row in parts:
            if size + len(row["text"]) > soft_limit and packet:
                packets.append(packet)
                packet, size = [], 0
            packet.append((family, anchor, row))
            size += len(row["text"])
    if packet:
        packets.append(packet)

    for packet in packets:
        targets = [row for _, _, row in packet]
        owned = {r["paragraph_id"] for r in targets}
        groups, context = defaultdict(list), {}
        missing = set()
        budget = soft_limit
        for (scope, section), anchor, row in packet:
            pid = row["paragraph_id"]
            groups[anchor].append(pid)
            missing.update(unresolved.get(pid, ()))
            table = TABLE_PATH.search(row.get("location", ""))
            nearby = [by_id[i] for i in sorted(links.get(pid, ()))]
            nearby += [headings[i] for i in (scope, section) if i in headings]
            if anchor != pid:
                nearby.append(by_id[anchor])
            if table:
                nearby.extend(headers[table.group(1)])
            for ref in nearby:
                rid = ref["paragraph_id"]
                if rid in owned or rid in context:
                    continue
                if len(ref["text"]) <= budget:
                    context[rid] = ref
                    budget -= len(ref["text"])
                else:
                    missing.add(f"段落 {rid} 超出辅助原文预算")
        yield {"paragraphs": targets, "context": [context[i] for i in sorted(context)],
               "targets": [{"clause_start_id": anchor, "paragraph_ids": ids} for anchor, ids in groups.items()],
               "unresolved_references": sorted(missing)}
