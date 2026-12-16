"""CID-10 as SIM codes it: the ``cid10_sim`` lookup.

SIGTAP's ``tb_cid`` (the ``cid10`` view) predates the WHO ICD-10 2019 update, which SIM
uses for deaths from 2025: new 4th characters (I48.0-I48.9, C80.0/C80.9, A09.0/A09.9,
K35.2/K35.8, R57.2, L89.x), dengue moved from A90/A91 to A97, new categories (R65, K64,
C86, G14). DATASUS ships the table SIM uses in its TabWin files for deaths, one CNV file
per ICD-10 chapter (``CID10_01.CNV`` ... ``CID10_22.CNV``), in
``/dissemin/publicos/SIM/CID10/TAB/OBITOS_CID10_TAB.zip`` on the DATASUS FTP (the same
CNVs are in ``CNVS_CID10_v2019.rar`` there).

The table is small (about 14,500 codes) and changes rarely, so it ships with the package
as ``data/cid10_sim.csv``; ``python -m intrepid_datasus.cid10_sim`` rebuilds it from the
FTP.

A CNV line is fixed width, latin-1::

    "      454  &A97 Dengue                       ...  A97 ,"
     |seq (9)|  |description (100 chars)          |codes (TabWin list)

The description starts with an optional marker, the code (sometimes followed by ``-``)
and the name. Markers: ``&`` code added by an update, ``@`` name changed, ``#`` code
discontinued (``A90 Dengue [dengue clássico]  >> A97``: the code that replaces it).
"""
from __future__ import annotations

import csv
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from .catalog import backoff, connect

FTP_DIR = "/dissemin/publicos/SIM/CID10/TAB"
ZIP_NAME = "OBITOS_CID10_TAB.zip"
DATA_PATH = Path(__file__).parent / "data" / "cid10_sim.csv"
COLUMNS = ("codigo", "nome", "capitulo", "atualizacao", "substituida_por", "marca")

CHAPTER_RE = re.compile(r"(?:^|/)CID10_(\d\d)\.cnv$", re.IGNORECASE)  # not the _ST (subtotal) copies
_DESC_RE = re.compile(r"^(?P<mark>[^A-Z0-9\s]*)(?P<code>[A-Z]\d{2,3})(?P<dash>-?)\s+(?P<name>.*)$")
_REPLACED_RE = re.compile(r"\s*>>\s*(?P<to>[A-Z]\d{2}(?:\.?\d)?)\s*$")
UPDATES = {"&": "nova", "@": "alterada", "#": "descontinuada"}


def parse_cnv(text: str, chapter: str) -> list[dict[str, str | None]]:
    """Rows of one chapter file (``CID10_NN.CNV``), in file order."""
    rows = []
    for line in text.splitlines()[1:]:  # first line: 'N <lines> <width> L'
        if not line.strip():
            continue
        desc, tail = line[11:111], line[111:]
        m = _DESC_RE.match(desc.strip())
        if not m:
            raise ValueError(f"CID10_{chapter}: cannot read line {line!r}")
        code, name = m.group("code"), m.group("name").rstrip()
        # A name longer than 100 characters runs into the code field ('...capítulo' + 'sB98 ,',
        # '...mucoso ' + '[C884,linfoma MALT ou TLAB]'): put the overflow back, without the code.
        rest = re.sub(re.escape(code) + r"\s*,?", "", tail, count=1).strip().rstrip(",").strip()
        if rest:
            name += (" " if desc.endswith(" ") else "") + rest
        replaced = _REPLACED_RE.search(name)
        to = None
        if replaced:
            name, to = name[: replaced.start()], replaced.group("to").replace(".", "")
        mark = m.group("mark") + m.group("dash")
        rows.append({
            "codigo": code, "nome": re.sub(r"\s+", " ", name).strip(), "capitulo": chapter,
            "atualizacao": next((UPDATES[c] for c in m.group("mark") if c in UPDATES), None),
            "substituida_por": to, "marca": mark or None,
        })
    return rows


def from_zip(path: Path) -> list[dict[str, str | None]]:
    """Every code of the chapter files in a TabWin zip, ordered by code."""
    by_code: dict[str, dict] = {}
    with zipfile.ZipFile(path) as z:
        members: dict[str, str] = {}
        # the zip has copies for deaths, infant and maternal deaths (tabdo/, tabinf/, tabmat/): prefer tabdo/
        for n in sorted(z.namelist(), key=lambda n: "/tabdo/" not in n.lower()):
            m = CHAPTER_RE.search(n)
            if m:
                members.setdefault(m.group(1), n)
        if len(members) != 22:
            raise ValueError(f"{path.name}: expected the 22 chapter files CID10_01..22.CNV, found {sorted(members)}")
        for chapter, member in sorted(members.items()):
            for row in parse_cnv(z.read(member).decode("latin-1"), chapter):
                if row["codigo"] in by_code:
                    raise ValueError(f"{row['codigo']} is in chapters {by_code[row['codigo']]['capitulo']} and {chapter}")
                by_code[row["codigo"]] = row
    return [by_code[k] for k in sorted(by_code)]


def write_csv(rows: list[dict], path: Path = DATA_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def download(dest: Path, retries: int = 5) -> Path:
    for attempt in range(1, retries + 1):
        try:
            with connect() as ftp, open(dest, "wb") as fh:
                ftp.cwd(FTP_DIR)
                ftp.retrbinary(f"RETR {ZIP_NAME}", fh.write, blocksize=1 << 20)
            return dest
        except Exception:
            if attempt == retries:
                raise
            backoff(attempt)
    return dest


def update(path: Path = DATA_PATH) -> int:
    """Download the TabWin zip from the DATASUS FTP and rewrite the bundled table."""
    with tempfile.TemporaryDirectory() as tmp:
        rows = from_zip(download(Path(tmp) / ZIP_NAME))
    write_csv(rows, path)
    return len(rows)


if __name__ == "__main__":
    n = update(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA_PATH)
    print(f"{n} codes")
