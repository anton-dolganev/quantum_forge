import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent.parent          # Sprint/
sys.path.insert(0, str(ROOT / "Task_4"))

from rag import RAGPipeline                  # noqa: E402  (after sys.path tweak)

TASK_DIR       = Path(__file__).parent
DEFAULT_QS     = TASK_DIR / "golden_questions.jsonl"
LOG_FILE       = TASK_DIR / "logs.jsonl"
REMOVED_DOCS   = TASK_DIR / "removed_docs"
KB_DIR         = ROOT / "knowledge_base"

NO_INFO_MARKER = "don't have enough information"

def _is_success(result: dict, expected_outcome: str) -> bool:
    """
    True when the pipeline behaved as expected:
      - expected "answer"    → bot is NOT low-confidence AND answer is substantive
      - expected "no_answer" → bot IS low-confidence OR explicitly says "don't know"
    """
    low_conf = result.get("low_confidence", False)
    answer   = result.get("answer", "")

    if expected_outcome == "answer":
        return not low_conf and len(answer) > 100 and NO_INFO_MARKER not in answer.lower()
    else:  # no_answer
        return low_conf or NO_INFO_MARKER in answer.lower()


def _coverage_score(result: dict) -> float:
    """
    Simple proxy for answer quality: 0.0 – 1.0
      - low_confidence   → 0.0
      - short answer     → 0.3
      - medium answer    → 0.6
      - long answer      → 1.0
    Also penalised if 'don't have enough information' appears.
    """
    if result.get("low_confidence"):
        return 0.0
    answer = result.get("answer", "")
    if NO_INFO_MARKER in answer.lower():
        return 0.1
    length = len(answer)
    if length < 100:
        return 0.2
    if length < 300:
        return 0.4
    if length < 600:
        return 0.7
    return 1.0

def _log(record: dict) -> None:
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def evaluate(questions_file: Path) -> None:
    questions = []
    with questions_file.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                questions.append(json.loads(line))

    print(f"\n{'='*70}")
    print(f"  RAG Knowledge Base Evaluation — {len(questions)} questions")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*70}\n")

    pipeline = RAGPipeline()

    results = []
    for q in questions:
        q_id       = q["id"]
        question   = q["question"]
        expected   = q["expected_outcome"]
        topic      = q.get("topic", "—")

        print(f"[{q_id:02d}] {question[:70]}...")
        t0 = time.time()

        try:
            result = pipeline.answer(question)
            elapsed = round(time.time() - t0, 2)
            success = _is_success(result, expected)
            coverage = _coverage_score(result)

            log_record = {
                "timestamp":        datetime.now(timezone.utc).isoformat(),
                "question_id":      q_id,
                "question":         question,
                "topic":            topic,
                "expected_outcome": expected,
                "elapsed_sec":      elapsed,
                "chunks_found":     len(result.get("sources", [])),
                "best_score":       result["scores"][0] if result.get("scores") else 0.0,
                "answer_length":    len(result.get("answer", "")),
                "low_confidence":   result.get("low_confidence", False),
                "query_sanitised":  result.get("query_sanitised", False),
                "blocked_chunks":   result.get("blocked_chunks", []),
                "sources":          result.get("sources", []),
                "success":          success,
                "coverage_score":   coverage,
                "answer_preview":   result.get("answer", "")[:200],
            }
            _log(log_record)

            status_icon = "OK" if success else "FAIL"
            conf_str    = "low-conf" if result.get("low_confidence") else f"score={result['scores'][0] if result.get('scores') else 0:.3f}"
            print(f"     [{status_icon}] expected={expected:<9} {conf_str}  len={len(result.get('answer',''))}  ({elapsed}s)")

        except Exception as exc:
            elapsed = round(time.time() - t0, 2)
            log_record = {
                "timestamp":        datetime.now(timezone.utc).isoformat(),
                "question_id":      q_id,
                "question":         question,
                "topic":            topic,
                "expected_outcome": expected,
                "elapsed_sec":      elapsed,
                "error":            str(exc),
                "success":          False,
                "coverage_score":   0.0,
            }
            _log(log_record)
            print(f"     [ERROR] {exc}")

        results.append(log_record)
        print()

    total     = len(results)
    ok_count  = sum(1 for r in results if r.get("success"))
    fail_count = total - ok_count

    answer_qs    = [r for r in results if r.get("expected_outcome") == "answer"]
    no_answer_qs = [r for r in results if r.get("expected_outcome") == "no_answer"]

    answer_ok    = sum(1 for r in answer_qs    if r.get("success"))
    no_answer_ok = sum(1 for r in no_answer_qs if r.get("success"))

    avg_coverage = (
        sum(r.get("coverage_score", 0) for r in answer_qs) / len(answer_qs)
        if answer_qs else 0.0
    )

    gaps = [r for r in results if not r.get("success") and r.get("expected_outcome") == "no_answer"]
    false_neg = [r for r in results if not r.get("success") and r.get("expected_outcome") == "answer"]

    print(f"\n{'='*70}")
    print("  EVALUATION SUMMARY")
    print(f"{'='*70}")
    print(f"  Total questions  : {total}")
    print(f"  Passed           : {ok_count}/{total}  ({100*ok_count//total}%)")
    print(f"  Failed           : {fail_count}/{total}")
    print()
    print(f"  Known-topic questions : {answer_ok}/{len(answer_qs)} answered correctly")
    print(f"  Gap questions         : {no_answer_ok}/{len(no_answer_qs)} correctly declined")
    print()
    print(f"  Avg coverage score (known topics) : {avg_coverage:.2f} / 1.00")

    if gaps:
        print(f"\n  [!] Bot answered when it SHOULDN'T ({len(gaps)} questions):")
        for r in gaps:
            print(f"      Q{r['question_id']:02d} [{r['topic']}]: {r['question'][:60]}...")

    if false_neg:
        print(f"\n  [!] Bot refused when it SHOULD have answered ({len(false_neg)} questions):")
        for r in false_neg:
            print(f"      Q{r['question_id']:02d} [{r['topic']}]: {r['question'][:60]}...")

    print(f"\n  Logs written to: {LOG_FILE}")
    print(f"{'='*70}\n")

    # Exit with error code if pass rate < 70%
    pass_rate = ok_count / total if total else 0
    sys.exit(0 if pass_rate >= 0.7 else 1)

