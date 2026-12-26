"""Chạy lại phân tích trong kho chung của nhóm và lưu nhật ký vào Evidence/logs/.

    py chay_lai_run_all.py <thư mục kho it5440-5kh-context-use>

Script chỉ chạy hai lệnh mà CONTRIBUTIONS.md yêu cầu, ghi nguyên văn đầu ra và mã thoát.
Không commit, không push. Người chạy tự nhập tên khi được hỏi.
"""
import datetime
import importlib.metadata
import os
import platform
import subprocess
import sys

COMMANDS = [["Code/analysis/run_all.py"], ["Evidence/check_evidence.py"]]


def version(pkg):
    try:
        return "%s %s" % (pkg, importlib.metadata.version(pkg))
    except importlib.metadata.PackageNotFoundError:
        return "%s (chưa cài)" % pkg


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 2 or not os.path.isfile(os.path.join(sys.argv[1], COMMANDS[0][0])):
        sys.exit("Cách dùng: py chay_lai_run_all.py <thư mục kho it5440-5kh-context-use>")
    repo = os.path.abspath(sys.argv[1])
    name = input("Họ tên người chạy: ").strip()
    if not name:
        sys.exit("Cần nhập tên người chạy.")

    def git(*a):
        return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True,
                              encoding="utf-8", check=True).stdout.strip()

    commit, dirty = git("rev-parse", "HEAD"), git("status", "--porcelain")
    out = os.path.join(repo, "Evidence", "logs", "run_all_Lam.txt")
    if os.path.exists(out):
        sys.exit("Đã có %s, không ghi đè. Đổi tên tệp cũ rồi chạy lại." % out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    codes = []
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        def emit(line=""):
            print(line, flush=True)
            fh.write(line + "\n")

        emit("Nhật ký chạy lại")
        emit("Bắt đầu: " + datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
        emit("Người chạy: " + name)
        emit("Máy: %s, %s" % (platform.machine(), platform.processor()))
        emit("Hệ điều hành: " + platform.platform())
        emit("Python %s; %s" % (platform.python_version(),
                                ", ".join(version(p) for p in ("numpy", "scipy", "matplotlib"))))
        emit("Commit: " + commit)
        emit("Cây làm việc trước khi chạy: " + ("có thay đổi:\n" + dirty if dirty else "sạch"))
        emit("Cách chạy: qua script chay_lai_run_all.py (do Claude Code soạn), gọi hai lệnh dưới đây.")
        for args in COMMANDS:
            emit()
            emit("$ python " + " ".join(args))
            p = subprocess.Popen([sys.executable, *args], cwd=repo, env=env, text=True, encoding="utf-8",
                                 errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            for line in p.stdout:
                emit(line.rstrip("\n"))
            codes.append(p.wait())
            emit("exit %d" % codes[-1])
        emit()
        emit("Kết thúc: " + datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
    print("\nĐã lưu:", out)
    sys.exit(max(codes))


if __name__ == "__main__":
    main()
