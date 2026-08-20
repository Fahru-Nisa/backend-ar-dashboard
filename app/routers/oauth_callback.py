"""
Microsoft OAuth callback route — GET /auth/callback
Mirrors the oauthCallbackHandler in server.ts.
Serves an HTML page that reads the token from the URL fragment
and posts it back to the parent window via postMessage.
"""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["OAuth Callback"])

_CALLBACK_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Microsoft Authentication Callback</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: 100vh;
      background: linear-gradient(135deg, #f0f4f8 0%, #e8f0eb 100%);
      color: #1e2e21;
    }
    .card {
      background: #fff;
      padding: 40px 48px;
      border-radius: 20px;
      box-shadow: 0 12px 40px rgba(0,0,0,0.10);
      max-width: 420px;
      width: 90%;
      text-align: center;
    }
    .spinner {
      border: 3px solid #e2ece0;
      border-top: 3px solid #2d6a4f;
      border-radius: 50%;
      width: 42px;
      height: 42px;
      animation: spin 0.9s linear infinite;
      margin: 0 auto 20px;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
    h3 { font-size: 18px; font-weight: 600; margin-bottom: 10px; color: #1e2e21; }
    p  { font-size: 13px; color: #57705b; line-height: 1.6; }
  </style>
</head>
<body>
  <div class="card">
    <div class="spinner"></div>
    <h3>Otorisasi Microsoft Berhasil</h3>
    <p>Menyinkronkan kredensial akun Microsoft Anda ke Dashboard AR Telkom...</p>
  </div>
  <script>
    (function () {
      var hash = window.location.hash.substring(1);
      var params = new URLSearchParams(hash || window.location.search);

      var accessToken = params.get("access_token") || params.get("token");
      var idToken = params.get("id_token");
      var error = params.get("error");
      var errorDescription = params.get("error_description");

      if (window.opener) {
        if (accessToken) {
          window.opener.postMessage(
            { type: "MS_AUTH_SUCCESS", accessToken: accessToken, idToken: idToken },
            "*"
          );
        } else if (error) {
          window.opener.postMessage(
            { type: "MS_AUTH_ERROR", error: error, errorDescription: errorDescription },
            "*"
          );
        }
        setTimeout(function () { window.close(); }, 600);
      } else {
        window.location.href = "/";
      }
    })();
  </script>
</body>
</html>"""


@router.get("/auth/callback", response_class=HTMLResponse, summary="Microsoft OAuth popup callback")
async def oauth_callback():
    return HTMLResponse(content=_CALLBACK_HTML, status_code=200)


@router.get("/auth/callback/", response_class=HTMLResponse, include_in_schema=False)
async def oauth_callback_trailing():
    return HTMLResponse(content=_CALLBACK_HTML, status_code=200)
