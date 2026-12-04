"""Product branding. Change the product name in one place (or via ``RVC_PRODUCT_NAME``).

The on-disk directory (``.rvc``) and CLI name are part of the repository format and are
therefore *not* changed by the display-name override.
"""

import os

PRODUCT_NAME = os.environ.get("RVC_PRODUCT_NAME", "ResearchVC")
CLI_NAME = "rvc"
REPO_DIR = ".rvc"

DEFAULT_RVCIGNORE = """\
# ResearchVC ignore rules (Git-compatible syntax).
# Secrets, caches and VCS metadata are ignored by built-in defaults; see `rvc doctor`.
*.log
*.tmp
.cache/
"""
