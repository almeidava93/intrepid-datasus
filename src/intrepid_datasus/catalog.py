"""What exists on the DATASUS FTP: databases, their file types, layouts ("eras"), states, files and periods.

``DATABASES`` holds one ``Database`` per supported DATASUS system (SIA, SIM, ...), each with
its ``FileType``s. ``REGISTRY`` is SIA's (PA, BI, ...), kept under that name because SIA came
first. Each file type has one or more ``Era``s (layouts over time); each era has its FTP
folder, its local folder (``data/<era.key>/``) and its DuckDB views (``<era.key>`` and
``<era.key>_raw``).

A file type is identified by its ``id``: the bare code for SIA (``PA``, as in stores written
before there was more than one database) and ``<DATABASE>/<CODE>`` for the others
(``SIM/DO``). Ids are what the manifest and partitions store.
"""
from __future__ import annotations

import ftplib
import random
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field, replace
from typing import Mapping

from . import dictionary, dictionary_cnes, dictionary_sim

FTP_HOST = "ftp.datasus.gov.br"
FTP_LEGACY_DIR = "/dissemin/publicos/SIASUS/199407_200712/Dados"  # Jul/1994 - Dec/2007
FTP_CURRENT_DIR = "/dissemin/publicos/SIASUS/200801_/Dados"       # Jan/2008 onward
FTP_SIM_DIR = "/dissemin/publicos/SIM/CID10/DORES"                # SIM deaths by state of residence, 1996 onward
FTP_SIM_PRELIM_DIR = "/dissemin/publicos/SIM/PRELIM/DORES"        # SIM years not yet closed (preliminary)
FTP_CNES_DIR = "/dissemin/publicos/CNES/200508_/Dados"            # CNES: one folder per file type (ST, EP, PF, ...)

# IBGE code, name and region for each state.
STATES: dict[str, tuple[str, str, str]] = {
    "RO": ("11", "Rondônia", "Norte"), "AC": ("12", "Acre", "Norte"),
    "AM": ("13", "Amazonas", "Norte"), "RR": ("14", "Roraima", "Norte"),
    "PA": ("15", "Pará", "Norte"), "AP": ("16", "Amapá", "Norte"),
    "TO": ("17", "Tocantins", "Norte"), "MA": ("21", "Maranhão", "Nordeste"),
    "PI": ("22", "Piauí", "Nordeste"), "CE": ("23", "Ceará", "Nordeste"),
    "RN": ("24", "Rio Grande do Norte", "Nordeste"), "PB": ("25", "Paraíba", "Nordeste"),
    "PE": ("26", "Pernambuco", "Nordeste"), "AL": ("27", "Alagoas", "Nordeste"),
    "SE": ("28", "Sergipe", "Nordeste"), "BA": ("29", "Bahia", "Nordeste"),
    "MG": ("31", "Minas Gerais", "Sudeste"), "ES": ("32", "Espírito Santo", "Sudeste"),
    "RJ": ("33", "Rio de Janeiro", "Sudeste"), "SP": ("35", "São Paulo", "Sudeste"),
    "PR": ("41", "Paraná", "Sul"), "SC": ("42", "Santa Catarina", "Sul"),
    "RS": ("43", "Rio Grande do Sul", "Sul"), "MS": ("50", "Mato Grosso do Sul", "Centro-Oeste"),
    "MT": ("51", "Mato Grosso", "Centro-Oeste"), "GO": ("52", "Goiás", "Centro-Oeste"),
    "DF": ("53", "Distrito Federal", "Centro-Oeste"),
}


