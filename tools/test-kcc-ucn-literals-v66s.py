#!/usr/bin/env python3
"""Check UCN diagnostics and the legacy 7-bit translation mapping."""
import os
import subprocess
import tempfile
from pathlib import Path


def main():
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    count = 0
    with tempfile.TemporaryDirectory(prefix='kcc-ucn-literals-v66s.', dir=tmp) as path:
        work = Path(path)
        for dialect in ('-Pc99', '-Pgnu99'):
            for opt in ('-n', '-O'):
                for escape in (r'\u0041', r'\uD800', r'\u123', r'\U00110000'):
                    for source in ('char s[]="'+escape+'";\n',
                                   "#if '"+escape+"'\n#endif\nint x;\n"):
                        (work / 'probe.c').write_text(source, encoding='ascii')
                        r = subprocess.run([str(prefix/'bin/kcc'), dialect, opt, '-x=pdp6',
                                            '-m=gas', '-S', 'probe.c'], cwd=work,
                                           capture_output=True, text=True, timeout=30)
                        assert r.returncode > 0 and 'Invalid universal character name' in r.stderr, r.stderr
                        assert '[Internal error]' not in r.stderr, r.stderr
                        count += 1
                for width, expected in (('ch7', "'?'"), ('', '0xa3')):
                    source = ("#if '\\u00a3' != "+expected+"\n#error bad narrow mapping\n#endif\n"
                              "#if L'\\u00a3' != 0xa3\n#error bad wide mapping\n#endif\n"
                              "typedef char check[('\\u00a3'=="+expected+")?1:-1];\n"
                              "int main(void){return 0;}\n")
                    (work / 'probe.c').write_text(source, encoding='ascii')
                    flags = ['-x='+width] if width else []
                    r = subprocess.run([str(prefix/'bin/kcc'), dialect, opt, '-x=pdp6', *flags,
                                        '-m=gas', '-S', 'probe.c'], cwd=work,
                                       capture_output=True, text=True, timeout=30)
                    assert r.returncode == 0, r.stderr
                    count += 1
    assert count == 40
    print('%d UCN literal diagnostic and width-mapping checks PASS' % count)


if __name__ == '__main__':
    main()
