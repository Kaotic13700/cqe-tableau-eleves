from __future__ import annotations

import hashlib
import os
import sys
import time
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BUNDLE = ROOT / "app_bundle.zip"
RUNTIME = ROOT / ".app_runtime"
MARKER = RUNTIME / ".bundle.sha256"
LOCK = ROOT / ".app_runtime.lock"


def _bundle_digest() -> str:
    digest = hashlib.sha256()
    with BUNDLE.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _extract_bundle() -> str:
    digest = _bundle_digest()
    if MARKER.exists() and MARKER.read_text(encoding="utf-8").strip() == digest:
        return digest

    deadline = time.monotonic() + 120
    lock_handle: int | None = None
    while lock_handle is None:
        try:
            lock_handle = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if MARKER.exists() and MARKER.read_text(encoding="utf-8").strip() == digest:
                return digest
            if time.monotonic() >= deadline:
                raise TimeoutError("Initialisation du paquet Streamlit trop longue.")
            time.sleep(0.1)

    try:
        if MARKER.exists() and MARKER.read_text(encoding="utf-8").strip() == digest:
            return digest
        # Une mise à jour du code ne doit pas supprimer .runtime_data, où la
        # collecte du processus hébergé conserve ses observations append-only.
        RUNTIME.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(BUNDLE) as archive:
            root = RUNTIME.resolve()
            for member in archive.infolist():
                destination = (RUNTIME / member.filename).resolve()
                if root not in destination.parents and destination != root:
                    raise RuntimeError("Chemin non sûr détecté dans le paquet Streamlit.")
            archive.extractall(RUNTIME)
        MARKER.write_text(digest, encoding="utf-8")
    finally:
        os.close(lock_handle)
        LOCK.unlink(missing_ok=True)
    return digest


bundle_digest = _extract_bundle()
# Options OKX (Deribit refuse l'hébergeur) : appliqué avant le correctif macro,
# qui adapte ensuite dashboard/app.py comme pour le paquet d'origine.
from hosted_okx_options import install_okx_options_patch
okx_patch_digest = install_okx_options_patch(RUNTIME, bundle_digest)
from hosted_current_macro import install_hosted_memory_readers
install_hosted_memory_readers(RUNTIME)
# Retention is confined to the disposable hosted cache.
from hosted_cache_retention import start_hosted_retention
start_hosted_retention(RUNTIME / '.runtime_data')
os.chdir(RUNTIME)
sys.path.insert(0, str(RUNTIME / "src"))
# Community Cloud may update the archive without restarting its Python
# process. Drop modules loaded from the previous archive exactly once per
# digest so the new collector and chart code are imported from disk.
runtime_revision = bundle_digest + ":hosted-memory-retention-v1:okx-" + okx_patch_digest
if os.environ.get("CQE_LOADED_BUNDLE_DIGEST") != runtime_revision:
    for module_name in list(sys.modules):
        if module_name == "crypto_quant_engine" or module_name.startswith("crypto_quant_engine."):
            sys.modules.pop(module_name, None)
    os.environ["CQE_LOADED_BUNDLE_DIGEST"] = runtime_revision
# Streamlit reruns this wrapper for every session while imported modules remain
# cached process-wide.  Force the dashboard module to execute for the current
# session, including after Community Cloud's prewarming run.
sys.modules.pop("crypto_quant_engine.dashboard.app", None)
dashboard_package = sys.modules.get("crypto_quant_engine.dashboard")
if dashboard_package is not None:
    # ``from crypto_quant_engine.dashboard import app`` may otherwise reuse the
    # stale attribute kept on the parent package even after sys.modules is
    # cleared, leaving later Streamlit sessions with an empty page.
    dashboard_package.__dict__.pop("app", None)
entrypoint = RUNTIME / "student_app_impl.py"
code = compile(entrypoint.read_bytes(), str(entrypoint), "exec")
exec(code, {"__name__": "__main__", "__file__": str(entrypoint)})
