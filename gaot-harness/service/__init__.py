"""gaot-harness service surface.

Wraps the GAOT-1 kernel (``_warehouse/tools/gaot1``) over HTTP by SUBPROCESS.
The kernel is never imported and never modified; this package only reads the
artefacts it writes and launches its documented CLI.
"""

__version__ = "1.0.0"
SERVICE_NAME = "gaot-harness"
