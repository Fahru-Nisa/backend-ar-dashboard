# AR-Dashboard — Python FastAPI Backend

Backend REST API service untuk **Telkom AR Enterprise Dashboard**, dibangun dengan **Python FastAPI**. Backend ini adalah pengganti dari `server.ts` (Express.js) dengan fitur dan API contract yang sama persis.

---

## 🚀 Fitur

- ✅ **JWT Authentication** — Login, Register, Google OAuth, Quick-Tester
- ✅ **Microsoft Azure SSO** — OAuth URL generation & token verification via Graph API
- ✅ **SharePoint / OneDrive Integration** — Fetch & parse Excel files secara real-time
- ✅ **Rate Limiting** — Proteksi brute-force dengan SlowAPI
- ✅ **CORS** — Dikonfigurasi untuk frontend Vite dev server & production
- ✅ **Pydantic Models** — Full type safety dengan schema validation
- ✅ **Async** — Fully async dengan httpx & uvicorn

---

## 📋 Requirements

- Python 3.10+
- pip

---

## ⚡ Instalasi & Menjalankan Server

### 1. Clone / buka folder ini

```bash
cd BACKEND-PYTHON
```

### 2. Buat virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Setup environment variables

```bash
# Salin file contoh
copy .env.example .env

# Edit .env dan isi JWT_SECRET dengan string acak yang aman
```

### 5. Jalankan server

```bash
# Mode development (auto-reload)
uvicorn main:app --reload --host 127.0.0.1 --port 8000

# Atau langsung via Python
python main.py
```

Server akan berjalan di: **http://127.0.0.1:8000**

---

## 📖 API Documentation

Setelah server berjalan, akses dokumentasi interaktif:

- **Swagger UI**: http://127.0.0.1:8000/docs
- **ReDoc**: http://127.0.0.1:8000/redoc

---

## 🔌 Endpoints

| Method | Path | Auth | Deskripsi |
|--------|------|------|-----------|
| GET | `/api/health` | — | Health check service |
| POST | `/api/auth/login` | — | Login email + password → JWT |
| POST | `/api/auth/register` | — | Registrasi user baru → JWT |
| POST | `/api/auth/google` | — | Google OAuth → JWT |
| POST | `/api/auth/quick-tester` | — | Login cepat demo |
| GET | `/api/auth/me` | JWT | Verifikasi sesi aktif |
| PUT | `/api/auth/profile` | — | Update profil → JWT baru |
| GET | `/api/auth/testers` | — | Daftar semua tester user |
| GET | `/api/auth/microsoft/url` | — | Dapatkan URL OAuth Microsoft |
| POST | `/api/auth/microsoft/verify` | — | Verifikasi token MS via Graph |
| POST | `/api/fetch-sharepoint` | Optional JWT | Fetch & parse Excel dari SharePoint/OneDrive |
| GET | `/auth/callback` | — | Microsoft OAuth popup callback |

---

## 🔧 Struktur Project

```
BACKEND-PYTHON/
├── main.py                   # FastAPI app entry point
├── requirements.txt          # Python dependencies
├── .env.example              # Contoh environment variables
├── .env                      # Local config (jangan di-commit!)
├── README.md                 # Dokumentasi ini
│
└── app/
    ├── config.py             # Settings dari .env
    ├── database.py           # In-memory user store
    ├── models/               # Pydantic data models
    ├── schemas/              # Request/Response schemas
    ├── core/                 # Security (JWT, bcrypt) & rate limiting
    ├── routers/              # API route handlers
    └── utils/                # Helper utilities
```

---

## 🔐 Default Test Credentials

| Email | Password |
|-------|----------|
| `makalalagfajrikun@gmail.com` | `TelkomAR2026!` |

> Atau gunakan endpoint `/api/auth/quick-tester` untuk login instan tanpa password.

---

## 🌐 Menghubungkan ke Frontend

Di file `.env` frontend AR-Dashboard, ubah API base URL:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Pastikan `CORS_ORIGINS` di `.env` backend mencakup origin frontend Anda.
