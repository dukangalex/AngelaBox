#!/usr/bin/env python3
"""Disposable CI copy only. Keep log.output only for the synthetic test sink.
Never run on production sources: logging to disk is intentionally unsafe there.
"""
from pathlib import Path
import sys
root = Path(sys.argv[1])
source = root / 'app/src/main/java/io/nekohasekai/sfa/utils'
sink = '/data/user/0/io.chainbox.app.isolated/files/wabi-reject-core.log'
changes = {
    'ConfigCompat.kt': (
        '        if (!log.has("output")) return false\n        log.remove("output")',
        f'        if (!log.has("output")) return false\n        if (log.optString("output") == "{sink}") return false // TEST-ONLY\n        log.remove("output")',
    ),
    'ConfigQuicOverride.kt': (
        '        log.put("level", "info")',
        f'        log.put("level", if (log.optString("output") == "{sink}") "debug" else "info") // TEST-ONLY',
    ),
}
for name, (old, new) in changes.items():
    path = source / name
    before = path.read_text()
    if before.count(old) != 1 or 'TEST-ONLY' in before:
        raise SystemExit(f'refusing unexpected source in {name}')
    path.write_text(before.replace(old, new, 1))
    print(f'TEST-ONLY {name}: changed one exact logging guard; isolated package only')