@dataclass(frozen=True)
class Era:
    """One layout of a file type: its FTP folder, periods, local table and columns.

    ``first`` and ``last`` are in the file type's period: YYYYMM for monthly types (SIA),
    YYYY for yearly ones (SIM)."""
    key: str        # local folder (data/<key>/...) and DuckDB view name (<key>, <key>_raw)
    ftp_dir: str
    first: int      # first period (YYYYMM or YYYY)
    last: int       # last period, inclusive (999912 / 9999 = still published)
    dictionary: Mapping[str, str] = field(default_factory=dict, compare=False, repr=False)
    quantity_cols: tuple[str, ...] = ()  # cast to BIGINT in the typed view
    value_cols: tuple[str, ...] = ()     # cast to DOUBLE in the typed view
    # Folder with files of periods DATASUS has not closed yet (SIM's PRELIM). A file there is
    # used only while the final folder has none for that state and period.
    prelim_dir: str | None = None
    # Columns computed in the typed view: (name, SQL expression over the raw columns).
    derived: tuple[tuple[str, str], ...] = field(default=(), compare=False, repr=False)

    @property
    def ftp_dirs(self) -> tuple[str, ...]:
        return (self.ftp_dir,) + ((self.prelim_dir,) if self.prelim_dir else ())

    @property
    def view(self) -> str:
        return self.key

    def covers(self, comp: int) -> bool:
        return self.first <= comp <= self.last


@dataclass(frozen=True)
class RemoteFile:
    name: str
    size: int
    uf: str
    competencia: int
    part: str  # "" for a single file; "a", "b", ... (PA) or "1", "2", ... (BI, "_1") for split states
    table: str = "PA"  # file type id ('PA', 'SIM/DO')
    preliminary: bool = False  # listed in the era's prelim_dir


PERIODS = ("month", "year")


