"""동일한 JSONL을 대상으로 전체 로딩과 스트리밍 메모리를 비교한다."""
import argparse
import gc
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

from budget_app.model import Entry
from budget_app.storage import LedgerFiles, write_rows


def measure(operation):
    gc.collect()
    tracemalloc.start()
    started = perf_counter()
    try:
        count = operation()
        seconds = perf_counter() - started
        _, peak = tracemalloc.get_traced_memory()
        return count, seconds, peak / (1024 * 1024)
    finally:
        tracemalloc.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=100000)
    args = parser.parse_args()
    if args.size < 1:
        parser.error("size must be positive")
    with TemporaryDirectory() as directory:
        files = LedgerFiles(Path(directory))
        files.initialize()
        def records():
            for index in range(args.size):
                yield Entry("2024-01-15", "expense", "food", 100 + index, "점심", ("meal",),
                            f"TX-{index:032X}", index + 1).record()
        write_rows(files.entries, records())
        print(f"records={args.size} file_bytes={files.entries.stat().st_size}")
        for name, operation in (
            ("full_list", lambda: len(list(files.rows()))),
            ("stream_scan", lambda: sum(1 for _ in files.rows())),
            ("latest_20", lambda: sum(1 for _, _ in zip(range(20), files.rows(newest=True)))),
        ):
            count, seconds, memory = measure(operation)
            print(f"{name}: count={count} seconds={seconds:.3f} peak_MiB={memory:.3f}")


if __name__ == "__main__":
    main()
