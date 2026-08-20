"""
SharePoint / OneDrive URL normalization helpers.
Mirrors normalizeSharePointUrl() and encodeSharingUrlToGraphShareId() in server.ts.
"""
import base64
from urllib.parse import urlparse, urlunparse, urlencode, parse_qs


def normalize_sharepoint_url(raw_url: str) -> str:
    """
    Normalize various SharePoint / OneDrive / cloud storage links
    to a direct download URL.

    Mirrors normalizeSharePointUrl() in server.ts.
    """
    url = raw_url.strip()
    if not url:
        return url

    try:
        parsed = urlparse(url)
        hostname = parsed.hostname or ""

        # ── Google Sheets → export as xlsx ────────────────────────────────
        if "docs.google.com" in hostname and "/spreadsheets/d/" in parsed.path:
            import re
            match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", parsed.path)
            if match:
                sheet_id = match.group(1)
                return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"

        # ── OneDrive personal (1drv.ms short URL) ─────────────────────────
        if "1drv.ms" in hostname:
            return url  # pass-through; follow redirect later

        # ── OneDrive live.com → add download=1 ────────────────────────────
        if "onedrive.live.com" in hostname:
            from urllib.parse import parse_qs, urlencode, urlunparse
            query = parse_qs(parsed.query, keep_blank_values=True)
            query["download"] = ["1"]
            new_query = urlencode({k: v[0] for k, v in query.items()})
            return urlunparse(parsed._replace(query=new_query))

        # ── SharePoint Online → remove web=1, add download=1 ──────────────
        if "sharepoint.com" in hostname:
            from urllib.parse import parse_qs, urlencode, urlunparse
            query = parse_qs(parsed.query, keep_blank_values=True)
            query.pop("web", None)
            query["download"] = ["1"]
            new_query = urlencode({k: v[0] for k, v in query.items()})
            return urlunparse(parsed._replace(query=new_query))

        # ── Dropbox → dl=1 ────────────────────────────────────────────────
        if "dropbox.com" in hostname:
            from urllib.parse import parse_qs, urlencode, urlunparse
            query = parse_qs(parsed.query, keep_blank_values=True)
            query["dl"] = ["1"]
            new_query = urlencode({k: v[0] for k, v in query.items()})
            return urlunparse(parsed._replace(query=new_query))

    except Exception:
        pass  # Fall through: return raw URL unchanged

    return url


def encode_sharing_url_to_graph_share_id(share_url: str) -> str:
    """
    Convert a raw sharing URL to Microsoft Graph sharing token format: u!<base64url>.

    Mirrors encodeSharingUrlToGraphShareId() in server.ts.
    """
    raw_bytes = share_url.strip().encode("utf-8")
    b64 = base64.b64encode(raw_bytes).decode("utf-8")
    # Make URL-safe and strip padding
    b64_url = b64.rstrip("=").replace("/", "_").replace("+", "-")
    return f"u!{b64_url}"
