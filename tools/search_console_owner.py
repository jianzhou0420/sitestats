"""Make the service account a verified owner of a site in Google Search Console, without a browser.

    python tools/search_console_owner.py token    # prints the name of the verification file
    (put that file at the root of the site and publish it, see INSTALL.md)
    python tools/search_console_owner.py verify   # Google fetches the file; the account becomes an owner
    python tools/search_console_owner.py add      # adds the site to the account's Search Console
    python tools/search_console_owner.py list     # the sites the account can read

Reads config.SEARCH_SITE and config.KEY_FILE. The Cloud project of the key needs
the Site Verification API and the Search Console API enabled.
"""

import sys
from pathlib import Path

import requests
from google.auth.transport.requests import Request
from google.oauth2 import service_account

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

SCOPES = ["https://www.googleapis.com/auth/siteverification", "https://www.googleapis.com/auth/webmasters"]
VERIFICATION = "https://www.googleapis.com/siteVerification/v1"
SEARCH_CONSOLE = "https://www.googleapis.com/webmasters/v3"


def main() -> None:
    steps = ("token", "verify", "add", "list")
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        sys.exit(f"usage: python tools/search_console_owner.py {' | '.join(steps)}")
    step = sys.argv[1]
    creds = service_account.Credentials.from_service_account_file(str(config.KEY_FILE), scopes=SCOPES)
    creds.refresh(Request())
    headers = {"Authorization": f"Bearer {creds.token}"}
    site = {"type": "SITE", "identifier": config.SEARCH_SITE}
    if step == "token":
        resp = requests.post(f"{VERIFICATION}/token", headers=headers, timeout=30,
                             json={"site": site, "verificationMethod": "FILE"})
        if resp.ok:
            name = resp.json()["token"]
            print(f"Create a file named {name} at the root of the site, containing exactly this one line:\n"
                  f"google-site-verification: {name}\n"
                  f"Publish it, check that {config.SEARCH_SITE}{name} opens, then run the `verify` step.")
            return
    elif step == "verify":
        resp = requests.post(f"{VERIFICATION}/webResource", headers=headers, timeout=60,
                             params={"verificationMethod": "FILE"}, json={"site": site})
    elif step == "add":
        resp = requests.put(f"{SEARCH_CONSOLE}/sites/{requests.utils.quote(config.SEARCH_SITE, safe='')}",
                            headers=headers, timeout=30)
    else:
        resp = requests.get(f"{SEARCH_CONSOLE}/sites", headers=headers, timeout=30)
    print(resp.status_code, resp.text or "(no content: done)")
    if not resp.ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
