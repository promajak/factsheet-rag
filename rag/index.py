"""Rebuild a disk-backed index and publish it only after every PDF succeeds."""

import json
import logging
import os
import sqlite3
import tempfile
from array import array
from dataclasses import asdict, replace
from pathlib import Path

from .documents import batches, extract
from .sources import cached_pdf, read_manifest

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE meta (model TEXT, digest TEXT, dimensions INTEGER);
CREATE TABLE sources (id TEXT PRIMARY KEY, ticker TEXT, provider TEXT, document_type TEXT, details TEXT);
CREATE TABLE chunks (id INTEGER PRIMARY KEY, source_id TEXT, page INTEGER, text TEXT, vector BLOB);
CREATE INDEX chunks_by_source ON chunks(source_id);
"""


def build(config, model):
    sources = read_manifest(config.manifest)
    model_digest = model.digest(config.embed_model)
    config.state.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=config.state, suffix=".sqlite3", delete=False
    ) as handle:
        staging = Path(handle.name)
    count = dimensions = 0
    try:
        conn = sqlite3.connect(staging)
        try:
            conn.executescript(SCHEMA)
            for source in sources:
                pdf = cached_pdf(source, config.pdf(source.sha256))
                if pdf is None:
                    raise ValueError(
                        f"Missing or changed PDF for {source.symbol}. Run fetch."
                    )
                source = replace(source, sha256=pdf.stem)
                conn.execute(
                    "INSERT INTO sources VALUES (?,?,?,?,?)",
                    (
                        source.sha256,
                        source.symbol,
                        source.provider,
                        source.document_type,
                        json.dumps(asdict(source)),
                    ),
                )
                for batch in batches(extract(pdf, source, config), config.batch_size):
                    vectors = model.embed([text for _, text in batch])
                    for (page, text), vector in zip(batch, vectors, strict=True):
                        if dimensions and len(vector) != dimensions:
                            raise ValueError(
                                "Embedding dimensions changed during indexing"
                            )
                        dimensions = len(vector)
                        conn.execute(
                            "INSERT INTO chunks(source_id,page,text,vector) VALUES(?,?,?,?)",
                            (source.sha256, page, text, array("f", vector).tobytes()),
                        )
                        count += 1
                logger.info("Indexed %s %s", source.symbol, source.document_type)
            conn.execute(
                "INSERT INTO meta VALUES (?,?,?)",
                (config.embed_model, model_digest, dimensions),
            )
            conn.commit()
        finally:
            conn.close()
        os.replace(staging, config.db)
    finally:
        staging.unlink(missing_ok=True)
        try:
            model.unload_embedder()
        except (RuntimeError, OSError) as error:
            logger.warning("Unable to release embedding model: %s", error)
    return len(sources), count
