"""Writable user paths for source and frozen desktop builds."""
import getpass
import hashlib
import os
import sys
import tempfile
from pathlib import Path


def workspace_root():
    configured=os.environ.get('CT_EXPORT_WORKSPACE')
    if configured:return Path(configured).expanduser().resolve()
    return Path.home()/'CT Layer Exporter' if getattr(sys,'frozen',False) else Path.cwd().resolve()


def default_cache():
    identity=hashlib.sha256(getpass.getuser().encode('utf-8')).hexdigest()[:12]
    return Path(tempfile.gettempdir())/('ct_layer_exporter_'+identity)
