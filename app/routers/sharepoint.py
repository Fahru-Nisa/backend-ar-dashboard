"""
SharePoint / Excel fetch router — POST /api/fetch-sharepoint
Mirrors the /api/fetch-sharepoint route in server.ts with two strategies:
  1. Microsoft Graph API /shares endpoint (for private files with token)
  2. Direct HTTP download (for public links)
"""
import logging
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, Request, File, UploadFile
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.rate_limiter import limiter, SHAREPOINT_LIMIT
from app.core.security import verify_token
from app.schemas.ar import SharePointFetchRequest
from app.utils.excel_parser import parse_workbook_rows
from app.utils.sharepoint_utils import (
    encode_sharing_url_to_graph_share_id,
    normalize_sharepoint_url,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["SharePoint"])
bearer_scheme = HTTPBearer(auto_error=False)

_PRIVATE_HOSTNAMES = ("sharepoint.com", "1drv.ms", "live.com", "onedrive.live.com")
_HTML_MARKERS = (
    "<!DOCTYPE html", "<html", "login.microsoftonline.com", "AADSTS", "Sign in to your account"
)


@router.post("/fetch-sharepoint", summary="Fetch & parse Excel from SharePoint / OneDrive / Google Sheets")
@limiter.limit(SHAREPOINT_LIMIT)
async def fetch_sharepoint(
    request: Request,
    body: SharePointFetchRequest,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    if not body.url or not isinstance(body.url, str):
        return JSONResponse(
            status_code=400,
            content={"success": False, "message": "URL SharePoint / Excel harus diisi."},
        )

    clean_url = body.url.strip()
    if clean_url.lower() in ("demo", "mock", "test", ""):
        from app.utils.mock_data import MOCK_OPEN_ITEMS
        return {
            "success": True,
            "message": "Berhasil memuat data Open Item AR (Mode Demo Backend Python)!",
            "count": len(MOCK_OPEN_ITEMS),
            "auth_method": "demo_backend",
            "items": MOCK_OPEN_ITEMS,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    ms_token = body.token  # Optional Microsoft Bearer token from request body
    buffer: bytes | None = None
    used_auth_method = "none"

    logger.info(f"[SharePoint Fetch] Processing URL: {clean_url}, HasToken: {bool(ms_token)}")

    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:

        # ──────────────────────────────────────────────────────────────────
        # STRATEGY 1: Microsoft Graph API /shares endpoint
        # For private SharePoint / OneDrive files with a MS Bearer token
        # ──────────────────────────────────────────────────────────────────
        is_ms_url = any(h in clean_url for h in _PRIVATE_HOSTNAMES)
        if ms_token and is_ms_url:
            try:
                share_id = encode_sharing_url_to_graph_share_id(clean_url)
                graph_content_url = f"https://graph.microsoft.com/v1.0/shares/{share_id}/driveItem/content"
                logger.info(f"[SharePoint Graph] Querying MS Graph Content: {graph_content_url}")

                graph_response = await client.get(
                    graph_content_url,
                    headers={"Authorization": f"Bearer {ms_token}", "Accept": "*/*"},
                )

                if graph_response.is_success:
                    buffer = graph_response.content
                    used_auth_method = "ms_graph_shares"
                    logger.info(f"[SharePoint Graph] Successfully fetched {len(buffer)} bytes!")
                else:
                    logger.warning(f"[SharePoint Graph] Graph returned {graph_response.status_code}")
                    # Fallback: query driveItem metadata for @microsoft.graph.downloadUrl
                    graph_item_url = f"https://graph.microsoft.com/v1.0/shares/{share_id}/driveItem"
                    item_res = await client.get(
                        graph_item_url,
                        headers={"Authorization": f"Bearer {ms_token}"},
                    )
                    if item_res.is_success:
                        item_data = item_res.json()
                        direct_url = item_data.get("@microsoft.graph.downloadUrl")
                        if direct_url:
                            direct_res = await client.get(direct_url)
                            if direct_res.is_success:
                                buffer = direct_res.content
                                used_auth_method = "ms_graph_download_url"

            except Exception as graph_err:
                logger.warning(f"[SharePoint Graph Error]: {graph_err}")

        # ──────────────────────────────────────────────────────────────────
        # STRATEGY 2: Direct HTTP request with optional Bearer token
        # ──────────────────────────────────────────────────────────────────
        if buffer is None:
            download_url = normalize_sharepoint_url(clean_url)
            headers: dict = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                "Accept": (
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, "
                    "application/vnd.ms-excel, text/csv, */*"
                ),
            }
            if ms_token:
                headers["Authorization"] = f"Bearer {ms_token}"

            direct_response = await client.get(download_url, headers=headers)

            if direct_response.is_success:
                candidate = direct_response.content
                # Detect if Microsoft intercepted with an HTML login page
                text_preview = candidate[:400].decode("utf-8", errors="ignore")
                is_html_login = any(marker in text_preview for marker in _HTML_MARKERS)

                if not is_html_login:
                    buffer = candidate
                    used_auth_method = "direct_authenticated" if ms_token else "direct_public"
                else:
                    logger.warning("[SharePoint Fetch] Direct request intercepted by Microsoft Login HTML.")
            elif direct_response.status_code in (401, 403):
                return JSONResponse(
                    status_code=403,
                    content={
                        "success": False,
                        "isPrivateRequiresAuth": True,
                        "message": (
                            "Link SharePoint ini bersifat Privat. "
                            "Silakan login atau hubungkan Akun Microsoft Anda "
                            "yang memiliki hak akses ke file ini."
                        ),
                    },
                )

    # ── No buffer retrieved ────────────────────────────────────────────────
    if buffer is None:
        return JSONResponse(
            status_code=401,
            content={
                "success": False,
                "isPrivateRequiresAuth": True,
                "message": (
                    "Dokumen SharePoint ini bersifat Privat / Terproteksi Organisasi. "
                    "Silakan hubungkan Akun Microsoft / Telkom Anda yang memiliki "
                    "izin akses pada file tersebut."
                ),
            },
        )

    # ── Parse Excel ────────────────────────────────────────────────────────
    try:
        items = parse_workbook_rows(buffer)
    except Exception as parse_err:
        logger.error(f"[Excel Parse Error]: {parse_err}")
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "message": f"Gagal memproses file Excel: {str(parse_err)}",
            },
        )

    if not items:
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "message": (
                    "File Excel berhasil diunduh namun tidak ditemukan "
                    "baris data yang sesuai format Open Item AR."
                ),
            },
        )

    return {
        "success": True,
        "message": f"Berhasil memuat {len(items)} data Open Item AR real-time secara privat dan terotentikasi!",
        "count": len(items),
        "auth_method": used_auth_method,
        "items": items,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/upload-excel", summary="Upload and parse local Excel file using Python backend")
async def upload_excel(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        items = parse_workbook_rows(contents)
        return {
            "success": True,
            "message": f"Berhasil memproses {len(items)} baris data dari file {file.filename} di backend Python!",
            "count": len(items),
            "items": items,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as err:
        logger.error(f"[Excel Upload Parse Error]: {err}")
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "message": f"Gagal memproses file Excel di backend: {str(err)}",
            },
        )