@dataclass(frozen=True)
class FileType:
    """One file type of a DATASUS database (SIA's PA, BI, ...; SIM's DO).

    Monthly types (SIA) have files named ``<CODE><UF><YY><MM>[part].dbc``: ``part`` is empty
    for a whole file, or a letter (``PASP2605a.dbc``) or ``_<n>`` (``BISP2605_1.dbc``) when
    DATASUS splits a large state into several files. Other types give their own ``pattern``:
    a regex over the upper-cased name with groups ``uf`` and ``yyyy`` (or ``yy``), plus ``mm``
    for monthly types and optionally ``letter``/``num`` for parts."""
    code: str                 # capital letters, as in the file names
    name: str                 # what DATASUS calls it
    eras: tuple[Era, ...]     # oldest first, not overlapping
    parquet_ratio: float = 0.37  # Parquet size / .dbc size, for disk estimates (PA, May/2026)
    database: str = "SIA"     # key in DATABASES
    period: str = "month"     # 'month': one partition per state-month (competencia=YYYYMM);
                              # 'year': one per state-year (ano=YYYY)
    pattern: str | None = field(default=None, compare=False, repr=False)

    def __post_init__(self):
        if self.period not in PERIODS:
            raise ValueError(f"period must be one of {PERIODS}, got {self.period!r}")
        if not re.fullmatch(r"[A-Z]{2,8}", self.database):
            raise ValueError(f"database code must be capital letters, got {self.database!r}")
        if self.pattern is None:
            if not re.fullmatch(r"[A-Z]{2,3}", self.code):
                raise ValueError(f"file type code must be 2-3 capital letters, got {self.code!r}")
            if self.period != "month":
                raise ValueError("a yearly file type needs its own pattern")
            # The UF is always exactly two letters right before four digits, so one code can
            # never match another's files (AM vs AMP, AB vs ABO): the lengths would not add up.
            pattern = (rf"^{self.code}(?P<uf>[A-Z]{{2}})(?P<yy>\d{{2}})(?P<mm>\d{{2}})"
                       rf"(?:(?P<letter>[A-Z])|_(?P<num>\d{{1,2}}))?\.DBC$")
        else:
            if not re.fullmatch(r"[A-Z][A-Z0-9]{1,7}", self.code):
                raise ValueError(f"file type code must be capital letters or digits, got {self.code!r}")
            pattern = self.pattern
        object.__setattr__(self, "_re", re.compile(pattern, re.IGNORECASE))

    # ---------------------------------------------------------- identity
    @property
    def id(self) -> str:
        """'PA' for SIA (as stores have always written it), 'SIM/DO' for other databases."""
        return self.code if self.database == "SIA" else f"{self.database}/{self.code}"

    @property
    def label(self) -> str:
        """For messages: 'PA', 'SIM DO'."""
        return self.code if self.database == "SIA" else f"{self.database} {self.code}"

    # ----------------------------------------------------------- periods
    @property
    def period_col(self) -> str:
        """Partition column (and folder prefix) holding the period."""
        return "competencia" if self.period == "month" else "ano"

    def span(self, start: int, end: int) -> tuple[int, int]:
        """A YYYYMM range from the command line, in this type's period."""
        return (start, end) if self.period == "month" else (start // 100, end // 100)

    def fmt(self, value: int) -> str:
        return f"{value // 100}-{value % 100:02d}" if self.period == "month" else str(value)

    def periods(self, first: int, last: int) -> list[int]:
        return months(first, last) if self.period == "month" else list(range(first, last + 1))

    @property
    def first(self) -> int:
        return self.eras[0].first

    @property
    def last(self) -> int:
        return self.eras[-1].last

    @property
    def views(self) -> list[str]:
        return [e.view for e in self.eras]

    def era_for(self, value: int) -> Era:
        for era in self.eras:
            if era.covers(value):
                return era
        raise ValueError(f"{self.label} has no layout for {value}")

    def parse(self, name: str, size: int = 0) -> RemoteFile | None:
        """'PASP2605b.dbc' -> RemoteFile(uf='SP', competencia=202605, part='b', table='PA');
        'BISP2605_2.dbc' -> part='2'; 'DOSP2022.dbc' -> competencia=2022, table='SIM/DO';
        'STSP2312.dbc' -> competencia=202312, table='CNES/ST'."""
        m = self._re.match(name)
        if not m:
            return None
        g = m.groupdict()
        uf = g["uf"].upper()
        if uf not in STATES:  # also drops national files such as SIM's DOBR2022.dbc
            return None
        if g.get("yyyy"):
            year = int(g["yyyy"])
        else:
            yy = int(g["yy"])
            year = 1900 + yy if yy >= 90 else 2000 + yy
        if self.period == "month":
            mm = int(g["mm"])
            if not 1 <= mm <= 12:
                return None
            value = year * 100 + mm
        else:
            value = year
        part = (g.get("letter") or g.get("num") or "").lower()
        return RemoteFile(name, size, uf, value, part, self.id)


@dataclass(frozen=True)
class Database:
    """One DATASUS information system and its file types."""
    code: str                    # 'SIA', 'SIM': what --database takes (any case)
    name: str
    types: dict[str, FileType] = field(compare=False, repr=False)  # by code, in display order
    default: tuple[str, ...] = ()  # codes used when --table is not given


# ------------------------------------------------------------------ registry
# One entry per SIA file type. To add one, see docs/contributing/development.md
# ("Adding a new SIA file type"). Other databases are registered further down.
PA = FileType("PA", "Produção Ambulatorial", (
    Era("pa_legacy", FTP_LEGACY_DIR, 199407, 200712, dictionary.PA_LEGACY,
        quantity_cols=dictionary.PA_QUANTITY_COLS, value_cols=dictionary.PA_VALUE_COLS),
    Era("pa", FTP_CURRENT_DIR, 200801, 999912, dictionary.PA,
        quantity_cols=dictionary.PA_QUANTITY_COLS, value_cols=dictionary.PA_VALUE_COLS),
))

BI = FileType("BI", "BPA Individualizado", (
    Era("bi", FTP_CURRENT_DIR, 200801, 999912, dictionary.BI,
        quantity_cols=dictionary.BI_QUANTITY_COLS, value_cols=dictionary.BI_VALUE_COLS),
), parquet_ratio=0.43)  # AC May/2026: 0.41; SP Aug/2026 part 1: 0.45

AM = FileType("AM", "APAC Medicamentos", (
    Era("am", FTP_CURRENT_DIR, 200801, 999912, dictionary.AM,
        quantity_cols=dictionary.AM_QUANTITY_COLS, value_cols=dictionary.AM_VALUE_COLS),
), parquet_ratio=0.5)  # AC May/2026: 0.57; SP Jul/2025 (largest file): 0.47

AQ = FileType("AQ", "APAC Quimioterapia", (
    Era("aq", FTP_CURRENT_DIR, 200801, 999912, dictionary.AQ,
        quantity_cols=dictionary.AQ_QUANTITY_COLS, value_cols=dictionary.AQ_VALUE_COLS),
), parquet_ratio=0.45)  # SP Jul/2025 (largest file): 0.44; SC 2024-2026: 0.48

AR = FileType("AR", "APAC Radioterapia", (
    Era("ar", FTP_CURRENT_DIR, 200801, 999912, dictionary.AR,
        quantity_cols=dictionary.AR_QUANTITY_COLS, value_cols=dictionary.AR_VALUE_COLS),
), parquet_ratio=0.8)  # all 5,491 files: 0.81 (tiny files, ~20 KB Parquet overhead each)

AD = FileType("AD", "APAC Laudos Diversos", (
    Era("ad", FTP_CURRENT_DIR, 200801, 999912, dictionary.AD,
        quantity_cols=dictionary.AD_QUANTITY_COLS, value_cols=dictionary.AD_VALUE_COLS),
), parquet_ratio=0.58)  # all 6,046 files: 1.90 GB Parquet / 3.25 GB .dbc

ATD = FileType("ATD", "APAC Tratamento Dialítico", (
    Era("atd", FTP_CURRENT_DIR, 201408, 999912, dictionary.ATD,
        quantity_cols=dictionary.ATD_QUANTITY_COLS, value_cols=dictionary.ATD_VALUE_COLS),
), parquet_ratio=0.75)  # all 3,911 files: 0.79 GB Parquet / 1.06 GB .dbc

AN = FileType("AN", "APAC Nefrologia", (  # discontinued: replaced by ATD (data ends Jul/2014)
    Era("an", FTP_CURRENT_DIR, 200801, 201410, dictionary.AN,
        quantity_cols=dictionary.AN_QUANTITY_COLS, value_cols=dictionary.AN_VALUE_COLS),
), parquet_ratio=0.66)  # all 2,145 files: 0.30 GB Parquet / 0.46 GB .dbc

PS = FileType("PS", "RAAS Psicossocial", (
    Era("ps", FTP_CURRENT_DIR, 201211, 999912, dictionary.PS,
        quantity_cols=dictionary.PS_QUANTITY_COLS, value_cols=dictionary.PS_VALUE_COLS),
), parquet_ratio=0.62)  # all 4,421 files: 2.05 GB Parquet / 3.31 GB .dbc

SAD = FileType("SAD", "RAAS Atenção Domiciliar", (  # discontinued: last file Oct/2018
    Era("sad", FTP_CURRENT_DIR, 201204, 201810, dictionary.SAD,
        quantity_cols=dictionary.SAD_QUANTITY_COLS, value_cols=dictionary.SAD_VALUE_COLS),
), parquet_ratio=0.89)  # all 1,088 files: 47.3 MB Parquet / 53.4 MB .dbc (tiny files)

AB = FileType("AB", "APAC Cirurgia Bariátrica", (  # follow-up; data ends Apr/2017, + a copy of ABO Jan-Jul/2025
    Era("ab", FTP_CURRENT_DIR, 200801, 202507, dictionary.AB,
        quantity_cols=dictionary.AB_QUANTITY_COLS, value_cols=dictionary.AB_VALUE_COLS),
), parquet_ratio=1.2)  # all 635 files: 19.3 MB Parquet / 16.1 MB .dbc (tiny files, ~25 KB each)

ABO = FileType("ABO", "APAC Acompanhamento Pós-Cirurgia Bariátrica", (  # the same APACs as AB, from 2014
    Era("abo", FTP_CURRENT_DIR, 201401, 999912, dictionary.ABO,
        quantity_cols=dictionary.ABO_QUANTITY_COLS, value_cols=dictionary.ABO_VALUE_COLS),
), parquet_ratio=1.38)  # all 1,621 files: 53.7 MB Parquet / 38.9 MB .dbc (tiny files, ~24 KB each)

ACF = FileType("ACF", "APAC Confecção de Fístula", (  # arteriovenous fistula for dialysis, with ATD
    Era("acf", FTP_CURRENT_DIR, 201408, 999912, dictionary.ACF,
        quantity_cols=dictionary.ACF_QUANTITY_COLS, value_cols=dictionary.ACF_VALUE_COLS),
), parquet_ratio=2.3)  # all 3,795 files: 75.7 MB Parquet / 32.4 MB .dbc (tiny files, ~8.5 KB each)

AMP = FileType("AMP", "APAC Acompanhamento Multiprofissional", (  # pre-dialysis CKD follow-up, with ATD
    Era("amp", FTP_CURRENT_DIR, 201603, 999912, dictionary.AMP,
        quantity_cols=dictionary.AMP_QUANTITY_COLS, value_cols=dictionary.AMP_VALUE_COLS),
), parquet_ratio=1.85)  # all 903 files: 23.0 MB Parquet / 12.4 MB .dbc (tiny files, ~14 KB each)

REGISTRY: dict[str, FileType] = {ft.code: ft for ft in (PA, BI, AM, AQ, AR, AD, ATD, AN, PS, SAD, AB, ABO, ACF, AMP)}
DEFAULT_TABLES = ("PA",)  # what the CLI uses when --table is not given (SIA)

# ---------------------------------------------------------------------- SIM
# Sistema de Informações sobre Mortalidade: one file per state of residence and year.
# DOBR<YYYY>.dbc (national) holds exactly the rows of the 27 state files, so it is not read.
DO = FileType("DO", "Declarações de Óbito", (
    Era("sim_do", FTP_SIM_DIR, 1996, 9999, {**dictionary_sim.DO, **dictionary_sim.DO_DERIVED_DOC}, quantity_cols=dictionary_sim.DO_QUANTITY_COLS,
        prelim_dir=FTP_SIM_PRELIM_DIR, derived=dictionary_sim.DO_DERIVED),
), database="SIM", period="year", pattern=r"^DO(?P<uf>[A-Z]{2})(?P<yyyy>\d{4})\.DBC$",
   parquet_ratio=0.5)  # SP 2022: 0.47 (most of the volume); small states ~0.66

SIM_REGISTRY: dict[str, FileType] = {ft.code: ft for ft in (DO,)}

# --------------------------------------------------------------------- CNES
# Cadastro Nacional de Estabelecimentos de Saúde: a monthly snapshot of the register, one file per
# state and month, each file type in its own folder (Dados/ST/STSP2312.dbc). Files are named like
# SIA's (<CODE><UF><YY><MM>.dbc) and are never split into parts.
ST = FileType("ST", "Estabelecimentos", (
    Era("cnes_st", f"{FTP_CNES_DIR}/ST", 200508, 999912, dictionary_cnes.ST,
        quantity_cols=dictionary_cnes.ST_QUANTITY_COLS),
), database="CNES", parquet_ratio=0.45)  # AC Dec/2023: 39 KB .dbc

EP = FileType("EP", "Equipes", (  # health teams (ESF, eAP, eSB, ...); first file Apr/2007
    Era("cnes_ep", f"{FTP_CNES_DIR}/EP", 200704, 999912, dictionary_cnes.EP),
), database="CNES", parquet_ratio=0.45)

PF = FileType("PF", "Profissionais", (  # one row per link of a professional to a facility and occupation
    Era("cnes_pf", f"{FTP_CNES_DIR}/PF", 200508, 999912, dictionary_cnes.PF,
        quantity_cols=dictionary_cnes.PF_QUANTITY_COLS),
), database="CNES", parquet_ratio=0.45)

CNES_REGISTRY: dict[str, FileType] = {ft.code: ft for ft in (ST, EP, PF)}

# --------------------------------------------------------------- databases
DATABASES: dict[str, Database] = {db.code: db for db in (
    Database("SIA", "Sistema de Informações Ambulatoriais do SUS", REGISTRY, DEFAULT_TABLES),
    Database("SIM", "Sistema de Informações sobre Mortalidade", SIM_REGISTRY, ("DO",)),
    Database("CNES", "Cadastro Nacional de Estabelecimentos de Saúde", CNES_REGISTRY, ("ST",)),
)}
DEFAULT_DATABASES = ("SIA",)  # what the CLI uses when --database is not given


def file_type(id: str) -> FileType:
    """'PA' / 'pa' -> SIA's PA; 'SIM/DO' -> SIM's DO."""
    db, _, code = id.rpartition("/")
    return DATABASES[db.upper() or "SIA"].types[code.upper()]


def all_types() -> list[FileType]:
    return [ft for db in DATABASES.values() for ft in db.types.values()]


def all_eras() -> list[Era]:
    return [era for ft in all_types() for era in ft.eras]


def parse_name(name: str, size: int = 0) -> RemoteFile | None:
    """Parse a file name of any registered type ('PASP2605b.dbc', ...); None if none matches."""
    for ft in all_types():
        rf = ft.parse(name, size)
        if rf:
            return rf
    return None


@dataclass(frozen=True)
class Partition:
    """Everything DATASUS publishes for one file type, state and period (one or more files).

    ``competencia`` is the period in the file type's unit: YYYYMM (SIA) or YYYY (SIM)."""
    uf: str
    competencia: int
    files: tuple[RemoteFile, ...]
    table: str = "PA"  # file type id

    @property
    def file_type(self) -> FileType:
        return file_type(self.table)

    @property
    def preliminary(self) -> bool:
        return any(f.preliminary for f in self.files)

    @property
    def era(self) -> Era:
        return self.file_type.era_for(self.competencia)

    @property
    def size(self) -> int:
        return sum(f.size for f in self.files)

    @property
    def key(self) -> str:
        """Manifest key: 'PA/SP/202605', 'SIM/DO/SP/2022'."""
        return f"{self.table}/{self.uf}/{self.competencia}"

    @property
    def label(self) -> str:
        """For messages: 'PA SP 2026-05', 'SIM DO SP 2022'."""
        ft = self.file_type
        return f"{ft.label} {self.uf} {ft.fmt(self.competencia)}" + (" (preliminary)" if self.preliminary else "")

    def signature(self) -> dict[str, int]:
        """What the local copy was built from. A preliminary file is keyed 'PRELIM/<name>', so
        the partition is rebuilt when DATASUS moves it to the final folder, even unchanged."""
        return {(f"PRELIM/{f.name}" if f.preliminary else f.name): f.size for f in self.files}


def _part_order(f: RemoteFile) -> tuple[int, str]:
    return len(f.part), f.part  # '', 'a', 'b', ... / '1', '2', ..., '10'


def group(files: list[RemoteFile]) -> list[Partition]:
    """Group files into partitions (one per file type, state and month).

    When the FTP holds both a whole file and split parts for the same month (BI SP/MG/RJ
    2023-05 to 2024-02 have ``BISP2305.dbc`` *and* ``BISP2305_1.dbc``, ``_2``), the parts
    are the newer, complete publication and the whole file is dropped: keeping both would
    count every row twice. Likewise a final file wins over a preliminary one (SIM)."""
    by: dict[tuple[str, str, int], list[RemoteFile]] = defaultdict(list)
    for f in files:
        by[(f.table, f.uf, f.competencia)].append(f)
    out = []
    for (table, uf, comp), fs in sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][2], kv[0][1])):
        if any(not f.preliminary for f in fs):
            fs = [f for f in fs if not f.preliminary]
        if any(f.part for f in fs):
            fs = [f for f in fs if f.part]
        out.append(Partition(uf, comp, tuple(sorted(fs, key=_part_order)), table))
    return out


