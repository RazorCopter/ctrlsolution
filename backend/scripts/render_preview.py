"""Anteprima di sviluppo dei report PDF (non fa parte dell'applicazione).

Uso:  python scripts/render_preview.py payload.json [--png] [--out cartella]

`payload.json` contiene {"payload": ..., "sha": ..., "id": ...} (lo snapshot serializzato). Scrive il PDF e,
con --png, un'immagine per pagina (richiede pymupdf, solo dev) per il controllo visivo.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from reports.render import render_payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--png", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("preview"))
    parser.add_argument("--dpi", type=int, default=110)
    args = parser.parse_args()
    data = json.loads(args.source.read_text(encoding="utf-8"))
    payload = data["payload"]
    started = time.perf_counter()
    result = render_payload(payload["meta"]["kind"], payload, snapshot_id=data["id"], payload_sha256=data["sha"])
    elapsed = time.perf_counter() - started
    args.out.mkdir(parents=True, exist_ok=True)
    pdf = args.out / f"{args.source.stem}.pdf"
    pdf.write_bytes(result.bytes)
    print(f"{pdf}: {result.pages} pagine, {len(result.bytes) / 1024:.0f} KB, {elapsed:.2f} s")
    if args.png:
        import pymupdf

        with pymupdf.open(pdf) as doc:
            for number, page in enumerate(doc, start=1):
                page.get_pixmap(dpi=args.dpi).save(args.out / f"{args.source.stem}_p{number:02d}.png")


if __name__ == "__main__":
    main()
