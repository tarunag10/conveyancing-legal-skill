"""Conservative local CPSE DOCX blank-paragraph filler. No legal verification."""
import argparse
from copy import copy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
MAIN = "word/document.xml"

def tag(name):
    return "{" + W + "}" + name

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def parse(blob):
    return etree.fromstring(blob, parser=etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))

def text(p):
    return "".join(p.xpath(".//w:t/text()", namespaces=NS))

def paragraphs(root):
    return root.xpath("./w:body//w:p", namespaces=NS)

def safe_blank(p):
    if text(p) or any(a.tag in {tag("sdt"), tag("ins"), tag("del"), tag("txbxContent")} for a in p.iterancestors()):
        return False
    # Only pPr and genuinely empty ordinary runs; reject fields, bookmarks, drawings, tabs, etc.
    return all(ch.tag == tag("pPr") or (ch.tag == tag("r") and all(r.tag == tag("rPr") for r in ch)) for ch in p)

def load(z):
    names = z.namelist()
    if len(names) != len(set(names)) or MAIN not in names or any("vbaProject" in n or "_xmlsignatures/" in n for n in names):
        raise ValueError("Unsupported or signed DOCX package")
    if "word/settings.xml" in names:
        settings = parse(z.read("word/settings.xml"))
        if settings.xpath("//w:documentProtection|//w:trackRevisions", namespaces=NS):
            raise ValueError("Protected or tracked-revision document: use supervised Word editing")
    root = parse(z.read(MAIN))
    if root.xpath("//w:ins|//w:del|//w:moveFrom|//w:moveTo", namespaces=NS):
        raise ValueError("Existing tracked revisions: use supervised Word editing")
    return root

def inspect(path):
    with ZipFile(path) as z:
        root = load(z)
        return {"source_sha256": sha(path), "paragraphs": [{"paragraph_index": i, "text": text(p), "candidate_empty": safe_blank(p)} for i,p in enumerate(paragraphs(root))], "warning": "Blank candidate is not a verified reply location. Confirm against visible source form."}

def fill(source, answers, output):
    source, output = Path(source), Path(output)
    if source.suffix.lower() != ".docx" or output.suffix.lower() != ".docx" or source.resolve() == output.resolve() or output.exists():
        raise ValueError("Use distinct .docx source and new output path")
    if not isinstance(answers, dict) or answers.get("source_sha256") != sha(source):
        raise ValueError("Source hash does not match")
    edits = answers.get("edits")
    if not isinstance(edits, list) or not edits:
        raise ValueError("Provide explicit edits")
    with ZipFile(source) as src:
        root = load(src)
        ps = paragraphs(root)
        before = [text(p) for p in ps]
        targets = set()
        for e in edits:
            if not isinstance(e, dict):
                raise ValueError("Invalid edit")
            i = e.get("paragraph_index")
            if type(i) is not int or not 0 <= i < len(ps) or i in targets or not safe_blank(ps[i]):
                raise ValueError("Invalid, duplicate or non-empty target")
            if e.get("confirmed_reply_target") is not True or any(not isinstance(e.get(k), str) or not e[k].strip() for k in ("question_ref", "answer", "evidence")):
                raise ValueError("Explicit target confirmation, question reference, answer and evidence required")
            if any(c in e["answer"] for c in "\r\n\t"):
                raise ValueError("Only single-paragraph plain text replies supported")
            targets.add(i)
        for e in edits:
            p = ps[e["paragraph_index"]]
            r = etree.SubElement(p, tag("r"))
            t = etree.SubElement(r, tag("t"))
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            t.text = e["answer"]
        data = etree.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)
        after = [text(p) for p in paragraphs(parse(data))]
        expected = before[:]
        for e in edits:
            expected[e["paragraph_index"]] = e["answer"]
        if after != expected:
            raise ValueError("Text preservation check failed")
        # Exclusive creation: never overwrite an existing file.
        created = False
        try:
            with output.open("xb") as f:
                created = True
                with ZipFile(f, "w") as dst:
                    for item in src.infolist():
                        dst.writestr(copy(item), data if item.filename == MAIN else src.read(item))
            with ZipFile(output) as dst:
                if set(dst.namelist()) != set(src.namelist()) or any(dst.read(n) != src.read(n) for n in src.namelist() if n != MAIN):
                    raise ValueError("Unrelated package part preservation failed")
        except Exception:
            if created:
                output.unlink(missing_ok=True)
            raise
    return {"source_sha256": answers["source_sha256"], "draft_sha256": sha(output), "edits": [{"paragraph_index": e["paragraph_index"], "question_ref": e["question_ref"], "evidence": e["evidence"]} for e in edits], "status": "Draft only; visual and solicitor review outstanding"}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("inspect"); p.add_argument("source")
    p = sub.add_parser("fill"); p.add_argument("source"); p.add_argument("answers"); p.add_argument("output")
    args = parser.parse_args()
    result = inspect(args.source) if args.command == "inspect" else fill(args.source, json.loads(Path(args.answers).read_text(encoding="utf-8")), args.output)
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
