from collections.abc import Callable
from functools import wraps
import csv
from inspect import signature
import logging
import sys
from time import perf_counter
from typing import Any, ParamSpec, TypeVar

from .errors import LedgerError

P = ParamSpec("P")
R = TypeVar("R")


def validate_params(**validators: Callable[[Any], Any]) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """지정한 인자를 함수 실행 전에 검증하고 정규화한다."""
    def decorate(function: Callable[P, R]) -> Callable[P, R]:
        contract = signature(function)
        unknown = validators.keys() - contract.parameters.keys()
        if unknown:
            raise ValueError(f"Unknown validation parameters: {sorted(unknown)}")

        @wraps(function)
        def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
            bound = contract.bind(*args, **kwargs)
            bound.apply_defaults()
            for name, validate in validators.items():
                bound.arguments[name] = validate(bound.arguments[name])
            return function(*bound.args, **bound.kwargs)
        return wrapped
    return decorate


def timed(function: Callable[P, R]) -> Callable[P, R]:
    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
        start = perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            logging.debug("%s %.3f ms", function.__name__, (perf_counter() - start) * 1000)
    return wrapped


def cli_errors(function: Callable[P, int]) -> Callable[P, int]:
    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return function(*args, **kwargs)
        except LedgerError as error:
            print(f"[오류] {error}\n[힌트] {error.hint}", file=sys.stderr)
            return 2
        except (OSError, UnicodeError, csv.Error) as error:
            print(f"[오류] 파일을 처리하지 못했습니다. {error}\n[힌트] 경로, 권한, UTF-8 CSV 형식을 확인하세요.", file=sys.stderr)
            return 1
        except (EOFError, KeyboardInterrupt):
            print("[오류] 입력이 중단되었습니다.\n[힌트] 명령을 다시 실행하세요.", file=sys.stderr)
            return 1
    return wrapped
