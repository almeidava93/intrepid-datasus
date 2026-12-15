"""Convert DATASUS .dbc files (compressed DBF) to Parquet.

All columns are kept as text, exactly as DATASUS publishes them (codes keep their
leading zeros). Numeric columns are cast when queried; see query.py.
"""
from __future__ import annotations

import os
import struct
import time
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

CHUNK = 1_000_000  # records per Parquet row group
ORIGIN_COL = "_ARQUIVO_ORIGEM"

# Bytes that str.strip() removes once decoded as Latin-1 (\t-\r, \x1c-\x1f, space, \x85, \xa0).
_SPACE = np.array([chr(b).isspace() for b in range(256)])


def read_dbf_header(path: Path) -> tuple[int, int, int, list[tuple[str, int, int]]]:
    """Return (records, header_len, record_len, [(field, offset, width), ...])."""
    with open(path, "rb") as fh:
        nrec, hlen, rlen = struct.unpack("<IHH", fh.read(32)[4:12])
        fields, off = [], 1  # byte 0 of every record is the deletion flag
        while True:
            d = fh.read(32)
            if not d or d[0] == 0x0D:
                break
            # strip: some names are space-padded (PS files have "TIPPRE  ")
            fields.append((d[:11].split(b"\x00")[0].decode("ascii").strip(), off, d[16]))
            off += d[16]
    if off != rlen:
        raise ValueError(f"{path.name}: field widths add up to {off}, record length is {rlen}")
    # trust the file size over the header count if they disagree (truncated files)
    nrec = min(nrec, max(0, (path.stat().st_size - hlen) // rlen)) if rlen else 0
    return nrec, hlen, rlen, fields


def dbf_to_parquet(dbf: Path, out: Path, origin: str) -> int:
    """Stream a DBF file into Parquet; returns the number of rows written."""
    nrec, hlen, rlen, fields = read_dbf_header(dbf)
    schema = pa.schema([(name, pa.string()) for name, _, _ in fields] + [(ORIGIN_COL, pa.string())])
    tmp = out.with_name(out.name + ".tmp")
    written = 0
    with pq.ParquetWriter(tmp, schema, compression="zstd") as writer:
        if nrec:
            mm = np.memmap(dbf, dtype=np.uint8, mode="r", offset=hlen, shape=(nrec, rlen))
            try:
                for s in range(0, nrec, CHUNK):
                    block = np.ascontiguousarray(mm[s : s + CHUNK])
                    block = block[block[:, 0] != ord("*")]  # drop deleted records
                    n = len(block)
                    cols = {name: _text_column(block[:, o : o + width]) for name, o, width in fields}
                    cols[ORIGIN_COL] = _constant_column(origin, n)
                    writer.write_table(pa.table(cols, schema=schema))
                    written += len(block)
            finally:
                del mm
        else:
            writer.write_table(schema.empty_table())
    os.replace(tmp, out)  # a file only gets its final name once complete
    return written


def _text_column(field: np.ndarray) -> pa.Array:
    """Turn an (n, width) byte matrix of one DBF field into an Arrow string array.

    Same result as decoding each value as Latin-1 after dropping trailing NUL bytes,
    then str.strip(), with blanks as NULL, but built from NumPy buffers directly. Going
    through Python or pandas objects once crashed a worker inside pyarrow (access
    violation in arrow_python.dll) on a large file.
    """
    n, width = field.shape
    if width == 0:
        return pa.nulls(n, pa.string())
    col = np.arange(width)
    # trailing NULs end the value (NumPy's S dtype drops them, as the old code did)
    nonnul = field != 0
    end0 = np.where(nonnul.any(axis=1), width - np.argmax(nonnul[:, ::-1], axis=1), 0)
    keep = ~_SPACE[field] & (col < end0[:, None])
    valid = keep.any(axis=1)
    start = np.where(valid, np.argmax(keep, axis=1), 0)
    end = np.where(valid, width - np.argmax(keep[:, ::-1], axis=1), 0)
    sel = (col >= start[:, None]) & (col < end[:, None])
    # Latin-1 -> UTF-8: bytes >= 0x80 become two bytes
    vals = field[sel]
    high = vals >= 0x80
    pairs = np.empty((len(vals), 2), dtype=np.uint8)
    pairs[:, 0] = np.where(high, 0xC0 | (vals >> 6), vals)
    pairs[:, 1] = 0x80 | (vals & 0x3F)
    data = pairs[np.column_stack([np.ones_like(high), high])]
    lengths = (sel * (1 + (field >= 0x80))).sum(axis=1)
    offsets = np.zeros(n + 1, dtype=np.int32)
    np.cumsum(lengths, out=offsets[1:])
    nulls = int(n - valid.sum())
    bitmap = pa.py_buffer(np.packbits(valid, bitorder="little")) if nulls else None
    return pa.Array.from_buffers(pa.string(), n, [bitmap, pa.py_buffer(offsets), pa.py_buffer(data)],
                                 null_count=nulls)


def _constant_column(value: str, n: int) -> pa.Array:
    b = np.frombuffer(value.encode("utf-8"), dtype=np.uint8)
    offsets = (np.arange(n + 1, dtype=np.int64) * len(b)).astype(np.int32)
    return pa.Array.from_buffers(pa.string(), n, [None, pa.py_buffer(offsets), pa.py_buffer(np.tile(b, n))],
                                 null_count=0)


def unlink_retry(path: Path, tries: int = 6) -> None:
    """Windows can briefly lock a file that was just closed (WinError 32); retry."""
    for i in range(tries):
        try:
            path.unlink(missing_ok=True)
            return
        except PermissionError:
            time.sleep(0.2 * (i + 1))
    path.unlink(missing_ok=True)


def dbc_to_parquet(dbc: Path, out: Path) -> int:
    from pyreaddbc import dbc2dbf  # imported here so tests can run without it

    dbf = out.with_name(out.stem + ".dbf.tmp")
    try:
        dbc2dbf(str(dbc), str(dbf))
        return dbf_to_parquet(dbf, out, origin=dbc.name)
    except Exception as e:
        raise RuntimeError(f"{dbc.name}: could not convert ({type(e).__name__}: {e})") from e
    finally:
        unlink_retry(dbf)
