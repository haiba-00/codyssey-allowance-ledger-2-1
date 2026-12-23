"""임시 폴더에서 CLI의 주요 흐름을 실행한다."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main() -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        env = dict(os.environ, PYTHONUTF8="1")
        def run(*args: str, input_text: str | None = None) -> str:
            result = subprocess.run([sys.executable, "-m", "budget_app", "-data-dir", str(root / "data"), *args],
                                    input=input_text, capture_output=True, encoding="utf-8", env=env, check=True)
            print(result.stdout, end="")
            return result.stdout
        output = run("add", input_text="2024-01-15\nexpense\nfood\n15000\n점심\nmeal\n")
        identifier = output.split("id=")[1].strip()
        run("list", "-limit", "3")
        run("update", "-id", identifier, "-amount", "17000")
        run("budget", "set", "-month", "2024-01", "-amount", "10000")
        run("summary", "-month", "2024-01")
        run("export", "-out", str(root / "export.csv"), "-month", "2024-01")
        run("delete", "-id", identifier)
        run("import", "-from", str(root / "export.csv"))
        run("search", "-q", "점심")


if __name__ == "__main__":
    main()
