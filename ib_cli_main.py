"""Intelligent Backup GUI'siz dosya dönüştürme CLI giriş noktası (ibc.bat / ibc.exe)."""

import sys
from typing import List, Optional


def main(argv: Optional[List[str]] = None) -> int:
    """Komut satırı argümanlarını tkinter/SingleInstanceLock yüklemeden convert motoruna iletir."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0].lower() == "convert":
        args = args[1:]
    from ib_core.ib_converter_cli import run_convert_cli

    return run_convert_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
