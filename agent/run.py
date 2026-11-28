"""Kurulum gerektirmeyen başlatıcı: ``python run.py doctor``.

Paketi kurmadan ``src`` klasörünü yola ekler ve komut satırı girişini çağırır.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from kopru.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
