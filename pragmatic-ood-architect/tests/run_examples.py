"""编译并运行文档所链接的实际源码。产物仅存在于临时目录。"""
import os
from pathlib import Path
import shutil
from subprocess import run
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def execute(*args):
    run(args, check=True, cwd=ROOT, timeout=60)


def find_tsc():
    env_tsc = os.environ.get('TSC')
    if env_tsc:
        found = shutil.which(env_tsc)
        if found:
            return found
        p = Path(env_tsc)
        for cand in (p, p.with_suffix('.cmd'), p.with_suffix('.exe')):
            if cand.is_file():
                return str(cand)
        return None
    local_bin = str(ROOT / 'node_modules' / '.bin')
    return shutil.which('tsc', path=local_bin) or shutil.which('tsc')


if __name__ == '__main__':
    allow_missing_tsc = '--allow-missing-tsc' in sys.argv[1:]
    with TemporaryDirectory() as tmp:
        execute('javac', '--release', '17', '-encoding', 'UTF-8', '-d', tmp,
                'examples/code/LockedSetHandle.java', 'tests/TestLockedSetHandle.java')
        execute('java', '-cp', tmp, 'TestLockedSetHandle')
        print('PASS Java: 独占集合，双线程插入与查询。')

        tsc = find_tsc()
        if not tsc:
            msg = '未找到 tsc；将 TSC 设为已有 TypeScript 编译器的绝对路径。'
            if allow_missing_tsc:
                print(f'SKIP TS: {msg}')
                sys.exit(0)
            raise SystemExit(msg)
        execute(tsc, '--strict', '--target', 'ES2022', '--module', 'commonjs', '--outDir', tmp,
                'tests/exportable.test.ts', 'examples/code/exportable.ts')
        execute('node', str(Path(tmp) / 'tests/exportable.test.js'))
        print('PASS TS: 合法对象、缺失/错误方法、错误返回值。')
