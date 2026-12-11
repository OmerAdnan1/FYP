"""Offline answers for the synthetic RFP, using only the supplied data block."""

import json
import re

from quorum_engine.requirements.structure import DetailsAnswer, OutlineAnswer, Part, Rule


def details(prompt: str) -> DetailsAnswer:
    blocks = json.loads(prompt.splitlines()[1])
    text = " ".join(blocks)
    answer = DetailsAnswer()
    for field, pattern in {
        "title": r"(Request for Proposal:[^\n]+)",
        "reference": r"Reference:\s*(RFP [\w-]+)",
        "authority": r"Issued by:\s*(.+?)\s+Contact:",
        "deadline_text": r"(Proposals must be received by [^.]+\.)",
    }.items():
        match = re.search(pattern, text)
        if match:
            setattr(answer, field, match[1])
    answer.contacts = re.findall(r"[\w.+-]+@[\w.-]+\.\w+", text)
    return answer


def outline(prompt: str) -> OutlineAnswer:
    blocks = json.loads(prompt.splitlines()[1])
    text = "\n".join(blocks)
    answer = OutlineAnswer()
    volumes = re.findall(r"(Volume \d+ (\w+) proposal)", text)
    for title, role in volumes:
        short = " ".join(title.split()[:2])
        limit = next((b for b in blocks if short in b and "pages" in b), None)
        order = next((b for b in blocks if short in b and "in this order" in b), None)
        answer.sections.append(Part(title=title, role=role, limit_quote=limit))
        if order:
            for line in blocks:
                item = re.fullmatch(r"\d+\. (.+)", line)
                if item:
                    title_part = item[1].split(" (Annex")[0]
                    kind = "artifact" if "matrix" in title_part.casefold() else "section"
                    answer.sections.append(
                        Part(title=title_part, parent=title, kind=kind, order_quote=order)
                    )
        for line in blocks:
            if short in line:
                form = re.search(r"completed (.+? \(Form [^)]+\))", line)
                if form:
                    answer.sections.append(Part(title=form[1], parent=title, kind="form"))
    for line in blocks:
        form = re.search(r"sign and include the (.+? \(Form [^)]+\))", line)
        if form:
            answer.sections.append(Part(title=form[1], kind="form"))
        for word, topic in [
            ("by email", "delivery"),
            ("PDF file", "file"),
            ("written in", "language"),
            ("pages.", "page_limit"),
            ("must sign", "signature"),
            (" point.", "font"),
        ]:
            if word in line:
                answer.rules.append(Rule(topic=topic, quote=line))
    return answer
