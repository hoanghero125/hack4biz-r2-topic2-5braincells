"""The one pattern for a plain identifier or code, shared by the loader and the policy checks."""

import re

# The leading marks and the first letter or digit are separate, so a value that cannot match is
# rejected in linear time.
TOKEN = re.compile(r"[._:-]*[A-Za-z0-9][A-Za-z0-9._:-]*")
"""One short token: letters, digits and the four marks, with at least one letter or digit."""

PADDED_TOKEN = re.compile(f" *{TOKEN.pattern} *")
"""A token that may be padded with spaces (only U+0020), as a raw order reference can be."""

# No colon: on Windows a part such as `C:` or `c:x.csv` names a drive and leaves the folder.
NAME_PART = re.compile(r"[._-]*[A-Za-z0-9][A-Za-z0-9._-]*")
"""One `/`-separated part of a file name in the data package: letters, digits, `.`, `_` and `-`,
with at least one letter or digit."""