def _check_gaps_in_kb() -> None:
    """Warn if the removed files are still present in knowledge_base/."""
    still_present = []
    for f in REMOVED_DOCS.glob("*.md"):
        if (KB_DIR / f.name).exists():
            still_present.append(f.name)
    if still_present:
        print("[WARN] The following files are still in knowledge_base/:")
        for fn in still_present:
            print(f"       {fn}")
        print("       Run `python Task_7/evaluate.py --remove-docs` first,")
        print("       or delete them manually and rebuild the index.\n")


def _remove_docs_and_rebuild() -> None:
    """
    Move the 3 key files out of knowledge_base/ and rebuild the ChromaDB index.
    Requires Task_3/build_index.py to be run from the Task_3/ directory.
    """
    import shutil
    import subprocess

    removed = []
    for f in REMOVED_DOCS.glob("*.md"):
        src = KB_DIR / f.name
        if src.exists():
            src.unlink()
            removed.append(f.name)
            print(f"  Removed from knowledge_base/: {f.name}")

    if not removed:
        print("  Nothing to remove — files already absent from knowledge_base/.")
        return

    print(f"\n  Removed {len(removed)} file(s). Rebuilding index...")
    task3_dir = ROOT / "Task_3"
    result = subprocess.run(
        [sys.executable, "build_index.py", "--rebuild"],
        cwd=str(task3_dir),
        capture_output=False,
    )
    if result.returncode != 0:
        print("  [ERROR] Index rebuild failed. Check output above.")
        sys.exit(1)
    print("  Index rebuilt successfully.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Evaluate RAG pipeline quality against the golden question set."
    )
    parser.add_argument(
        "--questions",
        default=str(DEFAULT_QS),
        help=f"Path to JSONL questions file (default: {DEFAULT_QS})",
    )
    parser.add_argument(
        "--remove-docs",
        action="store_true",
        help="Remove the 3 key docs from knowledge_base/ and rebuild the index before evaluation.",
    )
    parser.add_argument(
        "--skip-gap-check",
        action="store_true",
        help="Skip the warning about removed docs still being in knowledge_base/.",
    )
    args = parser.parse_args()

    if args.remove_docs:
        _remove_docs_and_rebuild()
    elif not args.skip_gap_check:
        _check_gaps_in_kb()

    evaluate(Path(args.questions))
