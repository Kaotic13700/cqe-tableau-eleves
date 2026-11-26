"""Overlay hébergé : options OKX à la place de Deribit + secours d'amplitude.

Deribit répond HTTP 403 à l'hébergeur Streamlit. Ce correctif remplace, dans le
paquet extrait, uniquement les fichiers listés dans ``hosted_okx_patch.zip``.
Il est rejoué si le paquet ou le correctif change, et ignoré sinon.
"""

from __future__ import annotations

import hashlib
import os
import zipfile
from pathlib import Path

PATCH = Path(__file__).resolve().parent / "hosted_okx_patch.zip"
PREFIX = "src/crypto_quant_engine/"


def install_okx_options_patch(runtime: Path, bundle_digest: str) -> str:
    if not PATCH.exists():
        return "none"
    digest = hashlib.sha256(PATCH.read_bytes()).hexdigest()[:16]
    root = Path(runtime).resolve()
    marker = root / ".okx_patch.sha256"
    expected = f"{bundle_digest}:{digest}"
    try:
        if marker.read_text(encoding="utf-8").strip() == expected:
            return digest
    except OSError:
        pass
    with zipfile.ZipFile(PATCH) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            if not member.filename.startswith(PREFIX) or not member.filename.endswith(".py"):
                raise RuntimeError("Fichier inattendu dans le correctif OKX : " + member.filename)
            destination = (root / member.filename).resolve()
            if root not in destination.parents:
                raise RuntimeError("Chemin non sûr dans le correctif OKX.")
            data = archive.read(member)
            if destination.exists() and destination.read_bytes() == data:
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = destination.with_name(destination.name + f".{os.getpid()}.tmp")
            temporary.write_bytes(data)
            temporary.replace(destination)
    marker.write_text(expected, encoding="utf-8")
    return digest
