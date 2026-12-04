"""Read DOCX paragraphs and form clause-aligned windows."""
import re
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

    def visit(node, location):
        nonlocal ordinal
        if node.tag in (W + "del", W + "moveFrom"):
            return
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
                rows.append(dict(paragraph_id=ordinal, location=location, text=text))
            return
        counts = {}
        for child in node:
            tag = child.tag.rsplit("}", 1)[-1]
            counts[tag] = counts.get(tag, 0) + 1
            visit(child, f"{location}/{tag}[{counts[tag]}]")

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


def slices(rows, soft_limit=1500, max_clauses=3):
    """Pack complete clauses, preserving order and neighboring paragraph IDs."""
    rows = [r for r in rows if not r.get("contents")]
    blocks = []
    for i, row in enumerate(rows):
        if i == 0 or row["clause_start"]:
            blocks.append([])
        blocks[-1].append(row)
    groups = []
    size = count = 0
    for block in blocks:
        width = sum(len(row["text"]) for row in block)
        new_chapter = groups and groups[-1][-1]["section"] and block[0]["section"] != groups[-1][-1]["section"]
        if not groups or size + width > soft_limit or count >= max_clauses or new_chapter:
            groups.append([])
            size = count = 0
        groups[-1].extend(block)
        size += width
        count += int(bool(ARTICLE.match(block[0]["text"].strip())))
    offset = 0
    for group in groups:
        end = offset + len(group)
        yield {"paragraphs": group, "context": rows[max(0, offset-1):offset] + rows[end:end+1]}
        offset = end
