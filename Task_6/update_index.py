import argparse
import hashlib
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from langchain_text_splitters import RecursiveCharacterTextSplitter


ROOT               = Path(__file__).parent
DOCS_DIR           = ROOT / "docs"
CHROMA_PERSIST_DIR = ROOT.parent / "Task_3" / "chroma_db"
COLLECTION_NAME    = "synth_flux_kb"
STATE_FILE         = ROOT / "state.json"
LOG_FILE           = ROOT / "update.log"

CHUNK_SIZE    = 800
CHUNK_OVERLAP = 100

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("update_index")


def _log_json(record: dict) -> None:
    """Append a JSON-line entry to update.log."""
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def _load_state() -> dict[str, str]:
    """Return {relative_path: md5_hex} from state.json, or {} if missing."""
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def _save_state(state: dict[str, str]) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _md5(path: Path) -> str:
    h = hashlib.md5()
    h.update(path.read_bytes())
    return h.hexdigest()

def _chunk_file(path: Path) -> tuple[list[str], list[dict], list[str]]:
    """
    Split a .md file into chunks.

    Returns (texts, metadatas, ids) — same format as Task 3.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    raw = path.read_text(encoding="utf-8")

    title = path.stem
    for line in raw.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break

    chunks = splitter.split_text(raw)
    texts, metadatas, ids = [], [], []

    for i, chunk in enumerate(chunks, 1):
        chunk_id = f"{path.stem}::chunk_{i:03d}"
        texts.append(chunk)
        metadatas.append(
            {
                "source":   path.name,
                "title":    title,
                "filepath": str(path.resolve()),
                "chunk_id": chunk_id,
            }
        )
        ids.append(chunk_id)

    return texts, metadatas, ids


def _get_collection(dry_run: bool = False) -> chromadb.Collection | None:
    if dry_run:
        return None
    client = chromadb.PersistentClient(path=str(CHROMA_PERSIST_DIR))
    ef = DefaultEmbeddingFunction()
    return client.get_collection(name=COLLECTION_NAME, embedding_function=ef)


def _delete_file_chunks(collection: chromadb.Collection, filename: str) -> int:
    """Delete all chunks whose 'source' metadata equals *filename*. Returns count."""
    result = collection.get(where={"source": filename}, include=[])
    ids = result["ids"]
    if ids:
        collection.delete(ids=ids)
    return len(ids)


def _add_chunks(
    collection: chromadb.Collection,
    texts: list[str],
    metadatas: list[dict],
    ids: list[str],
    batch: int = 500,
) -> None:
    for i in range(0, len(texts), batch):
        end = min(i + batch, len(texts))
        collection.add(
            documents=texts[i:end],
            metadatas=metadatas[i:end],
            ids=ids[i:end],
        )

def run_update(docs_dir: Path, dry_run: bool = False) -> dict:
    """
    Scan docs_dir, detect changes, update ChromaDB.

    Returns a summary dict suitable for logging.
    """
    started_at = datetime.now(timezone.utc).isoformat()
    t0 = time.time()

    state = _load_state()
    collection = _get_collection(dry_run)

    # Current files on disk
    disk_files = {
        p.name: p for p in sorted(docs_dir.glob("*.md"))
    }

    added_files:   list[str] = []
    updated_files: list[str] = []
    deleted_files: list[str] = []
    added_chunks   = 0
    deleted_chunks = 0
    errors:        list[str] = []

    # --- Detect new / modified files ---
    for filename, path in disk_files.items():
        current_hash = _md5(path)
        stored_hash  = state.get(filename)

        if stored_hash is None:
            # New file
            logger.info("NEW      %s", filename)
            try:
                texts, metadatas, ids = _chunk_file(path)
                if not dry_run:
                    _add_chunks(collection, texts, metadatas, ids)
                added_chunks += len(ids)
                added_files.append(filename)
                state[filename] = current_hash
            except Exception as exc:
                msg = f"Failed to index {filename}: {exc}"
                logger.error(msg)
                errors.append(msg)

        elif current_hash != stored_hash:
            # Modified file — remove old chunks then re-add
            logger.info("MODIFIED %s", filename)
            try:
                if not dry_run:
                    n_del = _delete_file_chunks(collection, filename)
                else:
                    n_del = 0
                deleted_chunks += n_del

                texts, metadatas, ids = _chunk_file(path)
                if not dry_run:
                    _add_chunks(collection, texts, metadatas, ids)
                added_chunks += len(ids)
                updated_files.append(filename)
                state[filename] = current_hash
            except Exception as exc:
                msg = f"Failed to update {filename}: {exc}"
                logger.error(msg)
                errors.append(msg)
        else:
            logger.debug("UNCHANGED %s", filename)

    # --- Detect deleted files ---
    for filename in list(state.keys()):
        if filename not in disk_files:
            logger.info("DELETED  %s", filename)
            try:
                if not dry_run:
                    n_del = _delete_file_chunks(collection, filename)
                else:
                    n_del = 0
                deleted_chunks += n_del
                deleted_files.append(filename)
                del state[filename]
            except Exception as exc:
                msg = f"Failed to remove {filename}: {exc}"
                logger.error(msg)
                errors.append(msg)

    if not dry_run:
        _save_state(state)

    total_chunks = collection.count() if (not dry_run and collection) else "n/a (dry-run)"
    elapsed = round(time.time() - t0, 2)

    summary = {
        "started_at":     started_at,
        "finished_at":    datetime.now(timezone.utc).isoformat(),
        "elapsed_sec":    elapsed,
        "dry_run":        dry_run,
        "docs_dir":       str(docs_dir),
        "added_files":    added_files,
        "updated_files":  updated_files,
        "deleted_files":  deleted_files,
        "added_chunks":   added_chunks,
        "deleted_chunks": deleted_chunks,
        "total_chunks":   total_chunks,
        "errors":         errors,
    }

    _log_json(summary)

    logger.info(
        "Done in %.1fs | +%d files / ~%d files / -%d files | "
        "+%d chunks / -%d chunks | total %s | errors: %d",
        elapsed,
        len(added_files), len(updated_files), len(deleted_files),
        added_chunks, deleted_chunks,
        total_chunks,
        len(errors),
    )

    return summary

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Incremental update of the ChromaDB knowledge-base index."
    )
    parser.add_argument(
        "--docs",
        default=str(DOCS_DIR),
        help=f"Directory to watch for .md files (default: {DOCS_DIR})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Detect changes but do NOT modify the index or state file.",
    )
    args = parser.parse_args()

    summary = run_update(Path(args.docs), dry_run=args.dry_run)
    sys.exit(1 if summary["errors"] else 0)