def _parse_list_line(line: str) -> tuple[str, int] | None:
    """Parse an IIS-style LIST line: '10-30-26  09:48PM   169954126 PAPR2604a.dbc'."""
    parts = line.split(maxsplit=3)
    if len(parts) == 4 and parts[2].isdigit():
        return parts[3].strip(), int(parts[2])
    parts = line.split()  # Unix-style fallback: perms links owner group size mon day time name
    if len(parts) >= 9 and parts[4].isdigit():
        return parts[-1], int(parts[4])
    return None


class _PasvFixFTP(ftplib.FTP):
    """The DATASUS server sometimes advertises a wrong IP in PASV replies;
    always open data connections to the host we are already talking to."""

    def makepasv(self):
        _, port = super().makepasv()
        return self.sock.getpeername()[0], port


def connect(timeout: int = 120, host: str = FTP_HOST) -> ftplib.FTP:
    ftp = _PasvFixFTP()
    ftp.connect(host, 21, timeout=timeout)
    ftp.login()
    ftp.set_pasv(True)
    return ftp


def backoff(attempt: int) -> None:
    """Exponential backoff with jitter (attempt starts at 1)."""
    time.sleep(min(5 * 2 ** (attempt - 1), 120) + random.uniform(0, 3))


def wanted_dirs(types: list[FileType], start: int, end: int) -> dict[str, list[Era]]:
    """FTP folders to list for these file types and months (YYYYMM), with the eras each one serves."""
    out: dict[str, list[Era]] = defaultdict(list)
    for ft in types:
        lo, hi = ft.span(start, end)
        for era in ft.eras:
            if era.first <= hi and era.last >= lo:
                for d in era.ftp_dirs:
                    out[d].append(era)
    return dict(out)


