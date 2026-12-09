"""Conservative local CPSE DOCX blank-paragraph filler. No legal verification."""
import argparse
from copy import copy
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import stat
from struct import unpack_from
from zipfile import ZipFile

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
MAIN = "word/document.xml"
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_MEMBER_BYTES = 16 * 1024 * 1024
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
MAX_MEMBERS = 2048
MAX_DIRECTORY_BYTES = 2 * 1024 * 1024
REVISIONS = {
    "ins", "del", "moveFrom", "moveTo", "cellIns", "cellDel", "cellMerge",
    "numberingChange", "delText", "delInstrText", "conflictIns", "conflictDel",
}


def tag(name):
    return "{" + W + "}" + name


def read_snapshot(path):
    with Path(path).open("rb") as source:
        data = source.read(MAX_ARCHIVE_BYTES + 1)
    if len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError("DOCX package exceeds the compressed size limit")
    return data, hashlib.sha256(data).hexdigest()


def sha(path):
    return read_snapshot(path)[1]


def parse(blob):
    tree = etree.fromstring(blob, parser=etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False
    ))
    if tree.getroottree().docinfo.doctype:
        raise ValueError("Unsupported DOCX XML document type")
    return tree


def text(p):
    return "".join(p.xpath(".//w:t/text()", namespaces=NS))


def paragraphs(root):
    return root.xpath("./w:body//w:p", namespaces=NS)


def formatted_runs(p):
    return [r for r in p if r.tag == tag("r")]


def safe_blank(p):
    if text(p) or any(a.tag in {tag("sdt"), tag("ins"), tag("del"), tag("txbxContent")} for a in p.iterancestors()):
        return False
    # Only pPr and genuinely empty ordinary runs; reject fields, bookmarks, drawings, tabs, etc.
    if not all(ch.tag == tag("pPr") or
               (ch.tag == tag("r") and all(r.tag == tag("rPr") for r in ch)) for ch in p):
        return False
    runs = formatted_runs(p)
    # Multiple competing styles make the intended reply format ambiguous.
    return len({etree.tostring(r.find(tag("rPr")), with_tail=False) if len(r) else None
                for r in runs}) <= 1



def snapshot_zip(data):
    """Bound the central-directory allocation before constructing a ZipFile."""
    marker = b"PK\x05\x06"
    lower = max(0, len(data) - 65557)
    offset = data.rfind(marker, lower, max(0, len(data) - 18))
    while offset >= lower:
        _, disk, first_disk, entries, total, size, start, comment = unpack_from("<4s4H2IH", data, offset)
        if offset + 22 + comment == len(data):
            if disk or first_disk or entries != total or start + size != offset:
                raise ValueError("Unsupported DOCX central directory layout")
            if entries > MAX_MEMBERS or size > MAX_DIRECTORY_BYTES:
                raise ValueError("DOCX package exceeds the central directory limit")
            return ZipFile(BytesIO(data))
        offset = data.rfind(marker, lower, offset)
    raise ValueError("Invalid DOCX central directory")


def validate_package(z):
    members = z.infolist()
    if len(members) > MAX_MEMBERS:
        raise ValueError("DOCX package exceeds the member count limit")
    if (any(m.file_size > MAX_MEMBER_BYTES for m in members) or
            sum(m.file_size for m in members) > MAX_EXPANDED_BYTES):
        raise ValueError("DOCX package exceeds the expanded size limit")
    names = [m.filename for m in members]
    lower = [name.casefold() for name in names]
    if (len(lower) != len(set(lower)) or MAIN not in names or
            any("vbaproject" in n or "_xmlsignatures/" in n for n in lower)):
        raise ValueError("Unsupported or signed DOCX package")
    return members


def is_revision(element):
    if not isinstance(element.tag, str):
        return False
    name = etree.QName(element).localname
    return (name in REVISIONS or name.endswith("Change") or
            name.startswith(("moveFromRange", "moveToRange", "customXmlInsRange",
                             "customXmlDelRange", "customXmlMove")))


def load(z):
    members = validate_package(z)
    main = None
    for member in members:
        name = member.filename
        if not (name.startswith("word/") and name.endswith(".xml")):
            continue
        root = parse(z.read(member))
        if name == "word/settings.xml" and root.xpath("//w:documentProtection|//w:trackRevisions", namespaces=NS):
            raise ValueError("Protected or tracked-revision document: use supervised Word editing")
        if any(is_revision(element) for element in root.iter()):
            raise ValueError("Existing tracked revisions: use supervised Word editing")
        if name == MAIN:
            main = root
    if main is None or main.tag != tag("document") or main.find(tag("body")) is None:
        raise ValueError("Missing Word document body")
    return main


