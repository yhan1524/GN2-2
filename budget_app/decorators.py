"""공통 관심사(예외 처리, 시간 측정)를 데코레이터로 분리한다."""
import errno
import sys
import time
from functools import wraps
from typing import Callable

from .models import AppError


def _show_error(message: str, hint: str) -> None:
    print(f"[오류] {message}", file=sys.stderr)
    if hint:
        print(f"[힌트] {hint}", file=sys.stderr)


def handle_errors(func: Callable[..., int]) -> Callable[..., int]:
    """예외를 잡아 스택트레이스 대신 '원인 + 힌트' 를 출력하고 종료 코드를 돌려준다.
    정상 = 0, 오류 = 1, 사용자 취소 = 130"""
    @wraps(func)
    def wrapper(*args, **kwargs) -> int:
        try:
            return func(*args, **kwargs)
        except AppError as e:
            _show_error(str(e), e.hint)
        except ValueError as e:
            _show_error(str(e), "입력 형식을 확인하세요. 사용법은 -help 로 볼 수 있습니다.")
        except PermissionError as e:
            _show_error(f"파일 권한이 없습니다: {e.filename}",
                        "엑셀 등 다른 프로그램에서 파일을 닫거나, 쓰기 권한이 있는 폴더를 -data-dir 로 지정하세요.")
        except IsADirectoryError as e:
            _show_error(f"파일 이름 대신 폴더를 지정했습니다: {e.filename}",
                        "파일 이름까지 적으세요. 예: -out ./dec.csv")
        except NotADirectoryError as e:
            _show_error(f"폴더 자리에 파일이 있습니다: {e.filename}",
                        "-data-dir 에는 폴더 경로를 지정하세요. 예: -data-dir ./data")
        except OSError as e:
            if e.errno == errno.ENOSPC:
                _show_error("디스크 공간이 부족해 저장하지 못했습니다.",
                            "공간을 확보한 뒤 다시 실행하세요. 기존 데이터는 바뀌지 않았습니다.")
            else:
                _show_error(f"파일 처리 중 오류: {e.strerror} ({e.filename})",
                            "경로가 맞는지, 파일이 다른 프로그램에서 쓰이고 있지 않은지 확인하세요.")
        except (KeyboardInterrupt, EOFError):
            print("\n입력이 취소되었습니다.", file=sys.stderr)
            return 130
        except Exception as e:  # 예상하지 못한 오류도 스택트레이스 없이
            _show_error(f"예상하지 못한 오류: {e}", "데이터 파일이 손상되지 않았는지 확인하세요.")
        return 1
    return wrapper


def timer(func: Callable) -> Callable:
    """함수 실행 시간을 출력한다."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        print(f"(처리 시간: {time.perf_counter() - start:.3f}초)")
        return result
    return wrapper