def match_listing(names: list[tuple[str, int]], types: list[FileType], eras: list[Era],
                  preliminary: bool = False) -> list[RemoteFile]:
    """Pick out of one folder listing the files of the given types whose period is in one of `eras`."""
    out: dict[str, RemoteFile] = {}
    for name, size in names:
        for ft in types:
            rf = ft.parse(name, size)
            # each folder should only hold its own era; ignore strays.
            # The FTP sometimes lists X.DBC and X.dbc: keep one.
            if rf and any(e in ft.eras and e.covers(rf.competencia) for e in eras):
                out.setdefault(rf.name.upper(), replace(rf, preliminary=True) if preliminary else rf)
                break
    return list(out.values())


def list_remote(types: list[FileType] | None = None, start: int = 0, end: int = 999912,
                retries: int = 5) -> list[RemoteFile]:
    """List the files of the given file types (default: all of SIA) with months (YYYYMM) in range.

    An SIA folder holds every SIA file type, so each needed folder is listed only once."""
    types = list(REGISTRY.values()) if types is None else types
    for attempt in range(1, retries + 1):
        try:
            return _list_remote(types, start, end)
        except (*ftplib.all_errors, EOFError):
            if attempt == retries:
                raise
            backoff(attempt)
    return []


def _list_remote(types: list[FileType], start: int, end: int) -> list[RemoteFile]:
    dirs = wanted_dirs(types, start, end)
    if not dirs:
        return []
    out: list[RemoteFile] = []
    with connect(timeout=180) as ftp:
        for ftp_dir, eras in dirs.items():
            lines: list[str] = []
            ftp.cwd(ftp_dir)
            ftp.retrlines("LIST", lines.append)
            names = [p for p in map(_parse_list_line, lines) if p]
            out += match_listing(names, types, eras, preliminary=any(e.prelim_dir == ftp_dir for e in eras))
    return out


