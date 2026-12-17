"""Your installation's settings. Copy this file to config_local.py and fill it in.

config_local.py is ignored by git; it overrides the defaults in config.py.
INSTALL.md says where each value comes from.
"""

from pathlib import Path

# --- required -----------------------------------------------------------------

# The numeric ID of your GA4 property (Admin → Property details), not the G-… Measurement ID.
PROPERTY_ID = "123456789"

# The JSON key of the read-only service account. Keep it out of every repository.
KEY_FILE = Path.home() / ".config" / "sitestats" / "ga-reader.json"

# The host your public site is served from, exactly as in the address bar. Only hits on it are counted.
SITE_HOST = "yourname.github.io"

# The reporting time zone of the GA4 property, as an IANA name.
TIMEZONE = "Europe/London"

# The day the property started collecting; the "all" range starts here.
FIRST_DATE = "2026-01-01"

# The day embed/analytics.js went live on the site. Leave it out for a new property (it then equals FIRST_DATE).
# OUTBOUND_CUTOVER = "2026-01-01"

# --- optional sections (INSTALL.md steps 6 and 7); each stays hidden until set -----

# SEARCH_SITE = "https://yourname.github.io/"   # the site as a Search Console property
# SEARCH_ADDED = "2026-01-01"                   # the day you added it there

# GITHUB_OWNER = "yourname"                     # the account `gh` is logged in as

# --- optional -------------------------------------------------------------------

# Where pulled data is kept. The default is the folder var/ inside the clone.
# DATA_DIR = Path.home() / "sitestats-data"

# The language the page opens in: "en" or "zh". It can also be switched on the page.
# LANGUAGE = "en"

# HOST = "127.0.0.1"
# PORT = 8137