def inspect(path):
    data, digest = read_snapshot(path)
    with snapshot_zip(data) as z:
        root = load(z)
        return {"source_sha256": digest, "paragraphs": [
            {"paragraph_index": i, "text": text(p), "candidate_empty": safe_blank(p)}
            for i, p in enumerate(paragraphs(root))
        ], "warning": "Blank candidate is not a verified reply location. Confirm against visible source form."}


def in_git_checkout(parent):
    for ancestor in (parent, *parent.parents):
        marker = ancestor / ".git"
        # Real worktrees use a pointer file; repositories have a HEAD. An inert
        # empty directory named .git is not a checkout (some sandboxes mount one).
        if (marker.is_symlink() or marker.is_file() or
                (marker / "HEAD").exists() or (marker / "config").exists() or
                ((ancestor / "HEAD").is_file() and (ancestor / "objects").is_dir())):
            return True
    return False


def private_output_parent(output):
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("Secure draft publication unavailable on this platform; use supervised Word editing")
    parent = output.parent.resolve(strict=True)
    if in_git_checkout(parent):
        raise ValueError("Store the draft outside every Git checkout")
    fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    info = os.fstat(fd)
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
        os.close(fd)
        raise ValueError("Use an existing private output directory owned by you, without group/other access")
    return fd


def publish(output, src, document):
    # Publish only after staging and validating on the destination filesystem.
    # Hard-link publication is atomic and will not replace another file or a symlink.
    fd = private_output_parent(output)
    stage = f".cpse-{secrets.token_hex(16)}.docx"
    created = False
    try:
        raw = os.open(stage, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        created = True
        with os.fdopen(raw, "w+b") as stream:
            with ZipFile(stream, "w") as dst:
                for item in src.infolist():
                    dst.writestr(copy(item), document if item.filename == MAIN else src.read(item))
            stream.flush()
            os.fsync(stream.fileno())
            stream.seek(0)
            with ZipFile(stream) as dst:
                validate_package(dst)
                if (set(dst.namelist()) != set(src.namelist()) or dst.read(MAIN) != document or
                        any(dst.read(n) != src.read(n) for n in src.namelist() if n != MAIN)):
                    raise ValueError("Draft package preservation check failed")
            stream.seek(0)
            digest = hashlib.sha256(stream.read(MAX_ARCHIVE_BYTES + 1)).hexdigest()
            if stream.tell() > MAX_ARCHIVE_BYTES:
                raise ValueError("Draft exceeds the compressed size limit")
        os.link(stage, output.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        return digest
    except FileExistsError as exc:
        raise ValueError("Use a new, distinct output file") from exc
    finally:
        try:
            if created:
                os.unlink(stage, dir_fd=fd)
        finally:
            os.close(fd)


def fill(source, answers, output):
    source, output = Path(source), Path(output)
    if (source.suffix.lower() != ".docx" or output.suffix.lower() != ".docx" or
            source.resolve() == output.resolve() or output.exists() or output.is_symlink()):
        raise ValueError("Use distinct .docx source and new output path")
    snapshot, digest = read_snapshot(source)
    if not isinstance(answers, dict) or answers.get("source_sha256") != digest:
        raise ValueError("Source hash does not match")
    edits = answers.get("edits")
    if not isinstance(edits, list) or not edits:
        raise ValueError("Provide explicit edits")
    with snapshot_zip(snapshot) as src:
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
            if e.get("confirmed_reply_target") is not True or any(
                    not isinstance(e.get(k), str) or not e[k].strip()
                    for k in ("question_ref", "answer", "evidence")):
                raise ValueError("Explicit target confirmation, question reference, answer and evidence required")
            if any(c in e["answer"] for c in "\r\n\t"):
                raise ValueError("Only single-paragraph plain text replies supported")
            targets.add(i)
        for e in edits:
            p = ps[e["paragraph_index"]]
            runs = formatted_runs(p)
            r = runs[0] if runs else etree.SubElement(p, tag("r"))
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
        draft_hash = publish(output, src, data)
    return {"source_sha256": digest, "draft_sha256": draft_hash, "edits": [
        {"paragraph_index": e["paragraph_index"], "question_ref": e["question_ref"], "evidence": e["evidence"]}
        for e in edits
    ], "status": "Draft only; visual and solicitor review outstanding"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("inspect")
    p.add_argument("source")
    p = sub.add_parser("fill")
    p.add_argument("source")
    p.add_argument("answers")
    p.add_argument("output")
    args = parser.parse_args()
    result = inspect(args.source) if args.command == "inspect" else fill(
        args.source, json.loads(Path(args.answers).read_text(encoding="utf-8")), args.output
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