def select(partitions: list[Partition], states: set[str] | None, start: int, end: int,
           tables: set[str] | None = None) -> list[Partition]:
    """Partitions of the given states, months (YYYYMM; a yearly type matches by year) and type ids."""
    out = []
    for p in partitions:
        lo, hi = p.file_type.span(start, end)
        if lo <= p.competencia <= hi and (states is None or p.uf in states) and (tables is None or p.table in tables):
            out.append(p)
    return out


# ---------------------------------------------------------------- arguments
def parse_databases(value: str | None) -> list[Database]:
    """'sim' / 'sia,sim' / 'all' -> databases in registry order (None or '' -> the default, SIA)."""
    if value is None or not value.strip():
        return [DATABASES[c] for c in DEFAULT_DATABASES]
    if value.strip().lower() in ("all", "todos"):
        return list(DATABASES.values())
    wanted: set[str] = set()
    for tok in re.split(r"[,\s]+", value.strip()):
        if not tok:
            continue
        if tok.upper() not in DATABASES:
            raise ValueError(f"unknown database {tok!r} (available: {', '.join(c.lower() for c in DATABASES)}, or all)")
        wanted.add(tok.upper())
    return [db for code, db in DATABASES.items() if code in wanted]


def parse_tables(value: str | None, database: str | None = None) -> list[FileType]:
    """'pa,bi' / 'PA BI' / 'all' -> file types of the chosen databases (default: SIA), in
    registry order. None or '' -> each database's default tables (SIA: PA; SIM: DO)."""
    dbs = parse_databases(database)
    if value is None or not value.strip():
        return [db.types[c] for db in dbs for c in db.default]
    if value.strip().lower() in ("all", "todos"):
        return [ft for db in dbs for ft in db.types.values()]
    wanted: set[str] = set()
    for tok in re.split(r"[,\s]+", value.strip()):
        if not tok:
            continue
        found = [db.types[tok.upper()] for db in dbs if tok.upper() in db.types]
        if not found:
            elsewhere = [db.code for db in DATABASES.values() if db not in dbs and tok.upper() in db.types]
            hint = f"; {tok} is a {elsewhere[0]} table: add --database {elsewhere[0].lower()}" if elsewhere else ""
            avail = ", ".join(c.lower() for db in dbs for c in db.types)
            raise ValueError(f"unknown table {tok!r} (available: {avail}, or all){hint}")
        if len(found) > 1:
            raise ValueError(f"table {tok!r} exists in {', '.join(ft.database for ft in found)}: choose one with --database")
        wanted.add(found[0].id)
    return [ft for db in dbs for ft in db.types.values() if ft.id in wanted]


