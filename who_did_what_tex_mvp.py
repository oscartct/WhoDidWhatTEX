import time
import requests
from collections import defaultdict

# ---------------------------
# CONFIG — EDIT THESE
# ---------------------------

BASE_URL = "https://www.overleaf.com"

# Your project ID (from the URL: https://www.overleaf.com/project/<PROJECT_ID>)
PROJECT_ID = "6928827ab328d657a28cb171"  # <-- change to your project

# The file you're analysing (as used in the diff URL)
PATHNAME = "main.tex"  # e.g. "main.tex" or "sections/introduction.tex"

# Version range to analyse. This will do:
# (FROM_VERSION -> FROM_VERSION+1), ..., (TO_VERSION-1 -> TO_VERSION)
FROM_VERSION = 1
TO_VERSION = 10

# Your Overleaf session cookie.
# Find the exact name + value from DevTools → Network → diff request → Headers → Cookie.
COOKIE_NAME = "overleaf_session2"  # e.g. "overleaf_session" or "overleaf_session2"
COOKIE_VALUE = "s%3ANIL_J3AcMp5BYNsEeqHGous_tckV19Z1.R0o32abf3QjpRROMxbMYayWbfU4QOzsRE3Ye0efmPKY"


# ---------------------------
# SCRAPER + ANALYSIS
# ---------------------------

def make_session():
    """
    Create a requests.Session with your Overleaf cookie set,
    so Overleaf treats this script like your logged-in browser.
    """
    if not COOKIE_NAME or not COOKIE_VALUE:
        raise RuntimeError("Please set COOKIE_NAME and COOKIE_VALUE at the top of the file.")

    session = requests.Session()
    session.cookies.set(COOKIE_NAME, COOKIE_VALUE, domain="www.overleaf.com")

    # Pretend to be a normal browser a bit
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (OverleafContributionMVP)",
        "Accept": "application/json, text/plain, */*",
        "Referer": f"{BASE_URL}/project/{PROJECT_ID}"
    })

    return session


def fetch_diff(session, project_id, from_version, to_version, pathname):
    """
    Call:
      /project/<ID>/diff?from=X&to=Y&pathname=<file>
    and return the JSON.
    """
    url = f"{BASE_URL}/project/{project_id}/diff"
    params = {
        "from": from_version,
        "to": to_version,
        "pathname": pathname,
    }

    resp = session.get(url, params=params)
    if resp.status_code == 403:
        raise RuntimeError(
            f"403 Forbidden for diff {from_version}->{to_version}. "
            f"Check COOKIE_NAME/COOKIE_VALUE and that this account can access the project."
        )
    if resp.status_code == 404:
        raise RuntimeError(
            f"404 Not Found for diff {from_version}->{to_version}. "
            f"Version numbers or pathname may be wrong."
        )

    resp.raise_for_status()
    return resp.json()


def analyse_inserted_text(diff_json, contributions):
    """
    Look at "i" (insert) chunks in the diff JSON and count how much text
    each user inserted (by character length for now).
    """
    for chunk in diff_json.get("diff", []):
        text = chunk.get("i")
        if not text:
            # Skip unchanged "u" and deleted "d" chunks
            continue

        meta = chunk.get("meta", {})
        users = meta.get("users", [])
        if not users:
            continue

        # Rough metric: number of characters the user inserted in this chunk
        length = len(text)

        for user in users:
            email = user.get("email") or "unknown"
            name = f"{user.get('first_name', '')} {user.get('last_name', '')}".strip()
            key = f"{name} <{email}>"
            contributions[key] += length


def main():
    session = make_session()
    contributions = defaultdict(int)

    # Loop over version pairs: FROM->FROM+1, ..., TO-1->TO
    for v in range(FROM_VERSION, TO_VERSION):
        print(f"Fetching diff from {v} to {v+1}...")
        diff_json = fetch_diff(session, PROJECT_ID, v, v + 1, PATHNAME)
        analyse_inserted_text(diff_json, contributions)
        time.sleep(0.3)  # be polite, don't hammer Overleaf

    # Summarise
    total_chars = sum(contributions.values()) or 1  # avoid division by zero

    print("\nEstimated contributions (by characters inserted across diffs):\n")
    for user, chars in sorted(contributions.items(), key=lambda kv: kv[1], reverse=True):
        pct = 100 * chars / total_chars
        print(f"{user:40s}  {chars:6d} chars  ({pct:5.1f}%)")


if __name__ == "__main__":
    main()