def parse_states(value: str | None) -> set[str] | None:
    """'SP,RJ' / 'sp rj' / 'all' / 'Sudeste' -> set of UFs (None means every state)."""
    if value is None or value.strip().lower() in ("", "all", "todos", "br"):
        return None
    regions = {r.lower(): r for _, _, r in STATES.values()}
    out: set[str] = set()
    for tok in re.split(r"[,\s]+", value.strip()):
        if not tok:
            continue
        if tok.lower() in regions:
            out |= {uf for uf, (_, _, r) in STATES.items() if r == regions[tok.lower()]}
        elif tok.upper() in STATES:
            out.add(tok.upper())
        else:
            raise ValueError(f"unknown state or region {tok!r} (use codes like SP, RJ, or a region like Sudeste)")
    return out


def parse_period(value: str, *, is_end: bool) -> int:
    """'2023' -> 202301 (start) or 202312 (end); '2023-05' / '202305' -> 202305."""
    v = value.strip().replace("-", "").replace("/", "")
    if re.fullmatch(r"\d{4}", v):
        return int(v) * 100 + (12 if is_end else 1)
    if re.fullmatch(r"\d{6}", v) and 1 <= int(v[4:]) <= 12:
        return int(v)
    raise ValueError(f"expected YYYY or YYYYMM, got {value!r}")


def months(start: int, end: int) -> list[int]:
    out, y, m = [], start // 100, start % 100
    while y * 100 + m <= end:
        out.append(y * 100 + m)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out
