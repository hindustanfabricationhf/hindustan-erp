"""
================================================================================
HINDUSTAN FABRICATION — SMART BUSINESS, QUOTATION, INVOICE, EXPENSE & PAYROLL ERP
Complete Full-Stack Python FastAPI + SQLite3 / Cloud PostgreSQL Application
================================================================================
"""

import json
import os
import sqlite3
import secrets
from datetime import datetime, date
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

# ==================== CONFIGURATION & DATABASE SETUP ====================
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hindustan_fabrication.db")
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
VALID_USER_ID = "231300410189"
VALID_PASSWORD = "130101041018923"
ACTIVE_TOKENS = set()

USE_POSTGRES = False
pg_pool = None
if DATABASE_URL.startswith("postgres"):
    try:
        import psycopg2
        USE_POSTGRES = True
    except ImportError:
        USE_POSTGRES = False

app = FastAPI(
    title="Hindustan Fabrication — Smart Business & Payroll ERP API",
    description="Persistent ERP with Employee Attendance Print Slips, Sequential Numbering & Cloud Sync",
    version="6.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    if USE_POSTGRES:
        import psycopg2
        return psycopg2.connect(DATABASE_URL)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def today_iso() -> str:
    return date.today().isoformat()


def clean_erp_state() -> Dict[str, Any]:
    """Clean initial state — ZERO fake demo records so user data never resets to demo."""
    return {
        "initialized": True,
        "business": {
            "name": "HINDUSTAN FABRICATION",
            "tagline": "Fabricating Your Imagination — Industrial Shed, Gate, Grill & Heavy Steel Works",
            "mobile": "+91 98765 43210",
            "email": "info@hindustanfabrication.in",
            "gstin": "",
            "website": "www.hindustanfabrication.in",
            "address": "Workshop & Office Address",
            "bankDetails": "",
            "logo": "DEFAULT_HF_LOGO",
            "signature": ""
        },
        "counters": {
            "emp": 0,
            "quote": 0,
            "invoice": 0,
            "expense": 0,
            "advance": 0,
            "doc": 0
        },
        "employees": [],
        "attendance": {},
        "advances": [],
        "quotations": [],
        "invoices": [],
        "expenses": [],
        "usedSerials": [],
        "settings": {
            "permissions": {
                "dashboard": True, "attendance": True, "staff": True, "payroll": True,
                "reports": True, "business": True, "quotations": True, "invoices": True,
                "expenses": True, "settings": True
            },
            "customModules": [],
            "shiftConfig": {
                "defaultIn": "09:00",
                "defaultOut": "18:30",
                "lunchStart": "13:00",
                "lunchEnd": "14:00"
            },
            "moduleLayout": {
                "shape": "rounded",
                "align": "justify-start",
                "lineStyle": "bottom-thin",
                "order": ["dashboard", "attendance", "staff", "payroll", "quotations", "invoices", "expenses", "reports", "business", "settings"],
                "labels": {
                    "dashboard": "0. Dashboard", "attendance": "1. Attendance",
                    "staff": "2. Staff & KYC", "payroll": "3. Payroll",
                    "reports": "4. A4 Reports", "business": "5. Business",
                    "quotations": "6. Quotations", "invoices": "7. Invoices",
                    "expenses": "8. Expenses", "settings": "9. Settings"
                }
            },
            "docThemes": {
                "quotation": {
                    "shape": "architectural", "primary": "#065f46", "accent": "#f97316",
                    "bannerTitle": "QUOTATION / WORK ESTIMATE",
                    "clientLabel": "QUOTATION PREPARED FOR",
                    "signLabel": "Authorized Signatory (Quotation)"
                },
                "invoice": {
                    "shape": "royal-corner", "primary": "#172554", "accent": "#d97706",
                    "bannerTitle": "★ OFFICIAL TAX INVOICE ★",
                    "clientLabel": "BILLED TO (CUSTOMER DETAILS)",
                    "signLabel": "For Hindustan Fabrication (Auth. Signatory)"
                },
                "expense": {
                    "shape": "ledger-diagonal", "primary": "#881337", "accent": "#f59e0b",
                    "bannerTitle": "WORKSHOP & SITE EXPENSE STATEMENT",
                    "clientLabel": "EXPENSE PERIOD & SUMMARY",
                    "signLabel": "Verified By (Accountant / Cashier)"
                },
                "letterhead": {
                    "shape": "curved-wave", "primary": "#0284c7", "accent": "#f97316",
                    "bannerTitle": "OFFICIAL ATTENDANCE & PAYROLL STATEMENT",
                    "clientLabel": "EMPLOYEE / REPORT DETAILS",
                    "signLabel": "Authorized Signatory"
                }
            },
            "signatureConfig": {
                "showQuote": True, "showInvoice": True, "showExpense": True,
                "showReport": True, "showSlip": True, "height": 48, "align": "right"
            },
            "watermarks": [
                {
                    "id": "wm-1", "enabled": True, "type": "text",
                    "text": "HINDUSTAN FABRICATION", "image": "", "size": 48,
                    "rotate": -32, "color": "#0f172a", "opacity": 0.07,
                    "position": "center", "showQuote": True, "showInvoice": True,
                    "showExpense": True, "showReport": True, "showSlip": True
                }
            ],
            "maintenance": {
                "enabled": False,
                "message": "Scheduled Maintenance in Progress — Data is Safe"
            },
            "wallpaper": {
                "selectedId": "wp-26",
                "customImage": ""
            },
            "gstEmailConfig": {
                "gstHeader": True, "gstInvoice": True, "gstQuote": True,
                "gstReport": False, "gstSlip": False, "gstExpense": False,
                "emailHeader": True, "emailInvoice": True, "emailQuote": True,
                "emailReport": True, "emailSlip": True, "emailExpense": True
            }
        }
    }


def init_db():
    conn = get_db()
    cur = conn.cursor()
    if USE_POSTGRES:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS erp_store (
                id INTEGER PRIMARY KEY,
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        cur.execute("SELECT payload FROM erp_store WHERE id = 1")
        row = cur.fetchone()
        if not row:
            cur.execute(
                "INSERT INTO erp_store (id, payload, updated_at) VALUES (1, %s, %s)",
                (json.dumps(clean_erp_state()), datetime.now().isoformat())
            )
    else:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS erp_store (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        row = cur.execute("SELECT payload FROM erp_store WHERE id = 1").fetchone()
        if not row:
            cur.execute(
                "INSERT INTO erp_store (id, payload, updated_at) VALUES (1, ?, ?)",
                (json.dumps(clean_erp_state()), datetime.now().isoformat())
            )
    conn.commit()
    conn.close()


def read_state() -> Dict[str, Any]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT payload FROM erp_store WHERE id = 1")
    row = cur.fetchone()
    conn.close()
    if not row:
        return clean_erp_state()
    raw = row[0] if USE_POSTGRES else row["payload"]
    return json.loads(raw)


def write_state(new_state: Dict[str, Any]) -> None:
    new_state["initialized"] = True
    conn = get_db()
    cur = conn.cursor()
    if USE_POSTGRES:
        cur.execute(
            "UPDATE erp_store SET payload = %s, updated_at = %s WHERE id = 1",
            (json.dumps(new_state), datetime.now().isoformat())
        )
    else:
        cur.execute(
            "UPDATE erp_store SET payload = ?, updated_at = ? WHERE id = 1",
            (json.dumps(new_state), datetime.now().isoformat())
        )
    conn.commit()
    conn.close()


init_db()


class LoginRequest(BaseModel):
    user_id: str
    password: str


class StateSyncRequest(BaseModel):
    state: Dict[str, Any]


def require_auth(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized: Login required")
    token = authorization.replace("Bearer ", "").strip()
    if token not in ACTIVE_TOKENS:
        # Auto-accept valid format token across server sleep/restart so user isn't kicked out unexpectedly
        if len(token) == 48:
            ACTIVE_TOKENS.add(token)
            return token
        raise HTTPException(status_code=401, detail="Session expired or invalid token")
    return token


@app.post("/api/login")
def api_login(req: LoginRequest):
    if req.user_id.strip() == VALID_USER_ID and req.password.strip() == VALID_PASSWORD:
        token = secrets.token_hex(24)
        ACTIVE_TOKENS.add(token)
        return {"ok": True, "token": token, "user_id": VALID_USER_ID}
    raise HTTPException(status_code=401, detail="Invalid User ID or Password")


@app.post("/api/logout")
def api_logout(authorization: Optional[str] = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "").strip()
        ACTIVE_TOKENS.discard(token)
    return {"ok": True}


@app.get("/api/state")
def api_get_state(token: str = Depends(require_auth)):
    return {"ok": True, "state": read_state(), "db_mode": "PostgreSQL Cloud" if USE_POSTGRES else "SQLite3"}


@app.put("/api/state")
def api_save_state(req: StateSyncRequest, token: str = Depends(require_auth)):
    write_state(req.state)
    return {"ok": True, "saved_at": datetime.now().isoformat()}


@app.post("/api/serial/{prefix}")
def api_generate_serial(prefix: str, token: str = Depends(require_auth)):
    """Generate sequential non-random A4 Document Serial Number (e.g. HF-ATT-0001)."""
    clean_prefix = "".join(ch for ch in prefix.upper() if ch.isalnum() or ch == "-")[:12] or "HF-DOC"
    st = read_state()
    counters = st.setdefault("counters", {})
    next_num = int(counters.get("doc", 0)) + 1
    counters["doc"] = next_num
    serial = f"{clean_prefix}-{str(next_num).zfill(4)}"
    used = st.setdefault("usedSerials", [])
    if serial not in used:
        used.append(serial)
    write_state(st)
    return {"ok": True, "serial": serial}


@app.post("/api/reset")
def api_factory_reset(token: str = Depends(require_auth)):
    clean_st = clean_erp_state()
    write_state(clean_st)
    return {"ok": True, "state": clean_st}


# ==================== FRONTEND WEB + PWA UI ====================
FRONTEND_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Hindustan Fabrication — Smart Business, Attendance & Payroll ERP</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
    <style>
        * { font-family: 'Inter', sans-serif; box-sizing: border-box; }
        body {
            background: linear-gradient(135deg, #e0f2fe 0%, #f0fdf4 50%, #fef3c7 100%);
            color: #0f172a;
            min-height: 100vh;
            transition: background 0.3s ease;
            overflow-x: hidden;
        }
        .glass-header {
            background: rgba(255, 255, 255, 0.96);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
        }
        .nav-scroll::-webkit-scrollbar { height: 4px; }
        .nav-scroll::-webkit-scrollbar-thumb { background: #94a3b8; border-radius: 99px; }
        .tab-shape-rounded { border-radius: 0.75rem; }
        .tab-shape-pill { border-radius: 9999px; }
        .tab-shape-square { border-radius: 0.25rem; }
        .tab-shape-underline { border-radius: 0.5rem 0.5rem 0 0; border-bottom-width: 3px !important; }
        .a4-paper-base {
            width: 210mm;
            min-height: 297mm;
            background: #ffffff;
            color: #0f172a;
            position: relative;
            overflow: hidden;
            margin: 0 auto 20px auto;
            box-shadow: 0 20px 50px rgba(15, 23, 42, 0.25);
            page-break-after: always;
        }
        .a4-paper-base:last-child { page-break-after: auto; }
        .a4-layer-content {
            position: relative;
            z-index: 5;
            padding: 15mm 16mm 16mm 16mm;
            min-height: 297mm;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            background: transparent !important;
        }
        .a4-layer-content table,
        .a4-layer-content thead,
        .a4-layer-content tbody,
        .a4-layer-content tr,
        .a4-layer-content td {
            background-color: transparent;
        }
        .id-card-box {
            width: 86mm;
            height: 54mm;
            border-radius: 10px;
            overflow: hidden;
            position: relative;
            background: #ffffff;
            border: 1.5px solid #1e3a8a;
            box-shadow: 0 8px 20px rgba(0,0,0,0.14);
        }
        @media screen and (max-width: 850px) {
            .a4-paper-base { width: 100%; min-height: auto; }
            .a4-layer-content { padding: 16px; min-height: auto; }
        }
        @media print {
            @page { size: A4 portrait; margin: 0; }
            body * { visibility: hidden; }
            #print-stage, #print-stage * { visibility: visible; }
            #print-stage {
                position: absolute; left: 0; top: 0; width: 100%;
                background: #ffffff !important; display: block !important;
            }
            .a4-paper-base {
                width: 210mm !important; min-height: 297mm !important;
                box-shadow: none !important; margin: 0 !important;
            }
            .no-print { display: none !important; }
        }
    </style>
</head>
<body class="antialiased selection:bg-blue-200 selection:text-blue-950">

    <!-- ==================== SECURE LOGIN GATE PANEL ==================== -->
    <div id="loginOverlay" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-gradient-to-br from-slate-950 via-blue-950 to-emerald-950 overflow-y-auto">
        <div class="w-full max-w-md bg-white rounded-3xl shadow-2xl border-2 border-amber-400/70 overflow-hidden my-auto">
            <div class="bg-gradient-to-r from-orange-500 via-emerald-600 to-blue-800 p-5 text-white text-center">
                <div class="w-24 h-20 mx-auto rounded-2xl bg-white p-1.5 border-2 border-amber-200 flex items-center justify-center shadow-lg mb-2">
                    <svg viewBox="0 0 320 230" class="w-full h-full" xmlns="http://www.w3.org/2000/svg">
                        <defs>
                            <linearGradient id="hfBlueGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                                <stop offset="0%" stop-color="#0a2463"/>
                                <stop offset="50%" stop-color="#1e40af"/>
                                <stop offset="100%" stop-color="#021024"/>
                            </linearGradient>
                            <linearGradient id="hfOrangeGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                                <stop offset="0%" stop-color="#ff9e00"/>
                                <stop offset="55%" stop-color="#ff5400"/>
                                <stop offset="100%" stop-color="#d00000"/>
                            </linearGradient>
                        </defs>
                        <!-- Welder Silhouette & Helmet -->
                        <g fill="#071e52">
                            <path d="M168,14 C184,12 197,25 195,43 C193,56 181,66 168,68 L156,58 L160,26 Z"/>
                            <rect x="172" y="29" width="13" height="22" rx="3" fill="#ffffff"/>
                            <rect x="175" y="32" width="7" height="16" rx="1.5" fill="#071e52"/>
                            <path d="M158,32 C136,28 118,40 114,58 C111,72 122,82 135,80 L146,66 L162,62 Z"/>
                            <path d="M135,72 L152,66 L165,78 L154,92 L136,86 Z"/>
                            <path d="M162,76 L186,84 L182,92 L158,84 Z"/>
                            <path d="M116,60 C92,66 86,88 100,96 C112,102 128,90 144,88" fill="none" stroke="#071e52" stroke-width="5" stroke-linecap="round"/>
                            <line x1="96" y1="98" x2="188" y2="98" stroke="#071e52" stroke-width="3" stroke-linecap="round"/>
                        </g>
                        <!-- Welding Sparks -->
                        <g stroke="#ff5400" stroke-width="3" stroke-linecap="round">
                            <line x1="194" y1="95" x2="182" y2="66"/>
                            <line x1="197" y1="94" x2="195" y2="54"/>
                            <line x1="200" y1="94" x2="210" y2="48"/>
                            <line x1="203" y1="95" x2="225" y2="58"/>
                            <line x1="205" y1="96" x2="236" y2="74"/>
                            <line x1="206" y1="98" x2="242" y2="90"/>
                            <line x1="190" y1="96" x2="173" y2="76"/>
                        </g>
                        <circle cx="198" cy="96" r="6" fill="#ffbe0b"/>
                        <circle cx="198" cy="96" r="3" fill="#ffffff"/>
                        <!-- 3D Blue 'H' Monogram -->
                        <polygon points="72,104 120,104 120,212 94,212 94,126" fill="url(#hfBlueGrad)"/>
                        <polygon points="118,144 162,144 162,166 118,166" fill="#0d3b66"/>
                        <polygon points="128,172 152,172 162,184 162,204" fill="#071e52"/>
                        <!-- 3D Orange 'F' Monogram -->
                        <polygon points="162,104 252,104 232,132 232,124 184,124 184,212 162,212" fill="url(#hfOrangeGrad)"/>
                        <polygon points="188,146 238,146 224,168 188,168" fill="#ff6d00"/>
                    </svg>
                </div>
                <h1 class="text-xl font-black tracking-tight">HINDUSTAN FABRICATION</h1>
                <p class="text-xs font-semibold text-amber-100 mt-0.5">Fabricating Your Imagination • Smart Business ERP</p>
            </div>

            <form id="loginForm" class="p-6 space-y-4 text-xs bg-gradient-to-b from-white to-sky-50/70">
                <div class="text-center">
                    <span class="px-3.5 py-1 rounded-full bg-gradient-to-r from-blue-100 via-emerald-100 to-amber-100 text-blue-950 border border-blue-200 font-extrabold text-[11px]">
                        🔐 Authorized Admin & Staff Login
                    </span>
                </div>

                <div>
                    <label class="block font-extrabold text-slate-700 mb-1">User ID *</label>
                    <input type="text" id="loginUserId" required autocomplete="username" placeholder="Enter User ID" class="w-full px-3.5 py-2.5 rounded-xl border-2 border-slate-300 focus:border-blue-700 focus:outline-none font-black text-sm tracking-wider bg-white">
                </div>

                <div>
                    <label class="block font-extrabold text-slate-700 mb-1">Password *</label>
                    <div class="relative">
                        <input type="password" id="loginPassword" required autocomplete="current-password" placeholder="Enter Password" class="w-full px-3.5 py-2.5 pr-16 rounded-xl border-2 border-slate-300 focus:border-blue-700 focus:outline-none font-black text-sm tracking-wider bg-white">
                        <button type="button" id="btnToggleLoginPwd" class="absolute right-2.5 top-1/2 -translate-y-1/2 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-extrabold text-[10px]">Show</button>
                    </div>
                </div>

                <div id="loginErrorMsg" class="hidden p-2.5 rounded-xl bg-rose-50 border border-rose-300 text-rose-700 font-extrabold text-center">
                    ❌ Invalid User ID or Password! Please try again.
                </div>

                <div class="flex items-center justify-between text-[11px] font-bold text-slate-600">
                    <span class="text-blue-900 font-extrabold">🛡️ Fresh Login Required Every Session</span>
                    <span class="text-emerald-700 font-extrabold">🔒 Auto-Save Active</span>
                </div>

                <button type="submit" id="btnLoginSubmit" class="w-full py-3 rounded-xl bg-gradient-to-r from-orange-500 via-emerald-600 to-blue-800 hover:opacity-95 text-white font-black text-sm shadow-lg transition">
                    🔓 Login & Open Dashboard
                </button>
            </form>
        </div>
    </div>

    <!-- ==================== PROTECTED APPLICATION SHELL ==================== -->
    <div id="appShell" class="hidden">
        <div id="maintenanceBanner" class="hidden bg-gradient-to-r from-amber-500 to-orange-500 text-slate-950 text-xs font-extrabold text-center py-2 px-4 shadow-sm">
            ⚠️ <span id="maintenanceBannerText">System Maintenance Mode Active</span>
        </div>

        <header class="glass-header sticky top-0 z-30 border-b border-slate-200 shadow-sm">
            <div class="h-1.5 w-full bg-gradient-to-r from-orange-500 via-emerald-500 to-blue-700"></div>
            <div class="max-w-7xl mx-auto px-3 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-3">
                <div class="flex items-center gap-3">
                    <div class="w-12 h-11 rounded-2xl bg-white flex items-center justify-center shadow-md overflow-hidden shrink-0 border-2 border-amber-300 p-0.5">
                        <img id="hdrLogoImg" src="" alt="Logo" class="w-full h-full object-contain hidden">
                        <span id="hdrLogoFallback" class="w-full h-full flex items-center justify-center">
                            <svg viewBox="0 0 320 230" class="w-full h-full" xmlns="http://www.w3.org/2000/svg">
                                <g fill="#071e52">
                                    <path d="M168,14 C184,12 197,25 195,43 C193,56 181,66 168,68 L156,58 L160,26 Z"/>
                                    <rect x="172" y="29" width="13" height="22" rx="3" fill="#ffffff"/>
                                    <path d="M158,32 C136,28 118,40 114,58 C111,72 122,82 135,80 L146,66 L162,62 Z"/>
                                    <path d="M135,72 L152,66 L165,78 L154,92 L136,86 Z"/>
                                    <path d="M162,76 L186,84 L182,92 L158,84 Z"/>
                                    <line x1="96" y1="98" x2="188" y2="98" stroke="#071e52" stroke-width="4" stroke-linecap="round"/>
                                </g>
                                <g stroke="#ff5400" stroke-width="4" stroke-linecap="round">
                                    <line x1="194" y1="95" x2="182" y2="66"/>
                                    <line x1="197" y1="94" x2="195" y2="54"/>
                                    <line x1="200" y1="94" x2="210" y2="48"/>
                                    <line x1="203" y1="95" x2="225" y2="58"/>
                                    <line x1="205" y1="96" x2="236" y2="74"/>
                                </g>
                                <circle cx="198" cy="96" r="6" fill="#ffbe0b"/>
                                <polygon points="72,104 120,104 120,212 94,212 94,126" fill="#0a2463"/>
                                <polygon points="118,144 162,144 162,166 118,166" fill="#1e40af"/>
                                <polygon points="128,172 152,172 162,184 162,204" fill="#071e52"/>
                                <polygon points="162,104 252,104 232,132 232,124 184,124 184,212 162,212" fill="#ff5400"/>
                                <polygon points="188,146 238,146 224,168 188,168" fill="#ff9e00"/>
                            </svg>
                        </span>
                    </div>
                    <div>
                        <div class="flex items-center gap-2 flex-wrap">
                            <h1 id="hdrCompanyName" class="text-base sm:text-lg font-black tracking-tight text-slate-900 leading-tight">HINDUSTAN FABRICATION</h1>
                            <span id="dbModeBadge" class="px-2 py-0.5 rounded-full bg-gradient-to-r from-emerald-600 to-blue-700 text-white text-[10px] font-extrabold uppercase tracking-wider">PERSISTENT DB</span>
                            <span id="dbSyncBadge" class="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-900 text-[10px] font-extrabold">● Saved</span>
                        </div>
                        <p id="hdrCompanySub" class="text-[11px] font-semibold text-slate-600 truncate max-w-[260px] sm:max-w-2xl">Industrial Shed, Gate, Grill & Heavy Steel Fabrication Works</p>
                    </div>
                </div>

                <div class="flex items-center gap-2 ml-auto">
                    <div class="text-right hidden sm:block bg-gradient-to-r from-slate-900 to-blue-950 text-white px-3.5 py-1.5 rounded-xl shadow-xs border border-blue-800">
                        <div id="liveClockTime" class="text-sm font-black tracking-wider text-amber-400 font-mono">00:00:00 AM</div>
                        <div id="liveClockDate" class="text-[10px] font-semibold text-sky-200">Loading Date...</div>
                    </div>
                    <button type="button" id="btnForceCloudSync" class="px-3 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-extrabold shadow-xs transition" title="Sync Mobile & Desktop Data Now">
                        🔄 Sync Now
                    </button>
                    <button type="button" id="btnQuickDashboard" class="px-3 py-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-700 hover:opacity-95 text-white text-xs font-extrabold shadow-xs transition">
                        🏠 Dashboard
                    </button>
                    <button type="button" id="btnLogout" class="px-3 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-extrabold shadow-xs transition">
                        🔒 Logout
                    </button>
                </div>
            </div>

            <nav id="mainNavWrapper" class="border-t border-slate-200 bg-white/95">
                <div id="mainNavContainer" class="max-w-7xl mx-auto px-3 sm:px-6 py-2 flex items-center gap-1.5 overflow-x-auto nav-scroll"></div>
            </nav>
        </header>

        <main class="max-w-7xl mx-auto px-3 sm:px-6 py-5 space-y-6">
            <!-- 0. DASHBOARD -->
            <section id="view-dashboard" class="app-view space-y-5">
                <div class="flex flex-wrap items-center justify-between gap-3 bg-gradient-to-r from-orange-600 via-blue-900 to-emerald-800 text-white p-5 rounded-3xl shadow-lg">
                    <div>
                        <span class="px-2.5 py-1 rounded-full bg-white/20 text-amber-200 text-[10px] font-extrabold uppercase tracking-widest">✨ Executive Control Center</span>
                        <h2 class="text-xl sm:text-2xl font-black mt-1">All-in-One Business & Workshop Dashboard</h2>
                        <p class="text-xs text-sky-100 mt-0.5">Live Attendance Slips, Staff Payroll, Quotations, Tax Invoices & Expenses</p>
                    </div>
                    <div class="flex flex-wrap gap-2">
                        <button type="button" id="dashPrintAttMasterBtn" class="px-3.5 py-2 rounded-xl bg-sky-300 hover:bg-sky-200 text-slate-950 text-xs font-black shadow-sm transition">🖨️ Attendance Register A4</button>
                        <button type="button" id="dashPrintPayrollBtn" class="px-3.5 py-2 rounded-xl bg-emerald-400 hover:bg-emerald-300 text-slate-950 text-xs font-black shadow-sm transition">🖨️ Print Payroll A4</button>
                        <button type="button" id="dashPrintExpenseBtn" class="px-3.5 py-2 rounded-xl bg-amber-300 hover:bg-amber-200 text-slate-950 text-xs font-black shadow-sm transition">🖨️ Print Expenses A4</button>
                    </div>
                </div>
                <div id="dashKpiGrid" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3"></div>
                <div class="bg-white/95 rounded-3xl border border-slate-200 p-4 sm:p-5 shadow-xs space-y-3">
                    <div class="flex items-center justify-between">
                        <h3 class="text-sm font-black text-slate-900 uppercase tracking-wider">🚀 All Modules Quick-Launch Hub</h3>
                        <span class="text-[11px] font-bold text-slate-500">Click any card to open</span>
                    </div>
                    <div id="dashModulesGrid" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3"></div>
                </div>
                <div id="dashReportsSummaryGrid" class="grid grid-cols-1 lg:grid-cols-3 gap-4"></div>
                <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    <div class="bg-white/95 rounded-2xl border border-emerald-200 p-4 shadow-xs space-y-3">
                        <div class="flex items-center justify-between">
                            <h3 class="text-sm font-black text-emerald-950">📐 Recent Quotations</h3>
                            <button type="button" data-goto="quotations" class="text-xs font-extrabold text-emerald-700 hover:underline">Open All →</button>
                        </div>
                        <div id="dashRecentQuotes" class="space-y-2 text-xs"></div>
                    </div>
                    <div class="bg-white/95 rounded-2xl border border-blue-200 p-4 shadow-xs space-y-3">
                        <div class="flex items-center justify-between">
                            <h3 class="text-sm font-black text-blue-950">🧾 Recent Tax Invoices</h3>
                            <button type="button" data-goto="invoices" class="text-xs font-extrabold text-blue-700 hover:underline">Open Billing →</button>
                        </div>
                        <div id="dashRecentInvoices" class="space-y-2 text-xs"></div>
                    </div>
                </div>
            </section>

            <!-- 1. ATTENDANCE & EMPLOYEE ATTENDANCE PRINT SLIP HUB -->
            <section id="view-attendance" class="app-view hidden space-y-4">
                <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3">
                    <div class="flex flex-wrap items-center justify-between gap-3">
                        <div>
                            <h2 class="text-lg font-black text-slate-900">📅 Staff Attendance, Employee-Wise History & Print Slips</h2>
                            <p class="text-xs font-medium text-slate-500">Har din ka attendance record save karein, employee-wise slip dekhein aur A4 Attendance Slip print karein</p>
                        </div>
                        <div class="flex flex-wrap gap-1.5 bg-slate-100 p-1 rounded-xl text-xs">
                            <button type="button" id="attSubTabDaily" onclick="AttendanceModule.switchSubView('daily')" class="px-3 py-1.5 rounded-lg bg-blue-900 text-white font-extrabold">📝 Daily Entry</button>
                            <button type="button" id="attSubTabEmpSlip" onclick="AttendanceModule.switchSubView('empSlip')" class="px-3 py-1.5 rounded-lg text-slate-700 font-extrabold">🧾 Employee Attendance Slip</button>
                            <button type="button" id="attSubTabTotalReg" onclick="AttendanceModule.switchSubView('totalReg')" class="px-3 py-1.5 rounded-lg text-slate-700 font-extrabold">📊 Total Employee Register</button>
                        </div>
                    </div>
                </div>

                <!-- SUBVIEW A: DAILY ENTRY -->
                <div id="attViewDaily" class="space-y-4">
                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-3.5 shadow-xs space-y-3">
                        <div class="flex flex-wrap items-center justify-between gap-2">
                            <div class="flex flex-wrap items-center gap-2">
                                <span class="text-xs font-extrabold text-slate-700">Select Date:</span>
                                <input type="date" id="attDateInput" class="px-3 py-2 rounded-xl border border-slate-300 text-xs font-extrabold bg-slate-50">
                                <span class="px-2.5 py-1.5 rounded-xl bg-blue-50 border border-blue-200 text-blue-950 text-[11px] font-extrabold">
                                    ⏰ Standard Shift: <b id="lblShiftRange">09:00 – 18:30</b> (1:00–2:00 PM Lunch • OT after Out Time)
                                </span>
                            </div>
                            <div class="flex flex-wrap items-center gap-2">
                                <button type="button" id="btnMarkAllPresent" class="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-extrabold shadow-xs">✅ Mark All Present</button>
                                <button type="button" id="btnSaveAttendanceNow" class="px-3.5 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-slate-950 text-xs font-black shadow-xs">💾 Save Attendance</button>
                                <button type="button" id="btnPrintDailyAtt" class="px-3.5 py-2 rounded-xl bg-blue-900 hover:bg-blue-950 text-white text-xs font-extrabold shadow-xs">🖨️ Print Today Sheet</button>
                            </div>
                        </div>
                        <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100 text-xs">
                            <span class="font-extrabold text-slate-700">⚙️ Custom Shift Time (OT starts after Out Time):</span>
                            <label class="font-bold text-slate-600">In:</label>
                            <input type="time" id="shiftDefaultInInput" value="09:00" class="px-2 py-1 rounded-lg border border-slate-300 font-bold bg-white">
                            <label class="font-bold text-slate-600">Out (OT Start):</label>
                            <input type="time" id="shiftDefaultOutInput" value="18:30" class="px-2 py-1 rounded-lg border border-slate-300 font-bold bg-white">
                            <button type="button" id="btnApplyShiftConfig" class="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-900 text-white font-extrabold">Save Shift Time</button>
                        </div>
                    </div>
                    <div id="attDailyStats" class="grid grid-cols-2 sm:grid-cols-5 gap-3"></div>
                    <div class="bg-white/95 rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
                        <div class="overflow-x-auto">
                            <table class="w-full text-left border-collapse text-xs">
                                <thead>
                                    <tr class="bg-gradient-to-r from-slate-900 to-blue-950 text-white uppercase text-[11px] tracking-wider">
                                        <th class="p-3">Staff / ID</th>
                                        <th class="p-3">Daily Wage</th>
                                        <th class="p-3">Status (1-Click)</th>
                                        <th class="p-3">In Time</th>
                                        <th class="p-3">Out Time</th>
                                        <th class="p-3">OT (H:M:S)</th>
                                        <th class="p-3 text-right">Today Earning</th>
                                        <th class="p-3 text-center">Slip</th>
                                    </tr>
                                </thead>
                                <tbody id="attTableBody" class="divide-y divide-slate-200"></tbody>
                            </table>
                        </div>
                    </div>
                </div>

                <!-- SUBVIEW B: EMPLOYEE-WISE ATTENDANCE & PRINT SLIP -->
                <div id="attViewEmpSlip" class="hidden space-y-4 text-xs">
                    <div class="bg-white/95 rounded-2xl border border-blue-200 p-4 shadow-xs space-y-3">
                        <div class="flex flex-wrap items-end justify-between gap-3">
                            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 flex-1">
                                <div>
                                    <label class="block font-extrabold text-slate-700 mb-1">Select Employee *</label>
                                    <select id="attSlipEmpSelect" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></select>
                                </div>
                                <div>
                                    <label class="block font-extrabold text-slate-700 mb-1">From Date</label>
                                    <input type="date" id="attSlipFromDate" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white">
                                </div>
                                <div>
                                    <label class="block font-extrabold text-slate-700 mb-1">To Date</label>
                                    <input type="date" id="attSlipToDate" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white">
                                </div>
                            </div>
                            <div class="flex flex-wrap gap-2">
                                <button type="button" id="btnPrintSingleAttSlip" class="px-4 py-2.5 rounded-xl bg-gradient-to-r from-blue-800 to-indigo-800 hover:opacity-95 text-white font-black shadow-sm">🖨️ Print Employee Attendance Slip (A4)</button>
                                <button type="button" id="btnPrintAllEmpAttSlips" class="px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-black shadow-sm">🖨️ Print All Employees Slips</button>
                            </div>
                        </div>
                        <div id="attEmpSlipSummaryCards" class="grid grid-cols-2 sm:grid-cols-5 gap-2.5 pt-2"></div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
                        <div class="overflow-x-auto">
                            <table class="w-full text-left border-collapse">
                                <thead>
                                    <tr class="bg-slate-900 text-white text-[11px] uppercase">
                                        <th class="p-2.5">#</th>
                                        <th class="p-2.5">Date</th>
                                        <th class="p-2.5">Status</th>
                                        <th class="p-2.5">In Time</th>
                                        <th class="p-2.5">Out Time</th>
                                        <th class="p-2.5">OT (H:M:S)</th>
                                        <th class="p-2.5 text-right">Day Wage + OT</th>
                                    </tr>
                                </thead>
                                <tbody id="attEmpSlipHistoryBody" class="divide-y divide-slate-200"></tbody>
                            </table>
                        </div>
                    </div>
                </div>

                <!-- SUBVIEW C: TOTAL ALL-EMPLOYEE ATTENDANCE REGISTER -->
                <div id="attViewTotalReg" class="hidden space-y-4 text-xs">
                    <div class="bg-white/95 rounded-2xl border border-emerald-200 p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
                        <div class="flex items-center gap-2">
                            <span class="font-extrabold text-slate-700">Select Month:</span>
                            <input type="month" id="attTotalMonthInput" class="px-3 py-2 rounded-xl border border-slate-300 font-extrabold bg-slate-50">
                        </div>
                        <button type="button" id="btnPrintTotalAttRegister" class="px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-black shadow-sm">🖨️ Print Total Employee Attendance Register (A4)</button>
                    </div>
                    <div class="bg-white/95 rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
                        <div class="overflow-x-auto">
                            <table class="w-full text-left border-collapse">
                                <thead>
                                    <tr class="bg-emerald-950 text-white text-[11px] uppercase">
                                        <th class="p-2.5">Emp ID & Name</th>
                                        <th class="p-2.5">Trade</th>
                                        <th class="p-2.5 text-center">Present (P)</th>
                                        <th class="p-2.5 text-center">Half Day (HD)</th>
                                        <th class="p-2.5 text-center">Absent (A)</th>
                                        <th class="p-2.5 text-center">Total Paid Days</th>
                                        <th class="p-2.5 text-center">Total OT (H:M:S)</th>
                                        <th class="p-2.5 text-right">Earned Wage</th>
                                        <th class="p-2.5 text-center">Attendance Slip</th>
                                    </tr>
                                </thead>
                                <tbody id="attTotalRegBody" class="divide-y divide-slate-200"></tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </section>

            <!-- 2. STAFF & KYC -->
            <section id="view-staff" class="app-view hidden space-y-4">
                <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
                    <div>
                        <h2 class="text-lg font-black text-slate-900">👷 Staff Directory, Full KYC & QR ID Cards</h2>
                        <p class="text-xs font-medium text-slate-500">Sequential Employee IDs (EMP-001, EMP-002...) or Custom ID + Full KYC & QR ID Cards</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-2">
                        <input type="text" id="staffSearchInput" placeholder="🔍 Search name, role, mobile..." class="px-3 py-2 rounded-xl border border-slate-300 text-xs font-semibold w-52">
                        <button type="button" id="btnOpenAddEmp" class="px-4 py-2 rounded-xl bg-gradient-to-r from-blue-800 to-indigo-800 hover:opacity-95 text-white text-xs font-extrabold shadow-xs">+ Add New Worker</button>
                    </div>
                </div>
                <div id="staffCardsGrid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"></div>
            </section>

            <!-- 3. PAYROLL -->
            <section id="view-payroll" class="app-view hidden space-y-4">
                <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
                    <div>
                        <h2 class="text-lg font-black text-slate-900">💰 Monthly Payroll, Advance & Salary Slips</h2>
                        <p class="text-xs font-medium text-slate-500">Auto-calculated monthly wages + OT minus Advance/Kharchi & Curved Wave A4 Salary Slip</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-2">
                        <input type="month" id="payrollMonthInput" class="px-3 py-2 rounded-xl border border-slate-300 text-xs font-extrabold bg-slate-50">
                        <button type="button" id="btnPrintAllPayrollA4" class="px-4 py-2 rounded-xl bg-blue-900 hover:bg-blue-950 text-white text-xs font-extrabold shadow-xs">🖨️ Print Monthly Payroll A4</button>
                    </div>
                </div>
                <div class="bg-gradient-to-r from-amber-50 to-orange-50 rounded-2xl border border-amber-200 p-4 shadow-xs">
                    <h3 class="text-xs font-black text-amber-950 uppercase tracking-wider mb-2.5">➕ Record Staff Advance (Kharchi) / Salary Payment</h3>
                    <form id="advanceEntryForm" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs">
                        <select id="advEmpSelect" required class="px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></select>
                        <input type="date" id="advDateInput" required class="px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white">
                        <select id="advTypeSelect" class="px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white">
                            <option value="Advance">Advance / Kharchi (-)</option>
                            <option value="Salary Paid">Salary Paid (-)</option>
                            <option value="Bonus">Bonus / Allowance (+)</option>
                        </select>
                        <input type="number" id="advAmountInput" placeholder="Amount ₹" min="1" required class="px-3 py-2 rounded-xl border border-slate-300 font-extrabold bg-white">
                        <input type="text" id="advNoteInput" placeholder="Remark (Cash / UPI / Site)" class="px-3 py-2 rounded-xl border border-slate-300 font-semibold bg-white">
                        <button type="submit" class="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-slate-950 font-black">Save Entry</button>
                    </form>
                </div>
                <div class="bg-white/95 rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
                    <div class="overflow-x-auto">
                        <table class="w-full text-left border-collapse text-xs">
                            <thead>
                                <tr class="bg-gradient-to-r from-slate-900 to-indigo-950 text-white uppercase text-[11px] tracking-wider">
                                    <th class="p-3">Employee</th>
                                    <th class="p-3">Days (P / HD)</th>
                                    <th class="p-3">OT Time</th>
                                    <th class="p-3 text-right">Gross Wage</th>
                                    <th class="p-3 text-right">Advance/Paid</th>
                                    <th class="p-3 text-right">Net Payable</th>
                                    <th class="p-3 text-center">Slips</th>
                                </tr>
                            </thead>
                            <tbody id="payrollTableBody" class="divide-y divide-slate-200"></tbody>
                        </table>
                    </div>
                </div>
            </section>

            <!-- 4. A4 REPORTS & ID -->
            <section id="view-reports" class="app-view hidden space-y-4">
                <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs">
                    <h2 class="text-lg font-black text-slate-900">📊 Curved Wave A4 Reports, Employee Attendance Slips & ID Cards</h2>
                    <p class="text-xs font-medium text-slate-500">Every A4 print carries your Curved Wave Letterhead, Sequential Serial ID, Verification QR Code & Signature</p>
                </div>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                    <div class="bg-gradient-to-b from-blue-50 to-white rounded-2xl border border-blue-200 p-4 shadow-xs space-y-3 flex flex-col justify-between">
                        <div class="space-y-2">
                            <span class="px-2.5 py-1 rounded-lg bg-blue-600 text-white font-extrabold text-[11px]">REPORT 1</span>
                            <h3 class="text-base font-black text-slate-900">All-Employee Monthly Summary A4</h3>
                            <p class="text-slate-600">Complete staff attendance, overtime hours, advance deductions & net payable summary.</p>
                            <input type="month" id="repAllMonthInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-extrabold bg-white">
                        </div>
                        <button type="button" id="btnGenAllEmpReport" class="w-full py-2.5 rounded-xl bg-blue-900 hover:bg-blue-950 text-white font-extrabold">🖨️ Preview & Print A4 Report</button>
                    </div>
                    <div class="bg-gradient-to-b from-emerald-50 to-white rounded-2xl border border-emerald-200 p-4 shadow-xs space-y-3 flex flex-col justify-between">
                        <div class="space-y-2">
                            <span class="px-2.5 py-1 rounded-lg bg-emerald-600 text-white font-extrabold text-[11px]">ATTENDANCE SLIP</span>
                            <h3 class="text-base font-black text-slate-900">Employee Attendance Slip (Date Range)</h3>
                            <select id="repSingleEmpSelect" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></select>
                            <div class="grid grid-cols-2 gap-2">
                                <input type="date" id="repFromDate" class="px-2.5 py-2 rounded-xl border border-slate-300 font-bold bg-white">
                                <input type="date" id="repToDate" class="px-2.5 py-2 rounded-xl border border-slate-300 font-bold bg-white">
                            </div>
                        </div>
                        <button type="button" id="btnGenSingleEmpReport" class="w-full py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-extrabold">🖨️ Print Employee Attendance Slip</button>
                    </div>
                    <div class="bg-gradient-to-b from-amber-50 to-white rounded-2xl border border-amber-200 p-4 shadow-xs space-y-3 flex flex-col justify-between">
                        <div class="space-y-2">
                            <span class="px-2.5 py-1 rounded-lg bg-amber-500 text-slate-950 font-extrabold text-[11px]">ID CARD</span>
                            <h3 class="text-base font-black text-slate-900">Official Staff QR Identity Card</h3>
                            <p class="text-slate-600">Smart ID card with worker photo, blood group, mobile & verification QR code.</p>
                            <select id="repIdCardEmpSelect" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></select>
                        </div>
                        <button type="button" id="btnGenIdCard" class="w-full py-2.5 rounded-xl bg-amber-500 hover:bg-amber-600 text-slate-950 font-black">🪪 Preview & Print ID Card</button>
                    </div>
                </div>
            </section>

            <!-- 5. BUSINESS PROFILE -->
            <section id="view-business" class="app-view hidden space-y-4">
                <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
                    <form id="businessProfileForm" class="lg:col-span-2 bg-white/95 rounded-2xl border border-slate-200 p-5 shadow-xs space-y-4 text-xs">
                        <div class="flex items-center justify-between border-b border-slate-100 pb-3">
                            <div>
                                <h2 class="text-base font-black text-slate-900">🏢 Company Profile, GSTIN, Email & Signatory</h2>
                                <p class="text-slate-500">Saved permanently & printed on all A4 Attendance Slips, Quotations & Invoices</p>
                            </div>
                            <button type="submit" class="px-4 py-2 rounded-xl bg-blue-900 hover:bg-blue-950 text-white font-extrabold">💾 Save Profile</button>
                        </div>
                        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            <div><label class="block font-extrabold text-slate-700 mb-1">Company / Firm Name</label><input type="text" id="bizNameInput" required class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Tagline</label><input type="text" id="bizTaglineInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Mobile Numbers</label><input type="text" id="bizMobileInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Official Email</label><input type="email" id="bizEmailInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">GSTIN</label><input type="text" id="bizGstinInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-extrabold uppercase"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Website</label><input type="text" id="bizWebsiteInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold"></div>
                            <div class="sm:col-span-2"><label class="block font-extrabold text-slate-700 mb-1">Address</label><input type="text" id="bizAddressInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold"></div>
                            <div class="sm:col-span-2"><label class="block font-extrabold text-slate-700 mb-1">Bank & UPI Details</label><input type="text" id="bizBankInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold"></div>
                        </div>
                        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-3 border-t border-slate-100">
                            <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                                <div class="font-black text-slate-800">🖼️ Company Logo</div>
                                <div class="flex items-center gap-3">
                                    <img id="bizLogoPreview" src="" alt="Logo" class="w-14 h-14 rounded-xl object-cover border border-slate-300 bg-white hidden">
                                    <div class="space-y-1.5">
                                        <label class="inline-block px-3 py-1.5 rounded-lg bg-blue-900 text-white font-bold cursor-pointer">Upload Logo<input type="file" id="bizLogoFile" accept="image/*" class="hidden"></label>
                                        <button type="button" id="btnRemoveBizLogo" class="block text-[11px] font-bold text-rose-600 hover:underline">Remove Logo</button>
                                    </div>
                                </div>
                            </div>
                            <div class="p-3 rounded-xl bg-indigo-50/70 border border-indigo-200 space-y-2">
                                <div class="font-black text-indigo-950">✍️ Authorized Signatory Signature</div>
                                <div class="flex items-center gap-3">
                                    <img id="bizSignPreview" src="" alt="Signature" class="h-14 max-w-[140px] rounded-lg object-contain border border-indigo-200 bg-white p-1 hidden">
                                    <div class="space-y-1.5">
                                        <label class="inline-block px-3 py-1.5 rounded-lg bg-indigo-700 text-white font-bold cursor-pointer">Upload Signature<input type="file" id="bizSignFile" accept="image/*" class="hidden"></label>
                                        <button type="button" id="btnRemoveBizSign" class="block text-[11px] font-bold text-rose-600 hover:underline">Remove Signature</button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </form>
                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-5 shadow-xs space-y-4 text-xs flex flex-col justify-between">
                        <div class="space-y-3">
                            <h3 class="text-base font-black text-slate-900">💾 Full Backup & Restore</h3>
                            <p class="text-slate-500">Export full database JSON snapshot or restore from an existing backup file.</p>
                            <button type="button" id="btnExportBackup" class="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-extrabold">⬇️ Download Full Backup (.json)</button>
                            <label class="block w-full py-2.5 rounded-xl bg-slate-800 hover:bg-slate-900 text-white font-extrabold text-center cursor-pointer">⬆️ Restore Backup File (.json)<input type="file" id="importBackupFile" accept=".json" class="hidden"></label>
                        </div>
                        <div class="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-[11px] text-emerald-900 font-semibold">
                            ✅ Auto-Mirror Active: Data syncs both to Server DB and Browser Storage so your entries never disappear.
                        </div>
                    </div>
                </div>
            </section>

            <!-- 6. QUOTATIONS -->
            <section id="view-quotations" class="app-view hidden space-y-4">
                <div class="bg-white/95 rounded-2xl border border-emerald-200 p-4 sm:p-5 shadow-xs space-y-4 text-xs">
                    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                        <div>
                            <h2 id="quoteFormHeading" class="text-base font-black text-emerald-950">📐 Create New Fabrication Quotation / Estimate</h2>
                            <p class="text-slate-500">Sequential or Custom Quotation Numbering + 1-Click Quotation to Tax Invoice Conversion</p>
                        </div>
                        <button type="button" id="btnResetQuoteForm" class="px-3 py-1.5 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-900 font-extrabold">+ New Blank Quote</button>
                    </div>
                    <form id="quotationForm" class="space-y-4">
                        <input type="hidden" id="quoteEditId" value="">
                        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                            <div><label class="block font-extrabold text-slate-700 mb-1">Quotation No. *</label><input type="text" id="qCustomNo" required class="w-full px-3 py-2 rounded-xl border border-emerald-300 font-mono font-black bg-emerald-50/40"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Client Name *</label><input type="text" id="qClientName" required class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Client Mobile</label><input type="text" id="qClientMobile" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Date</label><input type="date" id="qDate" required class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div>
                                <label class="block font-extrabold text-slate-700 mb-1">Status</label>
                                <select id="qStatus" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-extrabold bg-white">
                                    <option value="Pending">⏳ Pending</option>
                                    <option value="Approved">✅ Approved</option>
                                    <option value="Work Completed">🏁 Work Completed</option>
                                    <option value="Rejected">❌ Rejected</option>
                                </select>
                            </div>
                            <div class="sm:col-span-2"><label class="block font-extrabold text-slate-700 mb-1">Site Address</label><input type="text" id="qClientAddress" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold"></div>
                            <div class="sm:col-span-3"><label class="block font-extrabold text-slate-700 mb-1">Project Subject</label><input type="text" id="qSubject" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                        </div>
                        <div class="border border-slate-200 rounded-xl overflow-hidden">
                            <div class="bg-gradient-to-r from-emerald-900 to-teal-800 text-white px-3 py-2 flex items-center justify-between">
                                <span class="font-extrabold">Quotation Work Items</span>
                                <button type="button" id="btnAddQuoteItem" class="px-2.5 py-1 rounded-lg bg-amber-400 text-slate-950 font-black text-[11px]">+ Add Row</button>
                            </div>
                            <div class="overflow-x-auto">
                                <table class="w-full text-left border-collapse">
                                    <thead><tr class="bg-slate-100 text-slate-700 text-[11px] uppercase"><th class="p-2">Description</th><th class="p-2 w-28">Spec</th><th class="p-2 w-20">Qty</th><th class="p-2 w-24">Unit</th><th class="p-2 w-28">Rate (₹)</th><th class="p-2 w-28 text-right">Amount (₹)</th><th class="p-2 w-10"></th></tr></thead>
                                    <tbody id="quoteItemsBody" class="divide-y divide-slate-200"></tbody>
                                </table>
                            </div>
                        </div>
                        <div class="grid grid-cols-1 lg:grid-cols-3 gap-4 items-end">
                            <div class="lg:col-span-2"><label class="block font-extrabold text-slate-700 mb-1">Terms & Conditions</label><textarea id="qTerms" rows="2" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-medium">50% Advance with Work Order, 30% on Material Delivery at Site, 20% upon Completion. Validity: 15 Days.</textarea></div>
                            <div class="bg-emerald-50/70 p-3 rounded-xl border border-emerald-200 space-y-2">
                                <div class="flex justify-between items-center"><span class="font-bold text-slate-700">Discount (₹):</span><input type="number" id="qDiscount" value="0" min="0" class="w-24 px-2 py-1 rounded-lg border border-slate-300 text-right font-extrabold bg-white"></div>
                                <div class="flex justify-between items-center"><span class="font-bold text-slate-700">GST %:</span><select id="qGstRate" class="w-24 px-2 py-1 rounded-lg border border-slate-300 text-right font-extrabold bg-white"><option value="0">0%</option><option value="12">12%</option><option value="18" selected>18%</option></select></div>
                                <div class="flex justify-between items-center text-sm font-black text-emerald-900 border-t border-emerald-200 pt-1.5"><span>Grand Total:</span><span id="qGrandTotalDisplay">₹0.00</span></div>
                            </div>
                        </div>
                        <div class="flex justify-end"><button type="submit" class="px-5 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-black shadow-sm">💾 Save Quotation</button></div>
                    </form>
                </div>
                <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 text-xs">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <div id="quoteStatusFilterBar" class="flex flex-wrap gap-1.5"></div>
                        <input type="text" id="quoteSearchInput" placeholder="🔍 Find Ref No., Client, Mobile..." class="px-3 py-2 rounded-xl border border-slate-300 font-semibold w-full sm:w-64">
                    </div>
                    <div class="overflow-x-auto">
                        <table class="w-full text-left border-collapse">
                            <thead><tr class="bg-emerald-950 text-white text-[11px] uppercase"><th class="p-2.5">Ref / Date</th><th class="p-2.5">Client & Subject</th><th class="p-2.5 text-right">Total (₹)</th><th class="p-2.5">Status</th><th class="p-2.5 text-center">Actions</th></tr></thead>
                            <tbody id="quotesListBody" class="divide-y divide-slate-200"></tbody>
                        </table>
                    </div>
                </div>
            </section>

            <!-- 7. INVOICES -->
            <section id="view-invoices" class="app-view hidden space-y-4">
                <div class="bg-white/95 rounded-2xl border border-amber-200 p-4 sm:p-5 shadow-xs space-y-4 text-xs">
                    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                        <div>
                            <h2 id="invFormHeading" class="text-base font-black text-blue-950">🧾 Create Official Tax Invoice / Bill</h2>
                            <p class="text-slate-500">Sequential or Custom Invoice Numbering + Payment Balance Tracker</p>
                        </div>
                        <button type="button" id="btnResetInvForm" class="px-3 py-1.5 rounded-xl bg-amber-50 hover:bg-amber-100 text-amber-950 font-extrabold">+ New Blank Invoice</button>
                    </div>
                    <form id="invoiceForm" class="space-y-4">
                        <input type="hidden" id="invEditId" value="">
                        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                            <div><label class="block font-extrabold text-slate-700 mb-1">Invoice No. *</label><input type="text" id="iCustomNo" required class="w-full px-3 py-2 rounded-xl border border-amber-300 font-mono font-black bg-amber-50/40"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Customer Name *</label><input type="text" id="iClientName" required class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Customer Mobile</label><input type="text" id="iClientMobile" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Customer GSTIN</label><input type="text" id="iClientGstin" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold uppercase"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Invoice Date</label><input type="date" id="iDate" required class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold"></div>
                            <div class="sm:col-span-3"><label class="block font-extrabold text-slate-700 mb-1">Billing Address</label><input type="text" id="iClientAddress" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold"></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Payment Status</label><select id="iPayStatus" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-extrabold bg-white"><option value="Unpaid">🔴 Unpaid</option><option value="Partial Paid">🟡 Partial Paid</option><option value="Paid">🟢 Paid in Full</option></select></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Amount Received (₹)</label><input type="number" id="iPaidAmount" value="0" min="0" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-extrabold text-emerald-700"></div>
                        </div>
                        <div class="border border-slate-200 rounded-xl overflow-hidden">
                            <div class="bg-blue-950 text-amber-300 px-3 py-2 flex items-center justify-between">
                                <span class="font-extrabold">Invoice Billing Items</span>
                                <button type="button" id="btnAddInvItem" class="px-2.5 py-1 rounded-lg bg-amber-400 text-slate-950 font-black text-[11px]">+ Add Item</button>
                            </div>
                            <div class="overflow-x-auto">
                                <table class="w-full text-left border-collapse">
                                    <thead><tr class="bg-slate-100 text-slate-700 text-[11px] uppercase"><th class="p-2">Description</th><th class="p-2 w-28">HSN</th><th class="p-2 w-20">Qty</th><th class="p-2 w-24">Unit</th><th class="p-2 w-28">Rate (₹)</th><th class="p-2 w-28 text-right">Amount (₹)</th><th class="p-2 w-10"></th></tr></thead>
                                    <tbody id="invItemsBody" class="divide-y divide-slate-200"></tbody>
                                </table>
                            </div>
                        </div>
                        <div class="grid grid-cols-1 lg:grid-cols-3 gap-4 items-end">
                            <div class="lg:col-span-2"><label class="block font-extrabold text-slate-700 mb-1">Invoice Note</label><input type="text" id="iNotes" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-medium"></div>
                            <div class="bg-amber-50/70 p-3 rounded-xl border border-amber-200 space-y-2">
                                <div class="flex justify-between items-center"><span class="font-bold text-slate-700">Discount (₹):</span><input type="number" id="iDiscount" value="0" min="0" class="w-24 px-2 py-1 rounded-lg border border-slate-300 text-right font-extrabold bg-white"></div>
                                <div class="flex justify-between items-center"><span class="font-bold text-slate-700">GST %:</span><select id="iGstRate" class="w-24 px-2 py-1 rounded-lg border border-slate-300 text-right font-extrabold bg-white"><option value="0">0%</option><option value="12">12%</option><option value="18" selected>18%</option></select></div>
                                <div class="flex justify-between items-center text-sm font-black text-blue-950 border-t border-amber-200 pt-1.5"><span>Invoice Total:</span><span id="iGrandTotalDisplay">₹0.00</span></div>
                            </div>
                        </div>
                        <div class="flex justify-end"><button type="submit" class="px-5 py-2.5 rounded-xl bg-blue-950 hover:bg-slate-900 text-amber-300 font-black shadow-sm">💾 Save Tax Invoice</button></div>
                    </form>
                </div>
                <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 text-xs">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <h3 class="text-sm font-black text-slate-900">📑 Tax Invoice Register</h3>
                        <input type="text" id="invSearchInput" placeholder="🔍 Search Invoice No., Customer..." class="px-3 py-2 rounded-xl border border-slate-300 font-semibold w-full sm:w-64">
                    </div>
                    <div class="overflow-x-auto">
                        <table class="w-full text-left border-collapse">
                            <thead><tr class="bg-blue-950 text-amber-300 text-[11px] uppercase"><th class="p-2.5">Invoice No. & Date</th><th class="p-2.5">Customer</th><th class="p-2.5 text-right">Total (₹)</th><th class="p-2.5 text-right">Received / Due</th><th class="p-2.5">Status</th><th class="p-2.5 text-center">Actions</th></tr></thead>
                            <tbody id="invoicesListBody" class="divide-y divide-slate-200"></tbody>
                        </table>
                    </div>
                </div>
            </section>

            <!-- 8. EXPENSES -->
            <section id="view-expenses" class="app-view hidden space-y-4">
                <div class="bg-white/95 rounded-2xl border border-rose-200 p-4 shadow-xs space-y-3 text-xs">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <div>
                            <h2 class="text-base font-black text-rose-950">💸 Workshop & Site Expenses Ledger</h2>
                            <p class="text-slate-500">Track Steel purchase, Welding gas, Freight, Electricity & Petty Cash + A4 Expense Statement</p>
                        </div>
                        <button type="button" id="btnPrintExpenseReport" class="px-4 py-2 rounded-xl bg-rose-700 hover:bg-rose-800 text-white font-extrabold">🖨️ Print A4 Expense Statement</button>
                    </div>
                    <form id="expenseForm" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-8 gap-2.5 pt-2 border-t border-slate-100 items-center">
                        <input type="hidden" id="expEditId" value="">
                        <input type="date" id="expDate" required class="px-3 py-2 rounded-xl border border-slate-300 font-bold">
                        <select id="expCategory" class="px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white">
                            <option value="Raw Material / Steel">Raw Material / Steel</option>
                            <option value="Welding & Gas">Welding & Gas</option>
                            <option value="Transport / Freight">Transport / Freight</option>
                            <option value="Electricity & Rent">Electricity & Rent</option>
                            <option value="Machine & Tools">Machine & Tools</option>
                            <option value="Tea & Petty Cash">Tea & Petty Cash</option>
                            <option value="Other Expense">Other Expense</option>
                        </select>
                        <input type="text" id="expTitle" required placeholder="Expense Description *" class="px-3 py-2 rounded-xl border border-slate-300 font-bold lg:col-span-2">
                        <input type="text" id="expVendor" placeholder="Vendor Name" class="px-3 py-2 rounded-xl border border-slate-300 font-semibold">
                        <select id="expMode" class="px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"><option value="Cash">💵 Cash</option><option value="UPI">📱 UPI</option><option value="Bank">🏦 Bank</option></select>
                        <label class="px-2.5 py-2 rounded-xl border border-dashed border-rose-400 bg-rose-50/70 hover:bg-rose-100 text-rose-900 font-extrabold text-center cursor-pointer truncate" title="Upload Bill / Receipt Photo">
                            <span id="expBillLabel">📎 Upload Bill</span>
                            <input type="file" id="expBillFile" accept="image/*" class="hidden">
                        </label>
                        <div class="flex gap-1.5"><input type="number" id="expAmount" required min="1" placeholder="₹ Amount" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-extrabold text-rose-700"><button type="submit" class="px-4 py-2 rounded-xl bg-rose-700 hover:bg-rose-800 text-white font-black shrink-0">Save</button></div>
                    </form>
                </div>
                <div id="expenseKpiGrid" class="grid grid-cols-2 sm:grid-cols-4 gap-3"></div>
                <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 text-xs">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <div class="flex flex-wrap items-center gap-2">
                            <input type="date" id="expFilterFrom" class="px-2.5 py-1.5 rounded-xl border border-slate-300 font-bold">
                            <span class="font-bold text-slate-400">to</span>
                            <input type="date" id="expFilterTo" class="px-2.5 py-1.5 rounded-xl border border-slate-300 font-bold">
                            <select id="expFilterCat" class="px-2.5 py-1.5 rounded-xl border border-slate-300 font-bold bg-white">
                                <option value="ALL">All Categories</option>
                                <option value="Raw Material / Steel">Raw Material / Steel</option>
                                <option value="Welding & Gas">Welding & Gas</option>
                                <option value="Transport / Freight">Transport / Freight</option>
                                <option value="Electricity & Rent">Electricity & Rent</option>
                                <option value="Machine & Tools">Machine & Tools</option>
                                <option value="Tea & Petty Cash">Tea & Petty Cash</option>
                                <option value="Other Expense">Other Expense</option>
                            </select>
                        </div>
                        <input type="text" id="expSearchInput" placeholder="🔍 Search expense..." class="px-3 py-1.5 rounded-xl border border-slate-300 font-semibold w-full sm:w-56">
                    </div>
                    <div class="overflow-x-auto">
                        <table class="w-full text-left border-collapse">
                            <thead><tr class="bg-rose-950 text-white text-[11px] uppercase"><th class="p-2.5">Date</th><th class="p-2.5">Category</th><th class="p-2.5">Description & Vendor</th><th class="p-2.5">Mode</th><th class="p-2.5 text-center">Bill Receipt</th><th class="p-2.5 text-right">Amount (₹)</th><th class="p-2.5 text-center">Actions</th></tr></thead>
                            <tbody id="expensesListBody" class="divide-y divide-slate-200"></tbody>
                        </table>
                    </div>
                </div>
            </section>

            <!-- 9. SETTINGS -->
            <section id="view-settings" class="app-view hidden space-y-5">
                <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 lg:col-span-2">
                        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                            <div>
                                <h3 class="text-sm font-black text-slate-900">🎨 A4 Paper Shape, Colour & Text Customizer</h3>
                                <p class="text-[11px] font-medium text-slate-500">Quotation, Tax Invoice, Expense Sheet aur Reports ke paper designs customize karein</p>
                            </div>
                            <button type="button" id="btnSaveDocThemes" class="px-4 py-2 rounded-xl bg-blue-900 hover:bg-blue-950 text-white font-extrabold">💾 Save Paper Designs</button>
                        </div>
                        <div id="docThemesCustomizerGrid" class="grid grid-cols-1 md:grid-cols-2 gap-4"></div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3">
                        <div class="flex items-center justify-between">
                            <h3 class="text-sm font-black text-slate-900">✍️ Signature Placement</h3>
                            <button type="button" id="btnSaveSignSettings" class="px-3.5 py-1.5 rounded-xl bg-indigo-700 text-white font-extrabold">💾 Save</button>
                        </div>
                        <div class="grid grid-cols-2 gap-2 font-bold text-slate-700">
                            <label class="flex items-center gap-2"><input type="checkbox" id="signShowQuote"> 📐 Quotations</label>
                            <label class="flex items-center gap-2"><input type="checkbox" id="signShowInvoice"> 🧾 Tax Invoices</label>
                            <label class="flex items-center gap-2"><input type="checkbox" id="signShowExpense"> 💸 Expense Sheets</label>
                            <label class="flex items-center gap-2"><input type="checkbox" id="signShowReport"> 📊 A4 Reports & Att. Slips</label>
                            <label class="flex items-center gap-2"><input type="checkbox" id="signShowSlip"> 💳 Salary Slips</label>
                        </div>
                        <div class="grid grid-cols-2 gap-2 pt-2 border-t border-slate-100">
                            <div><label class="block font-bold text-slate-600 mb-1">Height (px)</label><input type="number" id="signHeightInput" min="24" max="95" value="48" class="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 font-bold"></div>
                            <div><label class="block font-bold text-slate-600 mb-1">Alignment</label><select id="signAlignSelect" class="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 font-bold bg-white"><option value="right">Bottom Right</option><option value="center">Bottom Center</option><option value="left">Bottom Left</option></select></div>
                        </div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3">
                        <div class="flex items-center justify-between">
                            <h3 class="text-sm font-black text-slate-900">🔐 Module Permissions</h3>
                            <button type="button" id="btnSavePermissions" class="px-3.5 py-1.5 rounded-xl bg-blue-900 text-white font-extrabold">Save</button>
                        </div>
                        <div id="permCheckboxesGrid" class="grid grid-cols-2 gap-2 font-bold text-slate-700"></div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 lg:col-span-2">
                        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                            <div>
                                <h3 class="text-sm font-black text-slate-900">💧 Multi-Layer Watermark Studio (Text & Image Upload)</h3>
                            </div>
                            <div class="flex flex-wrap gap-1.5">
                                <button type="button" id="btnAddTextWatermark" class="px-3 py-1.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white font-extrabold">+ Add Text Watermark</button>
                                <label class="px-3 py-1.5 rounded-xl bg-indigo-700 hover:bg-indigo-800 text-white font-extrabold cursor-pointer">📤 Upload Image Watermark<input type="file" id="addImgWatermarkFile" accept="image/*" class="hidden"></label>
                                <button type="button" id="btnSaveWatermark" class="px-4 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-black">💾 Save Watermarks</button>
                            </div>
                        </div>
                        <div id="multiWatermarksList" class="space-y-3"></div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 lg:col-span-2">
                        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                            <div><h3 class="text-sm font-black text-slate-900">🎛️ Master Module Studio</h3></div>
                            <button type="button" id="btnSaveModuleStudio" class="px-4 py-2 rounded-xl bg-blue-900 text-white font-extrabold">💾 Apply Layout</button>
                        </div>
                        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-slate-50 p-3 rounded-xl border border-slate-200">
                            <div><label class="block font-extrabold text-slate-700 mb-1">Tab Button Shape</label><select id="modTabShapeSelect" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"><option value="rounded">Rounded Card</option><option value="pill">Full Pill</option><option value="square">Sharp Box</option><option value="underline">Underline Tab</option></select></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Navigation Alignment</label><select id="modNavAlignSelect" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"><option value="justify-start">Left Aligned</option><option value="justify-center">Center Aligned</option><option value="justify-end">Right Aligned</option><option value="justify-between">Full Stretch</option></select></div>
                            <div><label class="block font-extrabold text-slate-700 mb-1">Divider Line Position</label><select id="modLineStyleSelect" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"><option value="bottom-thin">Bottom Thin Line</option><option value="bottom-thick">Bottom Thick Blue Accent</option><option value="top-bottom">Top + Bottom Double Line</option><option value="dashed">Bottom Dashed Line</option><option value="none">No Divider Line</option></select></div>
                        </div>
                        <div id="moduleStudioList" class="grid grid-cols-1 md:grid-cols-2 gap-2"></div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 lg:col-span-2">
                        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                            <div>
                                <h3 class="text-sm font-black text-slate-900">🧩 Custom Module & Code Studio (Naya Module Code Daal Kar Working Banayein & Sync Karein)</h3>
                                <p class="text-[11px] font-medium text-slate-500">Koi bhi naya HTML/JS module code paste karein — ye navigation bar mein live tab ban jayega aur ERP data (`HF_ERP.getState()`, `HF_ERP.saveState()`) ke saath aapas mein sync rahega</p>
                            </div>
                            <button type="button" id="btnAddCustomModule" class="px-4 py-2 rounded-xl bg-gradient-to-r from-indigo-700 to-blue-800 hover:opacity-95 text-white font-extrabold">+ Add New Custom Module</button>
                        </div>
                        <div class="p-3 rounded-xl bg-indigo-50/70 border border-indigo-200 text-[11px] text-indigo-950 font-semibold">
                            🔗 <b>Live ERP Sync API:</b> Apne custom code mein aap <code>HF_ERP.getState()</code> se sabhi Employees, Attendance, Quotations, Invoices, Expenses padh sakte hain aur <code>HF_ERP.saveState()</code> se seedha cloud/server par save kar sakte hain!
                        </div>
                        <div id="customModulesBuilderList" class="space-y-3"></div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 lg:col-span-2">
                        <div class="flex items-center justify-between">
                            <h3 class="text-sm font-black text-slate-900">🛠️ Maintenance & Database Tools</h3>
                            <button type="button" id="btnSaveMaint" class="px-3.5 py-1.5 rounded-xl bg-amber-500 text-slate-950 font-black">Save</button>
                        </div>
                        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
                            <label class="flex items-center gap-2 font-bold text-slate-800"><input type="checkbox" id="maintEnabledCheck"> Show Maintenance Notice Banner</label>
                            <input type="text" id="maintMsgInput" placeholder="Maintenance notice message..." class="w-full px-3 py-1.5 rounded-xl border border-slate-300 font-semibold">
                        </div>
                        <div class="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
                            <button type="button" id="btnRecoverLegacyData" class="px-3.5 py-2 rounded-xl bg-blue-700 text-white font-extrabold">🔄 Recover Old Browser Data</button>
                            <button type="button" id="btnRecalcAllOt" class="px-3.5 py-2 rounded-xl bg-emerald-600 text-white font-extrabold">🔄 Recalculate All OT</button>
                            <button type="button" id="btnFactoryReset" class="px-3.5 py-2 rounded-xl bg-rose-600 text-white font-extrabold">⚠️ Clear All Data (Fresh Start)</button>
                        </div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 lg:col-span-2">
                        <div class="flex flex-wrap items-center justify-between gap-2">
                            <div>
                                <h3 class="text-sm font-black text-slate-900">🖼️ App Wallpaper Studio (105 Built-in Wallpapers + Custom Upload)</h3>
                                <p class="text-[11px] font-medium text-slate-500">Active Wallpaper: <span id="activeWallpaperLabel" class="font-extrabold text-blue-800">Ocean Horizon</span></p>
                            </div>
                            <div id="wpCatButtons" class="flex flex-wrap items-center gap-1.5">
                                <button type="button" data-wp-cat="all" class="px-2.5 py-1 rounded-lg bg-blue-900 text-white text-[11px] font-extrabold">All (105)</button>
                                <button type="button" data-wp-cat="soft" class="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 text-[11px] font-extrabold">Soft (25)</button>
                                <button type="button" data-wp-cat="gradient" class="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 text-[11px] font-extrabold">Gradients (30)</button>
                                <button type="button" data-wp-cat="pattern" class="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 text-[11px] font-extrabold">Patterns (25)</button>
                                <button type="button" data-wp-cat="dark" class="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 text-[11px] font-extrabold">Dark (25)</button>
                            </div>
                        </div>
                        <div id="wallpaperGalleryGrid" class="grid grid-cols-3 sm:grid-cols-5 md:grid-cols-7 lg:grid-cols-10 gap-2 max-h-64 overflow-y-auto p-2 rounded-xl bg-slate-50 border border-slate-200"></div>
                        <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 text-xs">
                            <label class="inline-flex items-center gap-2 px-3 py-2 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-900 font-extrabold cursor-pointer"><span>📤 Upload Custom Wallpaper</span><input type="file" id="customWallpaperFile" accept="image/*" class="hidden"></label>
                            <button type="button" id="btnResetWallpaper" class="px-3.5 py-2 rounded-xl bg-slate-200 hover:bg-slate-300 text-slate-800 font-extrabold">↺ Reset Default</button>
                        </div>
                    </div>

                    <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs space-y-3 lg:col-span-2">
                        <div class="flex flex-wrap items-center justify-between gap-2">
                            <div><h3 class="text-sm font-black text-slate-900">🧾 GSTIN & 📧 Email Display Controls</h3></div>
                            <button type="button" id="btnSaveGstEmailConfig" class="px-4 py-2 rounded-xl bg-blue-900 text-white text-xs font-extrabold">💾 Save GST & Email Settings</button>
                        </div>
                        <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                            <div class="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 space-y-2">
                                <div class="font-black text-emerald-950">🧾 Company GST Number (GSTIN):</div>
                                <div class="grid grid-cols-2 gap-2 font-bold text-slate-700">
                                    <label class="flex items-center gap-2"><input type="checkbox" id="gstShowHeader"> Top App Header</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="gstShowInvoice"> Tax Invoice (A4)</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="gstShowQuote"> Quotation (A4)</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="gstShowReport"> Attendance Slip/Report</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="gstShowSlip"> Salary Slip (A4)</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="gstShowExpense"> Expense Sheet</label>
                                </div>
                            </div>
                            <div class="rounded-xl border border-sky-200 bg-sky-50/50 p-3 space-y-2">
                                <div class="font-black text-sky-950">📧 Company Email ID:</div>
                                <div class="grid grid-cols-2 gap-2 font-bold text-slate-700">
                                    <label class="flex items-center gap-2"><input type="checkbox" id="emailShowHeader"> Top App Header</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="emailShowInvoice"> Tax Invoice (A4)</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="emailShowQuote"> Quotation (A4)</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="emailShowReport"> Attendance Slip/Report</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="emailShowSlip"> Salary Slip (A4)</label>
                                    <label class="flex items-center gap-2"><input type="checkbox" id="emailShowExpense"> Expense Sheet</label>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </section>
        </main>
    </div>

    <!-- MODAL: WORKER FULL KYC -->
    <div id="employeeModal" class="fixed inset-0 z-50 hidden bg-slate-950/65 backdrop-blur-xs flex items-center justify-center p-3">
        <div class="bg-white rounded-3xl border border-slate-200 max-w-3xl w-full p-5 shadow-2xl space-y-4 text-xs max-h-[92vh] overflow-y-auto">
            <div class="flex items-center justify-between border-b border-slate-100 pb-3">
                <div>
                    <h3 id="empModalTitle" class="text-base font-black text-slate-900">👷 Complete Staff HR & KYC Registration Form</h3>
                    <p class="text-[11px] text-slate-500">Sequential Employee ID (EMP-001...) ya apni marzi ka Employee ID dalein</p>
                </div>
                <button type="button" id="btnCloseEmpModal" class="w-8 h-8 rounded-full bg-slate-100 hover:bg-slate-200 font-black">✕</button>
            </div>
            <form id="employeeForm" class="space-y-4">
                <input type="hidden" id="empEditOrigId" value="">
                <div class="flex flex-wrap items-center justify-between gap-3 bg-gradient-to-r from-blue-50 via-sky-50 to-emerald-50 p-3.5 rounded-2xl border border-blue-200">
                    <div class="flex items-center gap-3">
                        <img id="empPhotoPreview" src="" alt="Worker" class="w-16 h-16 rounded-2xl object-cover bg-white border-2 border-blue-300 hidden">
                        <div class="space-y-1">
                            <label class="inline-block px-3.5 py-1.5 rounded-xl bg-blue-900 text-white font-bold cursor-pointer">📷 Upload Worker Photo<input type="file" id="empPhotoFile" accept="image/*" class="hidden"></label>
                            <div class="text-[11px] text-slate-600 font-semibold">Printed on Smart QR ID Card</div>
                        </div>
                    </div>
                    <div class="flex gap-2">
                        <div>
                            <label class="block font-extrabold text-slate-700 mb-1">Employee ID *</label>
                            <input type="text" id="empCustomIdInput" required class="w-32 px-3 py-1.5 rounded-xl border border-blue-300 font-mono font-black bg-white uppercase">
                        </div>
                        <div>
                            <label class="block font-extrabold text-slate-700 mb-1">Status</label>
                            <select id="empStatusInput" class="px-3 py-1.5 rounded-xl border border-slate-300 font-extrabold bg-white"><option value="Active">🟢 Active</option><option value="On Leave">🟡 On Leave</option><option value="Inactive">🔴 Inactive</option></select>
                        </div>
                    </div>
                </div>
                <div class="bg-slate-50/80 p-3.5 rounded-2xl border border-slate-200 space-y-2.5">
                    <div class="font-black text-blue-950 uppercase text-[11px]">1. Personal & Emergency Contact</div>
                    <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                        <div><label class="block font-extrabold text-slate-700 mb-1">Full Name *</label><input type="text" id="empNameInput" required class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Father's Name</label><input type="text" id="empFatherInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Date of Birth</label><input type="date" id="empDobInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Gender</label><select id="empGenderInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"><option value="Male">Male</option><option value="Female">Female</option><option value="Other">Other</option></select></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Mobile No. *</label><input type="text" id="empMobileInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Alternate Mobile</label><input type="text" id="empAltMobileInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Blood Group</label><input type="text" id="empBloodInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold uppercase bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Emergency Name</label><input type="text" id="empEmergNameInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Emergency Phone</label><input type="text" id="empEmergMobileInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                    </div>
                </div>
                <div class="bg-emerald-50/60 p-3.5 rounded-2xl border border-emerald-200 space-y-2.5">
                    <div class="font-black text-emerald-950 uppercase text-[11px]">2. Trade, Site & Wage</div>
                    <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                        <div><label class="block font-extrabold text-slate-700 mb-1">Trade / Role *</label><input type="text" id="empRoleInput" required class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Department / Site</label><input type="text" id="empDeptInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Date of Joining</label><input type="date" id="empJoinDateInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Daily Wage (₹) *</label><input type="number" id="empWageInput" required min="100" value="700" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-extrabold text-emerald-700 bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">OT Multiplier</label><select id="empOtMultInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"><option value="1">1.0x</option><option value="1.25">1.25x</option><option value="1.5">1.5x</option><option value="2">2.0x</option></select></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">UAN / PF / ESIC</label><input type="text" id="empPfInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold bg-white"></div>
                    </div>
                </div>
                <div class="bg-amber-50/60 p-3.5 rounded-2xl border border-amber-200 space-y-2.5">
                    <div class="font-black text-amber-950 uppercase text-[11px]">3. KYC IDs, Address & Bank</div>
                    <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                        <div><label class="block font-extrabold text-slate-700 mb-1">Aadhaar No.</label><input type="text" id="empAadhaarInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">PAN No.</label><input type="text" id="empPanInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold uppercase bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">UPI ID</label><input type="text" id="empUpiInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Bank Name</label><input type="text" id="empBankNameInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">Account Number</label><input type="text" id="empBankAcInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold bg-white"></div>
                        <div><label class="block font-extrabold text-slate-700 mb-1">IFSC Code</label><input type="text" id="empIfscInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-bold uppercase bg-white"></div>
                        <div class="sm:col-span-3"><label class="block font-extrabold text-slate-700 mb-1">Full Address</label><input type="text" id="empAddressInput" class="w-full px-3 py-2 rounded-xl border border-slate-300 font-semibold bg-white"></div>
                    </div>
                </div>
                <div class="flex justify-end gap-2 pt-2">
                    <button type="button" id="btnCancelEmpModal" class="px-4 py-2.5 rounded-xl bg-slate-100 font-extrabold">Cancel</button>
                    <button type="submit" class="px-6 py-2.5 rounded-xl bg-gradient-to-r from-blue-800 to-indigo-800 text-white font-black shadow-sm">💾 Save Worker KYC</button>
                </div>
            </form>
        </div>
    </div>

    <!-- MODAL: A4 PRINT STUDIO -->
    <div id="printPreviewModal" class="fixed inset-0 z-50 hidden bg-slate-950/80 backdrop-blur-xs flex flex-col">
        <div class="bg-slate-900 text-white px-4 py-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-700 no-print">
            <div class="flex items-center gap-2">
                <span class="px-2.5 py-1 rounded-lg bg-amber-400 text-slate-950 text-xs font-black">A4 PRINT STUDIO</span>
                <h3 id="printPreviewTitle" class="text-sm font-extrabold">Document Preview</h3>
            </div>
            <div class="flex flex-wrap items-center gap-2">
                <button type="button" id="btnModalDirectPrint" class="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-slate-950 text-xs font-black">🖨️ Print / Save PDF</button>
                <button type="button" id="btnModalPopupPrint" class="px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-600 text-slate-950 text-xs font-black">↗ Open Clean Print Window</button>
                <button type="button" id="btnClosePrintModal" class="px-3.5 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-extrabold">✕ Close</button>
            </div>
        </div>
        <div id="printModalBody" class="flex-1 overflow-y-auto p-3 sm:p-6 bg-slate-700/90"></div>
    </div>

    <!-- MODAL: CONFIRMATION -->
    <div id="confirmModal" class="fixed inset-0 z-50 hidden bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4">
        <div class="bg-white rounded-2xl border border-slate-200 max-w-sm w-full p-5 shadow-2xl space-y-4 text-xs">
            <h3 id="confirmModalTitle" class="text-base font-black text-slate-900">Confirm Action</h3>
            <p id="confirmModalMsg" class="text-slate-600 font-medium leading-relaxed"></p>
            <div class="flex justify-end gap-2">
                <button type="button" id="btnConfirmCancel" class="px-4 py-2 rounded-xl bg-slate-100 font-extrabold">Cancel</button>
                <button type="button" id="btnConfirmOk" class="px-4 py-2 rounded-xl bg-rose-600 text-white font-extrabold">Yes, Proceed</button>
            </div>
        </div>
    </div>

    <div id="toastBox" class="fixed bottom-4 right-4 z-50 hidden max-w-xs bg-slate-900 text-white px-4 py-3 rounded-2xl shadow-xl border border-slate-700 text-xs font-bold"></div>
    <div id="print-stage" class="hidden"></div>

    <script>
    /* ==================== 1. UTILITIES ==================== */
    const DEFAULT_HF_LOGO_SVG = "data:image/svg+xml;utf8," + encodeURIComponent(`<svg viewBox="0 0 360 300" xmlns="http://www.w3.org/2000/svg"><rect width="360" height="300" rx="18" fill="#ffffff"/><g fill="#071e52"><path d="M188,12 C204,10 217,23 215,41 C213,54 201,64 188,66 L176,56 L180,24 Z"/><rect x="192" y="27" width="13" height="22" rx="3" fill="#ffffff"/><rect x="195" y="30" width="7" height="16" rx="1.5" fill="#071e52"/><path d="M178,30 C156,26 138,38 134,56 C131,70 142,80 155,78 L166,64 L182,60 Z"/><path d="M155,70 L172,64 L185,76 L174,90 L156,84 Z"/><path d="M182,74 L206,82 L202,90 L178,82 Z"/><path d="M136,58 C112,64 106,86 120,94 C132,100 148,88 164,86" fill="none" stroke="#071e52" stroke-width="5" stroke-linecap="round"/><line x1="116" y1="96" x2="208" y2="96" stroke="#071e52" stroke-width="3" stroke-linecap="round"/></g><g stroke="#ff5400" stroke-width="3" stroke-linecap="round"><line x1="214" y1="93" x2="202" y2="64"/><line x1="217" y1="92" x2="215" y2="52"/><line x1="220" y1="92" x2="230" y2="46"/><line x1="223" y1="93" x2="245" y2="56"/><line x1="225" y1="94" x2="256" y2="72"/><line x1="226" y1="96" x2="262" y2="88"/><line x1="210" y1="94" x2="193" y2="74"/></g><circle cx="218" cy="94" r="6" fill="#ffbe0b"/><circle cx="218" cy="94" r="3" fill="#ffffff"/><polygon points="92,102 140,102 140,204 114,204 114,124" fill="#0a2463"/><polygon points="138,140 182,140 182,162 138,162" fill="#1e40af"/><polygon points="148,168 172,168 182,180 182,198" fill="#071e52"/><polygon points="182,102 272,102 252,130 252,122 204,122 204,204 182,204" fill="#ff5400"/><polygon points="208,142 258,142 244,164 208,164" fill="#ff9e00"/><text x="180" y="236" text-anchor="middle" font-family="Arial Black, Impact, sans-serif" font-weight="900" font-size="31" fill="#071e52" letter-spacing="1">HINDUSTAN</text><rect x="34" y="251" width="44" height="5" fill="#ff5400"/><text x="180" y="261" text-anchor="middle" font-family="Arial, sans-serif" font-weight="900" font-size="18" fill="#ff5400" letter-spacing="4">FABRICATION</text><rect x="282" y="251" width="44" height="5" fill="#ff5400"/><text x="180" y="285" text-anchor="middle" font-family="Georgia, serif" font-style="italic" font-weight="700" font-size="18" fill="#071e52">Fabricating Your Imagination</text></svg>`);

    const Utils = {
        esc(str) {
            return String(str ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
        },
        uid(prefix = 'ID') {
            return `${prefix}-${Date.now().toString(36).toUpperCase()}`;
        },
        todayISO() {
            const d = new Date();
            return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
        },
        currentMonthISO() { return this.todayISO().slice(0, 7); },
        formatDateIN(iso) {
            if (!iso) return '-';
            const p = iso.split('-');
            return p.length === 3 ? `${p[2]}-${p[1]}-${p[0]}` : iso;
        },
        inr(val) {
            return '₹' + (Number(val) || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        },
        secondsToHMS(totalSec) {
            const s = Math.max(0, Math.round(Number(totalSec) || 0));
            return `${String(Math.floor(s / 3600)).padStart(2, '0')}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
        },
        getShiftConfig() {
            const sc = StorageModule?.state?.settings?.shiftConfig || {};
            return {
                defaultIn: sc.defaultIn || '09:00',
                defaultOut: sc.defaultOut || '18:30',
                lunchStart: sc.lunchStart || '13:00',
                lunchEnd: sc.lunchEnd || '14:00'
            };
        },
        getShiftPaidHours() {
            const sc = this.getShiftConfig();
            const [ih, im] = sc.defaultIn.split(':').map(Number);
            const [oh, om] = sc.defaultOut.split(':').map(Number);
            const totalSpan = Math.max(1, ((oh * 60 + om) - (ih * 60 + im)) / 60);
            return totalSpan > 6 ? (totalSpan - 1) : totalSpan;
        },
        calcOtSeconds(inTime, outTime) {
            if (!inTime || !outTime) return 0;
            const sc = this.getShiftConfig();
            const [sh, sm] = sc.defaultOut.split(':').map(Number);
            const shiftEndSec = sh * 3600 + sm * 60;
            const [oh, om, os = 0] = outTime.split(':').map(Number);
            const outSec = oh * 3600 + om * 60 + os;
            return outSec > shiftEndSec ? (outSec - shiftEndSec) : 0;
        },
        toast(msg, isError = false) {
            const box = document.getElementById('toastBox');
            if (!box) return;
            box.textContent = msg;
            box.className = `fixed bottom-4 right-4 z-50 max-w-xs px-4 py-3 rounded-2xl shadow-xl border text-xs font-extrabold transition ${isError ? 'bg-rose-900 text-white border-rose-700' : 'bg-slate-900 text-white border-slate-700'}`;
            box.classList.remove('hidden');
            clearTimeout(this._t);
            this._t = setTimeout(() => box.classList.add('hidden'), 3200);
        },
        confirm(title, msg, onConfirm) {
            const modal = document.getElementById('confirmModal');
            document.getElementById('confirmModalTitle').textContent = title;
            document.getElementById('confirmModalMsg').textContent = msg;
            modal.classList.remove('hidden');
            const cleanup = () => modal.classList.add('hidden');
            document.getElementById('btnConfirmOk').onclick = () => { cleanup(); onConfirm(); };
            document.getElementById('btnConfirmCancel').onclick = cleanup;
        },
        readImageFile(file, maxW = 600) {
            return new Promise((resolve, reject) => {
                if (!file) return reject('No file');
                const reader = new FileReader();
                reader.onload = (e) => {
                    const img = new Image();
                    img.onload = () => {
                        const scale = Math.min(1, maxW / img.width);
                        const canvas = document.createElement('canvas');
                        canvas.width = Math.round(img.width * scale);
                        canvas.height = Math.round(img.height * scale);
                        canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
                        resolve(canvas.toDataURL('image/png', 0.85));
                    };
                    img.onerror = reject;
                    img.src = e.target.result;
                };
                reader.onerror = reject;
                reader.readAsDataURL(file);
            });
        }
    };

    /* ==================== 2. DUAL-PERSISTENT STORAGE (SERVER + BROWSER BACKUP) ==================== */
    const StorageModule = {
        LOCAL_MIRROR_KEY: 'HF_ERP_PERSISTENT_MIRROR_V6',
        LEGACY_KEYS: ['HF_ERP_PERSISTENT_MIRROR_V6', 'HF_PRO_SUITE_V5', 'HF_PRO_SUITE_V4', 'HF_ERP_STATE'],
        state: null,
        _saveTimer: null,

        authHeaders() {
            const tok = AuthModule.getToken();
            return { "Content-Type": "application/json", "Authorization": `Bearer ${tok}` };
        },

        hasRealRecords(st) {
            if (!st) return false;
            return (st.employees && st.employees.length > 0) ||
                   (st.quotations && st.quotations.length > 0) ||
                   (st.invoices && st.invoices.length > 0) ||
                   (st.expenses && st.expenses.length > 0) ||
                   (st.attendance && Object.keys(st.attendance).length > 0) ||
                   (st.settings?.customModules && st.settings.customModules.length > 0);
        },

        findBestBrowserBackup() {
            let best = null;
            let bestScore = 0;
            for (const key of this.LEGACY_KEYS) {
                try {
                    const raw = localStorage.getItem(key);
                    if (!raw) continue;
                    const parsed = JSON.parse(raw);
                    const score = (parsed.employees?.length || 0) * 10 +
                                  (parsed.quotations?.length || 0) * 5 +
                                  (parsed.invoices?.length || 0) * 5 +
                                  (parsed.expenses?.length || 0) * 3 +
                                  Object.keys(parsed.attendance || {}).length * 4 +
                                  (parsed.settings?.customModules?.length || 0) * 5;
                    if (score > bestScore) {
                        bestScore = score;
                        best = parsed;
                    }
                } catch (e) {}
            }
            return best;
        },

        mergeStateSafely(baseDef, incoming) {
            return {
                ...baseDef,
                ...incoming,
                business: { ...baseDef.business, ...(incoming.business || {}) },
                counters: { ...baseDef.counters, ...(incoming.counters || {}) },
                settings: {
                    ...baseDef.settings,
                    ...(incoming.settings || {}),
                    permissions: { ...baseDef.settings.permissions, ...(incoming.settings?.permissions || {}) },
                    shiftConfig: { ...baseDef.settings.shiftConfig, ...(incoming.settings?.shiftConfig || {}) },
                    moduleLayout: {
                        ...baseDef.settings.moduleLayout,
                        ...(incoming.settings?.moduleLayout || {}),
                        labels: { ...baseDef.settings.moduleLayout.labels, ...(incoming.settings?.moduleLayout?.labels || {}) }
                    },
                    customModules: Array.isArray(incoming.settings?.customModules) ? incoming.settings.customModules : []
                }
            };
        },

        async loadFromServer(silent = false) {
            const res = await fetch(`/api/state?t=${Date.now()}`, {
                headers: this.authHeaders(),
                cache: "no-store"
            });
            if (!res.ok) throw new Error("Failed to load state from server");
            const data = await res.json();
            const serverState = data.state;

            const badgeMode = document.getElementById('dbModeBadge');
            if (badgeMode && data.db_mode) {
                badgeMode.textContent = data.db_mode === "PostgreSQL Cloud" ? "☁️ CLOUD SYNCED" : "⚠️ LOCAL SQLITE";
            }

            const mirrorState = this.findBestBrowserBackup();

            if (!this.hasRealRecords(serverState) && this.hasRealRecords(mirrorState)) {
                this.state = this.mergeStateSafely(serverState, mirrorState);
                await this.save(true);
                if (!silent) Utils.toast('✅ Purana data server par restore & sync ho gaya!');
            } else {
                this.state = this.mergeStateSafely(serverState, serverState);
                try { localStorage.setItem(this.LOCAL_MIRROR_KEY, JSON.stringify(this.state)); } catch (e) {}
            }
            if (!this.state.counters) {
                this.state.counters = { emp: this.state.employees.length, quote: this.state.quotations.length, invoice: this.state.invoices.length, expense: this.state.expenses.length, advance: this.state.advances.length, doc: 0 };
            }
        },

        async save(immediate = false) {
            try { localStorage.setItem(this.LOCAL_MIRROR_KEY, JSON.stringify(this.state)); } catch (e) {}
            const badge = document.getElementById('dbSyncBadge');
            if (badge) { badge.textContent = "↻ Syncing..."; badge.className = "px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 text-[10px] font-extrabold"; }

            const doPush = async () => {
                try {
                    const res = await fetch("/api/state", {
                        method: "PUT",
                        headers: this.authHeaders(),
                        body: JSON.stringify({ state: this.state })
                    });
                    if (res.ok && badge) {
                        badge.textContent = "● Synced All Devices";
                        badge.className = "px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-900 text-[10px] font-extrabold";
                    }
                } catch (e) {
                    if (badge) { badge.textContent = "⚠ Offline Local"; badge.className = "px-2 py-0.5 rounded-full bg-rose-100 text-rose-900 text-[10px] font-extrabold"; }
                }
            };

            clearTimeout(this._saveTimer);
            if (immediate) await doPush();
            else this._saveTimer = setTimeout(doPush, 120);
        },

        peekNextId(type) {
            const c = this.state.counters || {};
            const yr = new Date().getFullYear();
            if (type === 'emp') return `EMP-${String((c.emp || this.state.employees.length) + 1).padStart(3, '0')}`;
            if (type === 'quote') return `QT-${yr}-${String((c.quote || this.state.quotations.length) + 1).padStart(3, '0')}`;
            if (type === 'invoice') return `INV-${yr}-${String((c.invoice || this.state.invoices.length) + 1).padStart(3, '0')}`;
            return `DOC-${yr}-001`;
        },

        async nextUniqueSerial(prefix = 'HF-DOC') {
            try {
                const res = await fetch(`/api/serial/${encodeURIComponent(prefix)}`, {
                    method: "POST",
                    headers: this.authHeaders()
                });
                if (res.ok) {
                    const data = await res.json();
                    this.state.counters.doc = (this.state.counters.doc || 0) + 1;
                    return data.serial;
                }
            } catch (e) {}
            const nextDoc = (this.state.counters.doc || 0) + 1;
            this.state.counters.doc = nextDoc;
            this.save();
            return `${prefix}-${String(nextDoc).padStart(4, '0')}`;
        }
    };

    /* ==================== 3. ATTENDANCE & EMPLOYEE ATTENDANCE SLIP MODULE ==================== */
    const AttendanceModule = {
        subView: 'daily',

        init() {
            const dateInput = document.getElementById('attDateInput');
            dateInput.value = Utils.todayISO();
            dateInput.addEventListener('change', () => this.render());

            const sc = Utils.getShiftConfig();
            document.getElementById('shiftDefaultInInput').value = sc.defaultIn;
            document.getElementById('shiftDefaultOutInput').value = sc.defaultOut;
            document.getElementById('lblShiftRange').textContent = `${sc.defaultIn} – ${sc.defaultOut}`;

            document.getElementById('btnApplyShiftConfig').addEventListener('click', () => {
                const newIn = document.getElementById('shiftDefaultInInput').value || '09:00';
                const newOut = document.getElementById('shiftDefaultOutInput').value || '18:30';
                StorageModule.state.settings.shiftConfig = {
                    ...Utils.getShiftConfig(),
                    defaultIn: newIn,
                    defaultOut: newOut
                };
                document.getElementById('lblShiftRange').textContent = `${newIn} – ${newOut}`;
                StorageModule.save(true);
                this.render();
                Utils.toast(`Shift time saved (${newIn} to ${newOut})! OT calculated after ${newOut}.`);
            });

            document.getElementById('attSlipFromDate').value = `${Utils.currentMonthISO()}-01`;
            document.getElementById('attSlipToDate').value = Utils.todayISO();
            document.getElementById('attTotalMonthInput').value = Utils.currentMonthISO();

            ['attSlipEmpSelect', 'attSlipFromDate', 'attSlipToDate'].forEach(id => {
                document.getElementById(id).addEventListener('change', () => this.renderEmployeeSlipHistory());
            });
            document.getElementById('attTotalMonthInput').addEventListener('change', () => this.renderTotalRegister());

            document.getElementById('btnMarkAllPresent').addEventListener('click', () => {
                const d = dateInput.value || Utils.todayISO();
                const shift = Utils.getShiftConfig();
                if (!StorageModule.state.attendance[d]) StorageModule.state.attendance[d] = {};
                StorageModule.state.employees.forEach(emp => {
                    const prev = StorageModule.state.attendance[d][emp.id] || {};
                    const inT = prev.inTime || shift.defaultIn;
                    const outT = prev.outTime || shift.defaultOut;
                    StorageModule.state.attendance[d][emp.id] = {
                        status: 'P', inTime: inT, outTime: outT, otSeconds: Utils.calcOtSeconds(inT, outT)
                    };
                });
                StorageModule.save(true);
                this.render();
                DashboardModule.render();
                Utils.toast(`All workers marked Present (${shift.defaultIn} - ${shift.defaultOut}) & Saved!`);
            });

            document.getElementById('btnSaveAttendanceNow').addEventListener('click', () => {
                const d = dateInput.value || Utils.todayISO();
                const shift = Utils.getShiftConfig();
                if (!StorageModule.state.attendance[d]) StorageModule.state.attendance[d] = {};
                StorageModule.state.employees.forEach(emp => {
                    if (!StorageModule.state.attendance[d][emp.id]) {
                        StorageModule.state.attendance[d][emp.id] = { status: 'Not Marked', inTime: shift.defaultIn, outTime: shift.defaultOut, otSeconds: 0 };
                    }
                });
                StorageModule.save(true);
                this.render();
                DashboardModule.render();
                Utils.toast(`Attendance for ${Utils.formatDateIN(d)} saved permanently!`);
            });

            document.getElementById('btnPrintDailyAtt').addEventListener('click', () => {
                PrintModule.printDailyAttendanceSheet(dateInput.value || Utils.todayISO());
            });

            document.getElementById('btnPrintSingleAttSlip').addEventListener('click', () => {
                const empId = document.getElementById('attSlipEmpSelect').value;
                const from = document.getElementById('attSlipFromDate').value;
                const to = document.getElementById('attSlipToDate').value;
                if (!empId) return Utils.toast('Please select an employee first!', true);
                PrintModule.printEmployeeAttendanceSlip(empId, from, to);
            });

            document.getElementById('btnPrintAllEmpAttSlips').addEventListener('click', () => {
                const from = document.getElementById('attSlipFromDate').value;
                const to = document.getElementById('attSlipToDate').value;
                if (!StorageModule.state.employees.length) return Utils.toast('No employees registered!', true);
                PrintModule.printAllEmployeesAttendanceSlips(from, to);
            });

            document.getElementById('btnPrintTotalAttRegister').addEventListener('click', () => {
                const m = document.getElementById('attTotalMonthInput').value || Utils.currentMonthISO();
                PrintModule.printTotalAttendanceRegister(m);
            });
        },

        switchSubView(viewName) {
            this.subView = viewName;
            ['daily', 'empSlip', 'totalReg'].forEach(k => {
                const btn = document.getElementById(k === 'daily' ? 'attSubTabDaily' : (k === 'empSlip' ? 'attSubTabEmpSlip' : 'attSubTabTotalReg'));
                const sec = document.getElementById(k === 'daily' ? 'attViewDaily' : (k === 'empSlip' ? 'attViewEmpSlip' : 'attViewTotalReg'));
                if (k === viewName) {
                    btn.className = 'px-3 py-1.5 rounded-lg bg-blue-900 text-white font-extrabold';
                    sec.classList.remove('hidden');
                } else {
                    btn.className = 'px-3 py-1.5 rounded-lg text-slate-700 hover:bg-slate-200 font-extrabold';
                    sec.classList.add('hidden');
                }
            });
            if (viewName === 'empSlip') this.renderEmployeeSlipHistory();
            if (viewName === 'totalReg') this.renderTotalRegister();
        },

        openEmployeeAttendanceSlipView(empId) {
            this.switchSubView('empSlip');
            const sel = document.getElementById('attSlipEmpSelect');
            if (sel) sel.value = empId;
            this.renderEmployeeSlipHistory();
        },

        getEmployeeAttendanceSummary(emp, fromDate, toDate) {
            const allDates = Object.keys(StorageModule.state.attendance || {})
                .filter(d => (!fromDate || d >= fromDate) && (!toDate || d <= toDate))
                .sort();
            const paidHrs = Utils.getShiftPaidHours();
            let pDays = 0, hdDays = 0, aDays = 0, otSec = 0, totalEarn = 0;
            const records = [];
            allDates.forEach(d => {
                const r = StorageModule.state.attendance[d]?.[emp.id];
                if (!r || r.status === 'Not Marked') return;
                if (r.status === 'P') pDays++;
                else if (r.status === 'HD') hdDays++;
                else aDays++;
                const base = r.status === 'P' ? emp.wage : (r.status === 'HD' ? emp.wage * 0.5 : 0);
                const ot = ((r.otSeconds || 0) / 3600) * (emp.wage / paidHrs) * (emp.otMult || 1);
                otSec += (r.otSeconds || 0);
                totalEarn += (base + ot);
                records.push({ date: d, status: r.status, inTime: r.inTime || '-', outTime: r.outTime || '-', otSeconds: r.otSeconds || 0, dayTotal: base + ot });
            });
            const paidDays = pDays + (hdDays * 0.5);
            return { pDays, hdDays, aDays, paidDays, otSec, totalEarn, records };
        },

        renderEmployeeSlipHistory() {
            const emps = StorageModule.state.employees;
            const sel = document.getElementById('attSlipEmpSelect');
            const prevVal = sel.value;
            sel.innerHTML = emps.map(e => `<option value="${e.id}">${Utils.esc(e.id)} — ${Utils.esc(e.name)} (${Utils.esc(e.role)})</option>`).join('');
            if (prevVal && emps.some(e => e.id === prevVal)) sel.value = prevVal;

            const empId = sel.value;
            const from = document.getElementById('attSlipFromDate').value;
            const to = document.getElementById('attSlipToDate').value;
            const emp = emps.find(e => e.id === empId);

            if (!emp) {
                document.getElementById('attEmpSlipSummaryCards').innerHTML = '';
                document.getElementById('attEmpSlipHistoryBody').innerHTML = `<tr><td colspan="7" class="p-6 text-center text-slate-400 font-bold">Pehle 2. Staff & KYC mein worker add karein.</td></tr>`;
                return;
            }

            const sum = this.getEmployeeAttendanceSummary(emp, from, to);
            document.getElementById('attEmpSlipSummaryCards').innerHTML = `
                <div class="bg-emerald-50 p-2.5 rounded-xl border border-emerald-200"><div class="text-[10px] font-bold text-emerald-700">Present (P)</div><div class="text-lg font-black text-emerald-950">${sum.pDays} Days</div></div>
                <div class="bg-amber-50 p-2.5 rounded-xl border border-amber-200"><div class="text-[10px] font-bold text-amber-700">Half Day (HD)</div><div class="text-lg font-black text-amber-950">${sum.hdDays} Days</div></div>
                <div class="bg-rose-50 p-2.5 rounded-xl border border-rose-200"><div class="text-[10px] font-bold text-rose-700">Absent (A)</div><div class="text-lg font-black text-rose-950">${sum.aDays} Days</div></div>
                <div class="bg-indigo-50 p-2.5 rounded-xl border border-indigo-200"><div class="text-[10px] font-bold text-indigo-700">Total Paid Days / OT</div><div class="text-sm font-black text-indigo-950">${sum.paidDays} Days • ${Utils.secondsToHMS(sum.otSec)}</div></div>
                <div class="bg-slate-900 text-white p-2.5 rounded-xl"><div class="text-[10px] font-bold text-sky-300">Total Earned</div><div class="text-base font-black text-amber-400">${Utils.inr(sum.totalEarn)}</div></div>
            `;

            document.getElementById('attEmpSlipHistoryBody').innerHTML = sum.records.map((r, idx) => {
                const stBadge = r.status === 'P' ? 'bg-emerald-100 text-emerald-900' : (r.status === 'HD' ? 'bg-amber-100 text-amber-900' : 'bg-rose-100 text-rose-900');
                return `
                    <tr class="hover:bg-slate-50">
                        <td class="p-2.5 font-bold">${idx + 1}</td>
                        <td class="p-2.5 font-black text-slate-900">${Utils.formatDateIN(r.date)}</td>
                        <td class="p-2.5"><span class="px-2.5 py-0.5 rounded-full font-black text-[11px] ${stBadge}">${r.status}</span></td>
                        <td class="p-2.5 font-semibold">${r.inTime}</td>
                        <td class="p-2.5 font-semibold">${r.outTime}</td>
                        <td class="p-2.5 font-mono font-bold text-indigo-700">${Utils.secondsToHMS(r.otSeconds)}</td>
                        <td class="p-2.5 text-right font-black text-slate-900">${Utils.inr(r.dayTotal)}</td>
                    </tr>
                `;
            }).join('') || `<tr><td colspan="7" class="p-6 text-center text-slate-400 font-bold">Is date range mein koi attendance entry nahi mili.</td></tr>`;
        },

        renderTotalRegister() {
            const monthISO = document.getElementById('attTotalMonthInput').value || Utils.currentMonthISO();
            const from = `${monthISO}-01`;
            const to = `${monthISO}-31`;
            const emps = StorageModule.state.employees;

            document.getElementById('attTotalRegBody').innerHTML = emps.map(emp => {
                const sum = this.getEmployeeAttendanceSummary(emp, from, to);
                return `
                    <tr class="hover:bg-slate-50">
                        <td class="p-2.5"><div class="font-black text-slate-900">${Utils.esc(emp.name)}</div><div class="text-[10px] font-mono text-slate-500">${Utils.esc(emp.id)}</div></td>
                        <td class="p-2.5 font-semibold text-slate-700">${Utils.esc(emp.role)}</td>
                        <td class="p-2.5 text-center font-black text-emerald-700">${sum.pDays}</td>
                        <td class="p-2.5 text-center font-black text-amber-700">${sum.hdDays}</td>
                        <td class="p-2.5 text-center font-black text-rose-700">${sum.aDays}</td>
                        <td class="p-2.5 text-center font-black text-blue-900">${sum.paidDays}</td>
                        <td class="p-2.5 text-center font-mono font-bold text-indigo-700">${Utils.secondsToHMS(sum.otSec)}</td>
                        <td class="p-2.5 text-right font-black text-slate-900">${Utils.inr(sum.totalEarn)}</td>
                        <td class="p-2.5 text-center">
                            <button type="button" onclick="PrintModule.printEmployeeAttendanceSlip('${emp.id}', '${from}', '${to}')" class="px-3 py-1 rounded-lg bg-blue-900 hover:bg-blue-950 text-white font-extrabold text-[11px]">🖨️ Print Slip</button>
                        </td>
                    </tr>
                `;
            }).join('') || `<tr><td colspan="9" class="p-6 text-center text-slate-400 font-bold">No employees registered.</td></tr>`;
        },

        render() {
            const dateStr = document.getElementById('attDateInput').value || Utils.todayISO();
            const dayLog = StorageModule.state.attendance[dateStr] || {};
            const emps = StorageModule.state.employees;
            const shift = Utils.getShiftConfig();
            const paidHrs = Utils.getShiftPaidHours();
            let pCount = 0, hdCount = 0, aCount = 0, totalWage = 0, totalOtSec = 0;

            document.getElementById('attTableBody').innerHTML = emps.map(emp => {
                const rec = dayLog[emp.id] || { status: 'Not Marked', inTime: shift.defaultIn, outTime: shift.defaultOut, otSeconds: 0 };
                if (rec.status === 'P') pCount++; else if (rec.status === 'HD') hdCount++; else if (rec.status === 'A') aCount++;
                const basePay = rec.status === 'P' ? emp.wage : (rec.status === 'HD' ? emp.wage * 0.5 : 0);
                const otPay = (rec.otSeconds / 3600) * (emp.wage / paidHrs) * (emp.otMult || 1);
                const dayEarning = basePay + otPay;
                totalWage += dayEarning; totalOtSec += (rec.otSeconds || 0);
                const btnClass = (st, bg) => rec.status === st ? `${bg} text-white shadow-xs` : 'bg-slate-100 text-slate-600 hover:bg-slate-200';
                return `
                    <tr class="hover:bg-slate-50/90">
                        <td class="p-3"><div class="font-black text-slate-900">${Utils.esc(emp.name)}</div><div class="text-[11px] text-slate-500 font-semibold">${Utils.esc(emp.id)} • ${Utils.esc(emp.role)}</div></td>
                        <td class="p-3 font-extrabold text-slate-700">${Utils.inr(emp.wage)}</td>
                        <td class="p-3"><div class="inline-flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
                            <button type="button" onclick="AttendanceModule.setStatus('${emp.id}','P')" class="px-2.5 py-1 rounded-lg font-black text-[11px] ${btnClass('P','bg-emerald-600')}">P</button>
                            <button type="button" onclick="AttendanceModule.setStatus('${emp.id}','HD')" class="px-2.5 py-1 rounded-lg font-black text-[11px] ${btnClass('HD','bg-amber-500')}">HD</button>
                            <button type="button" onclick="AttendanceModule.setStatus('${emp.id}','A')" class="px-2.5 py-1 rounded-lg font-black text-[11px] ${btnClass('A','bg-rose-600')}">A</button>
                            ${rec.status === 'Not Marked' ? '<span class="px-1.5 text-[10px] font-bold text-slate-400">Unmarked</span>' : ''}
                        </div></td>
                        <td class="p-3"><input type="time" value="${rec.inTime || shift.defaultIn}" onchange="AttendanceModule.updateTime('${emp.id}', this.value, null)" class="px-2 py-1 rounded-lg border border-slate-300 font-bold"></td>
                        <td class="p-3"><input type="time" value="${rec.outTime || shift.defaultOut}" onchange="AttendanceModule.updateTime('${emp.id}', null, this.value)" class="px-2 py-1 rounded-lg border border-slate-300 font-bold"></td>
                        <td class="p-3 font-mono font-extrabold text-indigo-700">${Utils.secondsToHMS(rec.otSeconds)}</td>
                        <td class="p-3 text-right font-black text-slate-900">${Utils.inr(dayEarning)}</td>
                        <td class="p-3 text-center">
                            <button type="button" onclick="PrintModule.printEmployeeAttendanceSlip('${emp.id}', '${dateStr.slice(0,7)}-01', '${dateStr}')" class="px-2.5 py-1 rounded-lg bg-blue-50 hover:bg-blue-100 text-blue-900 font-extrabold text-[11px]" title="Print Employee Attendance Slip">🧾 Slip</button>
                        </td>
                    </tr>`;
            }).join('') || `<tr><td colspan="8" class="p-6 text-center text-slate-400 font-bold">Abhi koi worker registered nahi hai. <b>2. Staff & KYC</b> mein jaakar worker jodein.</td></tr>`;

            document.getElementById('attDailyStats').innerHTML = `
                <div class="bg-white/95 p-3 rounded-2xl border border-slate-200"><div class="text-[11px] font-bold text-slate-500">Total Staff</div><div class="text-xl font-black text-slate-900">${emps.length}</div></div>
                <div class="bg-emerald-50 p-3 rounded-2xl border border-emerald-200"><div class="text-[11px] font-bold text-emerald-700">Present (P)</div><div class="text-xl font-black text-emerald-900">${pCount}</div></div>
                <div class="bg-amber-50 p-3 rounded-2xl border border-amber-200"><div class="text-[11px] font-bold text-amber-700">Half Day (HD)</div><div class="text-xl font-black text-amber-900">${hdCount}</div></div>
                <div class="bg-rose-50 p-3 rounded-2xl border border-rose-200"><div class="text-[11px] font-bold text-rose-700">Absent (A)</div><div class="text-xl font-black text-rose-900">${aCount}</div></div>
                <div class="bg-gradient-to-r from-blue-950 to-indigo-950 text-white p-3 rounded-2xl"><div class="text-[11px] font-bold text-sky-300">Day Wage + OT (${Utils.secondsToHMS(totalOtSec)})</div><div class="text-lg font-black text-amber-400">${Utils.inr(totalWage)}</div></div>
            `;
            this.renderEmployeeSlipHistory();
            this.renderTotalRegister();
        },
        setStatus(empId, status) {
            const d = document.getElementById('attDateInput').value || Utils.todayISO();
            const shift = Utils.getShiftConfig();
            if (!StorageModule.state.attendance[d]) StorageModule.state.attendance[d] = {};
            const prev = StorageModule.state.attendance[d][empId] || { inTime: shift.defaultIn, outTime: shift.defaultOut, otSeconds: 0 };
            StorageModule.state.attendance[d][empId] = { ...prev, status, otSeconds: Utils.calcOtSeconds(prev.inTime, prev.outTime) };
            StorageModule.save(true); this.render(); DashboardModule.render();
        },
        updateTime(empId, newIn, newOut) {
            const d = document.getElementById('attDateInput').value || Utils.todayISO();
            const shift = Utils.getShiftConfig();
            if (!StorageModule.state.attendance[d]) StorageModule.state.attendance[d] = {};
            const prev = StorageModule.state.attendance[d][empId] || { status: 'P', inTime: shift.defaultIn, outTime: shift.defaultOut, otSeconds: 0 };
            const inTime = newIn !== null ? newIn : prev.inTime;
            const outTime = newOut !== null ? newOut : prev.outTime;
            const nextStatus = (prev.status === 'A' || prev.status === 'Not Marked') ? 'P' : prev.status;
            StorageModule.state.attendance[d][empId] = { ...prev, status: nextStatus, inTime, outTime, otSeconds: Utils.calcOtSeconds(inTime, outTime) };
            StorageModule.save(true); this.render(); DashboardModule.render();
        }
    };

    /* ==================== 4. STAFF & KYC MODULE ==================== */
    const StaffModule = {
        tempPhoto: '',
        init() {
            document.getElementById('staffSearchInput').addEventListener('input', () => this.render());
            document.getElementById('btnOpenAddEmp').addEventListener('click', () => this.openModal());
            document.getElementById('btnCloseEmpModal').addEventListener('click', () => this.closeModal());
            document.getElementById('btnCancelEmpModal').addEventListener('click', () => this.closeModal());

            document.getElementById('empPhotoFile').addEventListener('change', async (e) => {
                const file = e.target.files?.[0]; if (!file) return;
                this.tempPhoto = await Utils.readImageFile(file, 320);
                const prev = document.getElementById('empPhotoPreview');
                prev.src = this.tempPhoto; prev.classList.remove('hidden');
            });

            document.getElementById('employeeForm').addEventListener('submit', (e) => {
                e.preventDefault();
                const origId = document.getElementById('empEditOrigId').value;
                const customId = (document.getElementById('empCustomIdInput').value || '').trim().toUpperCase();
                if (!customId) return Utils.toast('Employee ID required!', true);

                const payload = {
                    id: customId,
                    status: document.getElementById('empStatusInput').value || 'Active',
                    name: document.getElementById('empNameInput').value.trim(),
                    fatherName: document.getElementById('empFatherInput').value.trim(),
                    dob: document.getElementById('empDobInput').value,
                    gender: document.getElementById('empGenderInput').value,
                    mobile: document.getElementById('empMobileInput').value.trim(),
                    altMobile: document.getElementById('empAltMobileInput').value.trim(),
                    blood: document.getElementById('empBloodInput').value.trim().toUpperCase(),
                    emergencyName: document.getElementById('empEmergNameInput').value.trim(),
                    emergencyMobile: document.getElementById('empEmergMobileInput').value.trim(),
                    role: document.getElementById('empRoleInput').value.trim(),
                    department: document.getElementById('empDeptInput').value.trim(),
                    joinDate: document.getElementById('empJoinDateInput').value,
                    wage: Number(document.getElementById('empWageInput').value) || 600,
                    otMult: Number(document.getElementById('empOtMultInput').value) || 1,
                    pfNo: document.getElementById('empPfInput').value.trim(),
                    aadhaar: document.getElementById('empAadhaarInput').value.trim(),
                    pan: document.getElementById('empPanInput').value.trim().toUpperCase(),
                    upiId: document.getElementById('empUpiInput').value.trim(),
                    bankName: document.getElementById('empBankNameInput').value.trim(),
                    bankAc: document.getElementById('empBankAcInput').value.trim(),
                    ifsc: document.getElementById('empIfscInput').value.trim().toUpperCase(),
                    bank: [document.getElementById('empBankNameInput').value.trim(), document.getElementById('empBankAcInput').value.trim(), document.getElementById('empUpiInput').value.trim()].filter(Boolean).join(' | '),
                    address: document.getElementById('empAddressInput').value.trim(),
                    photo: this.tempPhoto
                };
                if (origId) {
                    const idx = StorageModule.state.employees.findIndex(x => x.id === origId);
                    if (idx >= 0) StorageModule.state.employees[idx] = payload;
                    Utils.toast('Worker KYC updated!');
                } else {
                    if (StorageModule.state.employees.some(x => x.id === customId)) {
                        return Utils.toast(`Employee ID ${customId} pehle se maujood hai!`, true);
                    }
                    StorageModule.state.employees.push(payload);
                    StorageModule.state.counters.emp = (StorageModule.state.counters.emp || 0) + 1;
                    Utils.toast(`Worker ${customId} saved permanently!`);
                }
                StorageModule.save(true); this.closeModal(); App.refreshAll();
            });
        },
        openModal(empId = null) {
            const modal = document.getElementById('employeeModal');
            const prev = document.getElementById('empPhotoPreview');
            if (empId) {
                const emp = StorageModule.state.employees.find(e => e.id === empId);
                if (!emp) return;
                document.getElementById('empModalTitle').textContent = `✎ Edit Worker KYC: ${emp.name}`;
                document.getElementById('empEditOrigId').value = emp.id;
                document.getElementById('empCustomIdInput').value = emp.id;
                document.getElementById('empStatusInput').value = emp.status || 'Active';
                document.getElementById('empNameInput').value = emp.name || '';
                document.getElementById('empFatherInput').value = emp.fatherName || '';
                document.getElementById('empDobInput').value = emp.dob || '';
                document.getElementById('empGenderInput').value = emp.gender || 'Male';
                document.getElementById('empMobileInput').value = emp.mobile || '';
                document.getElementById('empAltMobileInput').value = emp.altMobile || '';
                document.getElementById('empBloodInput').value = emp.blood || '';
                document.getElementById('empEmergNameInput').value = emp.emergencyName || '';
                document.getElementById('empEmergMobileInput').value = emp.emergencyMobile || '';
                document.getElementById('empRoleInput').value = emp.role || '';
                document.getElementById('empDeptInput').value = emp.department || '';
                document.getElementById('empJoinDateInput').value = emp.joinDate || '';
                document.getElementById('empWageInput').value = emp.wage || 700;
                document.getElementById('empOtMultInput').value = emp.otMult || 1;
                document.getElementById('empPfInput').value = emp.pfNo || '';
                document.getElementById('empAadhaarInput').value = emp.aadhaar || '';
                document.getElementById('empPanInput').value = emp.pan || '';
                document.getElementById('empUpiInput').value = emp.upiId || '';
                document.getElementById('empBankNameInput').value = emp.bankName || '';
                document.getElementById('empBankAcInput').value = emp.bankAc || '';
                document.getElementById('empIfscInput').value = emp.ifsc || '';
                document.getElementById('empAddressInput').value = emp.address || '';
                this.tempPhoto = emp.photo || '';
                if (this.tempPhoto) { prev.src = this.tempPhoto; prev.classList.remove('hidden'); } else prev.classList.add('hidden');
            } else {
                document.getElementById('empModalTitle').textContent = '👷 Complete Staff HR & KYC Registration Form';
                document.getElementById('empEditOrigId').value = '';
                document.getElementById('employeeForm').reset();
                document.getElementById('empCustomIdInput').value = StorageModule.peekNextId('emp');
                document.getElementById('empWageInput').value = 700;
                document.getElementById('empJoinDateInput').value = Utils.todayISO();
                this.tempPhoto = ''; prev.classList.add('hidden');
            }
            modal.classList.remove('hidden');
        },
        closeModal() { document.getElementById('employeeModal').classList.add('hidden'); },
        deleteEmp(empId) {
            Utils.confirm('Delete Worker?', 'Remove this worker permanently?', () => {
                StorageModule.state.employees = StorageModule.state.employees.filter(e => e.id !== empId);
                StorageModule.save(true); App.refreshAll(); Utils.toast('Worker removed.');
            });
        },
        render() {
            const q = (document.getElementById('staffSearchInput').value || '').toLowerCase();
            const list = StorageModule.state.employees.filter(e =>
                e.name.toLowerCase().includes(q) || e.role.toLowerCase().includes(q) || (e.mobile || '').includes(q) || e.id.toLowerCase().includes(q)
            );
            document.getElementById('staffCardsGrid').innerHTML = list.map(emp => `
                <div class="bg-white/95 rounded-2xl border border-slate-200 p-4 shadow-xs flex flex-col justify-between space-y-3 text-xs hover:border-blue-300 transition">
                    <div class="flex items-start gap-3">
                        <div class="w-14 h-14 rounded-2xl bg-gradient-to-br from-blue-800 to-indigo-900 text-white font-black text-lg flex items-center justify-center overflow-hidden shrink-0">
                            ${emp.photo ? `<img src="${emp.photo}" class="w-full h-full object-cover">` : Utils.esc(emp.name.slice(0, 2).toUpperCase())}
                        </div>
                        <div class="min-w-0 flex-1">
                            <div class="flex items-center justify-between gap-1">
                                <span class="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-mono font-bold text-[10px]">${Utils.esc(emp.id)}</span>
                                <span class="px-2 py-0.5 rounded-md bg-emerald-100 text-emerald-900 font-black">${Utils.inr(emp.wage)}/day</span>
                            </div>
                            <h3 class="text-sm font-black text-slate-900 truncate mt-1">${Utils.esc(emp.name)}</h3>
                            <p class="text-blue-800 font-bold">${Utils.esc(emp.role)}</p>
                        </div>
                    </div>
                    <div class="bg-slate-50 rounded-xl p-2.5 space-y-1 text-[11px] text-slate-600 border border-slate-100">
                        <div>📱 <b>Mobile:</b> ${Utils.esc(emp.mobile || '-')} | 🩸 <b>Blood:</b> <span class="text-rose-700 font-extrabold">${Utils.esc(emp.blood || '-')}</span></div>
                        ${emp.fatherName ? `<div>👨 <b>Father:</b> ${Utils.esc(emp.fatherName)} ${emp.dob ? `• DOB: ${Utils.formatDateIN(emp.dob)}` : ''}</div>` : ''}
                        <div>🪪 <b>Aadhaar:</b> ${Utils.esc(emp.aadhaar || '-')} ${emp.pan ? `| <b>PAN:</b> ${Utils.esc(emp.pan)}` : ''}</div>
                        <div>🏦 <b>Bank/UPI:</b> ${Utils.esc(emp.bankName ? `${emp.bankName} (${emp.bankAc || '-'})` : (emp.bank || '-'))} ${emp.upiId ? `• UPI: ${Utils.esc(emp.upiId)}` : ''}</div>
                        ${emp.address ? `<div class="truncate">📍 <b>Address:</b> ${Utils.esc(emp.address)}</div>` : ''}
                    </div>
                    <div class="flex flex-wrap gap-1.5 pt-1">
                        <button type="button" onclick="StaffModule.openModal('${emp.id}')" class="flex-1 py-1.5 rounded-xl bg-blue-50 hover:bg-blue-100 text-blue-900 font-extrabold">✎ KYC</button>
                        <button type="button" onclick="PrintModule.printEmployeeAttendanceSlip('${emp.id}', '${Utils.currentMonthISO()}-01', '${Utils.todayISO()}')" class="flex-1 py-1.5 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-900 font-extrabold">🧾 Att. Slip</button>
                        <button type="button" onclick="PrintModule.printEmployeeIdCard('${emp.id}')" class="flex-1 py-1.5 rounded-xl bg-amber-50 hover:bg-amber-100 text-amber-900 font-extrabold">🪪 ID</button>
                        <button type="button" onclick="StaffModule.deleteEmp('${emp.id}')" class="px-2.5 py-1.5 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 font-extrabold">🗑</button>
                    </div>
                </div>`).join('') || `<div class="col-span-full bg-white/90 rounded-2xl p-8 text-center text-slate-400 font-bold">Abhi koi worker registered nahi hai. "+ Add New Worker" par click karein.</div>`;
        }
    };

    /* ==================== 5. PAYROLL MODULE ==================== */
    const PayrollModule = {
        init() {
            const mInp = document.getElementById('payrollMonthInput');
            mInp.value = Utils.currentMonthISO();
            mInp.addEventListener('change', () => this.render());
            document.getElementById('advDateInput').value = Utils.todayISO();
            document.getElementById('btnPrintAllPayrollA4').addEventListener('click', () => PrintModule.printMonthlyPayrollReport(mInp.value || Utils.currentMonthISO()));
            document.getElementById('advanceEntryForm').addEventListener('submit', (e) => {
                e.preventDefault();
                const empId = document.getElementById('advEmpSelect').value;
                const amount = Number(document.getElementById('advAmountInput').value) || 0;
                if (!empId || amount <= 0) return;
                StorageModule.state.advances.unshift({
                    id: Utils.uid('ADV'), empId,
                    date: document.getElementById('advDateInput').value || Utils.todayISO(),
                    type: document.getElementById('advTypeSelect').value,
                    amount, note: document.getElementById('advNoteInput').value.trim()
                });
                StorageModule.save(true);
                document.getElementById('advAmountInput').value = '';
                document.getElementById('advNoteInput').value = '';
                this.render(); DashboardModule.render(); Utils.toast('Entry saved!');
            });
        },
        calcMonthlyForEmployee(emp, monthISO) {
            let pDays = 0, hdDays = 0, otSec = 0;
            const paidHrs = Utils.getShiftPaidHours();
            Object.entries(StorageModule.state.attendance).forEach(([dateKey, dayMap]) => {
                if (dateKey.startsWith(monthISO) && dayMap[emp.id]) {
                    const r = dayMap[emp.id];
                    if (r.status === 'P') pDays++; else if (r.status === 'HD') hdDays++;
                    otSec += (r.otSeconds || 0);
                }
            });
            const baseWage = (pDays * emp.wage) + (hdDays * emp.wage * 0.5);
            const otWage = (otSec / 3600) * (emp.wage / paidHrs) * (emp.otMult || 1);
            let deductions = 0, bonuses = 0;
            StorageModule.state.advances.forEach(a => {
                if (a.empId === emp.id && a.date.startsWith(monthISO)) {
                    if (a.type === 'Bonus') bonuses += Number(a.amount) || 0;
                    else deductions += Number(a.amount) || 0;
                }
            });
            const gross = baseWage + otWage + bonuses;
            return { pDays, hdDays, otSec, baseWage, otWage, bonuses, gross, deductions, netPayable: gross - deductions };
        },
        render() {
            const monthISO = document.getElementById('payrollMonthInput').value || Utils.currentMonthISO();
            const emps = StorageModule.state.employees;
            document.getElementById('advEmpSelect').innerHTML = emps.map(e => `<option value="${e.id}">${Utils.esc(e.id)} — ${Utils.esc(e.name)}</option>`).join('');
            document.getElementById('payrollTableBody').innerHTML = emps.map(emp => {
                const c = this.calcMonthlyForEmployee(emp, monthISO);
                return `<tr class="hover:bg-slate-50">
                    <td class="p-3"><div class="font-black text-slate-900">${Utils.esc(emp.name)}</div><div class="text-[11px] text-slate-500">${Utils.esc(emp.id)} • ${Utils.esc(emp.role)} • ${Utils.inr(emp.wage)}/day</div></td>
                    <td class="p-3 font-bold">${c.pDays} P / ${c.hdDays} HD</td>
                    <td class="p-3 font-mono font-bold text-indigo-700">${Utils.secondsToHMS(c.otSec)}</td>
                    <td class="p-3 text-right font-extrabold text-slate-800">${Utils.inr(c.gross)}</td>
                    <td class="p-3 text-right font-extrabold text-rose-600">-${Utils.inr(c.deductions)}</td>
                    <td class="p-3 text-right font-black text-emerald-700">${Utils.inr(c.netPayable)}</td>
                    <td class="p-3 text-center">
                        <div class="inline-flex gap-1">
                            <button type="button" onclick="PrintModule.printEmployeeAttendanceSlip('${emp.id}', '${monthISO}-01', '${monthISO}-31')" class="px-2.5 py-1.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-extrabold text-[11px]">📅 Att. Slip</button>
                            <button type="button" onclick="PrintModule.printSalarySlip('${emp.id}', '${monthISO}')" class="px-2.5 py-1.5 rounded-xl bg-blue-900 hover:bg-blue-950 text-white font-extrabold text-[11px]">💳 Salary Slip</button>
                        </div>
                    </td>
                </tr>`;
            }).join('') || `<tr><td colspan="7" class="p-6 text-center text-slate-400 font-bold">No employees available.</td></tr>`;
        }
    };

    /* ==================== 6. REPORTS MODULE ==================== */
    const ReportsModule = {
        init() {
            document.getElementById('repAllMonthInput').value = Utils.currentMonthISO();
            document.getElementById('repFromDate').value = `${Utils.currentMonthISO()}-01`;
            document.getElementById('repToDate').value = Utils.todayISO();
            document.getElementById('btnGenAllEmpReport').addEventListener('click', () => PrintModule.printMonthlyPayrollReport(document.getElementById('repAllMonthInput').value || Utils.currentMonthISO()));
            document.getElementById('btnGenSingleEmpReport').addEventListener('click', () => {
                const empId = document.getElementById('repSingleEmpSelect').value;
                if (empId) PrintModule.printEmployeeAttendanceSlip(empId, document.getElementById('repFromDate').value, document.getElementById('repToDate').value);
            });
            document.getElementById('btnGenIdCard').addEventListener('click', () => {
                const empId = document.getElementById('repIdCardEmpSelect').value;
                if (empId) PrintModule.printEmployeeIdCard(empId);
            });
        },
        render() {
            const opts = StorageModule.state.employees.map(e => `<option value="${e.id}">${Utils.esc(e.id)} — ${Utils.esc(e.name)}</option>`).join('');
            document.getElementById('repSingleEmpSelect').innerHTML = opts;
            document.getElementById('repIdCardEmpSelect').innerHTML = opts;
        }
    };

    /* ==================== 7. BUSINESS PROFILE MODULE ==================== */
    const BusinessModule = {
        init() {
            this.populateForm();
            document.getElementById('bizLogoFile').addEventListener('change', async (e) => {
                const f = e.target.files?.[0]; if (!f) return;
                StorageModule.state.business.logo = await Utils.readImageFile(f, 300);
                StorageModule.save(true); this.populateForm(); this.renderHeader(); Utils.toast('Logo saved!');
            });
            document.getElementById('btnRemoveBizLogo').addEventListener('click', () => {
                StorageModule.state.business.logo = ''; StorageModule.save(true); this.populateForm(); this.renderHeader();
            });
            document.getElementById('bizSignFile').addEventListener('change', async (e) => {
                const f = e.target.files?.[0]; if (!f) return;
                StorageModule.state.business.signature = await Utils.readImageFile(f, 400);
                StorageModule.save(true); this.populateForm(); Utils.toast('Signature saved!');
            });
            document.getElementById('btnRemoveBizSign').addEventListener('click', () => {
                StorageModule.state.business.signature = ''; StorageModule.save(true); this.populateForm();
            });
            document.getElementById('businessProfileForm').addEventListener('submit', (e) => {
                e.preventDefault();
                const b = StorageModule.state.business;
                b.name = document.getElementById('bizNameInput').value.trim() || 'HINDUSTAN FABRICATION';
                b.tagline = document.getElementById('bizTaglineInput').value.trim();
                b.mobile = document.getElementById('bizMobileInput').value.trim();
                b.email = document.getElementById('bizEmailInput').value.trim();
                b.gstin = document.getElementById('bizGstinInput').value.trim().toUpperCase();
                b.website = document.getElementById('bizWebsiteInput').value.trim();
                b.address = document.getElementById('bizAddressInput').value.trim();
                b.bankDetails = document.getElementById('bizBankInput').value.trim();
                StorageModule.save(true); this.renderHeader(); Utils.toast('Business profile saved permanently!');
            });
            document.getElementById('btnExportBackup').addEventListener('click', () => {
                const blob = new Blob([JSON.stringify(StorageModule.state, null, 2)], { type: 'application/json' });
                const a = document.createElement('a');
                a.href = URL.createObjectURL(blob);
                a.download = `Hindustan_Fabrication_Backup_${Utils.todayISO()}.json`;
                a.click();
                Utils.toast('Backup JSON downloaded!');
            });
            document.getElementById('importBackupFile').addEventListener('change', (e) => {
                const file = e.target.files?.[0]; if (!file) return;
                const reader = new FileReader();
                reader.onload = (ev) => {
                    try {
                        const parsed = JSON.parse(ev.target.result);
                        if (!parsed.business || !parsed.employees) throw new Error('Invalid');
                        StorageModule.state = parsed;
                        StorageModule.save(true); App.refreshAll(); this.populateForm(); Utils.toast('Backup restored!');
                    } catch (err) { Utils.toast('Invalid backup file!', true); }
                };
                reader.readAsText(file);
            });
        },
        populateForm() {
            const b = StorageModule.state.business;
            document.getElementById('bizNameInput').value = b.name || '';
            document.getElementById('bizTaglineInput').value = b.tagline || '';
            document.getElementById('bizMobileInput').value = b.mobile || '';
            document.getElementById('bizEmailInput').value = b.email || '';
            document.getElementById('bizGstinInput').value = b.gstin || '';
            document.getElementById('bizWebsiteInput').value = b.website || '';
            document.getElementById('bizAddressInput').value = b.address || '';
            document.getElementById('bizBankInput').value = b.bankDetails || '';
            const lp = document.getElementById('bizLogoPreview');
            const activeLogo = (!b.logo || b.logo === 'DEFAULT_HF_LOGO') ? DEFAULT_HF_LOGO_SVG : b.logo;
            lp.src = activeLogo; lp.classList.remove('hidden');
            const sp = document.getElementById('bizSignPreview');
            if (b.signature) { sp.src = b.signature; sp.classList.remove('hidden'); } else sp.classList.add('hidden');
        },
        renderHeader() {
            const biz = StorageModule.state.business;
            document.getElementById('hdrCompanyName').textContent = biz.name || 'HINDUSTAN FABRICATION';
            const logoImg = document.getElementById('hdrLogoImg'), logoFb = document.getElementById('hdrLogoFallback');
            if (biz.logo && biz.logo !== 'DEFAULT_HF_LOGO') {
                logoImg.src = biz.logo; logoImg.classList.remove('hidden'); logoFb.classList.add('hidden');
            } else {
                logoImg.classList.add('hidden'); logoFb.classList.remove('hidden');
            }
            const gCfg = StorageModule.state.settings.gstEmailConfig || {};
            const metaParts = [biz.address];
            if (biz.mobile) metaParts.push(`Mob: ${biz.mobile}`);
            if (gCfg.gstHeader !== false && biz.gstin) metaParts.push(`GSTIN: ${biz.gstin}`);
            if (gCfg.emailHeader !== false && biz.email) metaParts.push(`Email: ${biz.email}`);
            document.getElementById('hdrCompanySub').textContent = metaParts.filter(Boolean).join(' • ');
        }
    };

    /* ==================== 8. QUOTATIONS MODULE ==================== */
    const QuotationsModule = {
        activeStatusFilter: 'ALL',
        init() {
            document.getElementById('qDate').value = Utils.todayISO();
            this.resetForm();
            document.getElementById('btnResetQuoteForm').addEventListener('click', () => this.resetForm());
            document.getElementById('btnAddQuoteItem').addEventListener('click', () => this.addItemRow());
            document.getElementById('qDiscount').addEventListener('input', () => this.recalcFormTotal());
            document.getElementById('qGstRate').addEventListener('change', () => this.recalcFormTotal());
            document.getElementById('quoteSearchInput').addEventListener('input', () => this.renderList());

            document.getElementById('quotationForm').addEventListener('submit', (e) => {
                e.preventDefault();
                const items = this.collectItems();
                if (!items.length) return Utils.toast('Add at least one work item!', true);
                const editId = document.getElementById('quoteEditId').value;
                const customNo = (document.getElementById('qCustomNo').value || '').trim().toUpperCase();
                const payload = {
                    id: customNo || StorageModule.peekNextId('quote'),
                    date: document.getElementById('qDate').value || Utils.todayISO(),
                    clientName: document.getElementById('qClientName').value.trim(),
                    clientMobile: document.getElementById('qClientMobile').value.trim(),
                    clientAddress: document.getElementById('qClientAddress').value.trim(),
                    subject: document.getElementById('qSubject').value.trim(),
                    status: document.getElementById('qStatus').value,
                    discount: Number(document.getElementById('qDiscount').value) || 0,
                    gstRate: Number(document.getElementById('qGstRate').value) || 0,
                    terms: document.getElementById('qTerms').value.trim(),
                    items
                };
                if (editId) {
                    const idx = StorageModule.state.quotations.findIndex(q => q.id === editId);
                    if (idx >= 0) StorageModule.state.quotations[idx] = payload;
                } else {
                    StorageModule.state.quotations.unshift(payload);
                    StorageModule.state.counters.quote = (StorageModule.state.counters.quote || 0) + 1;
                }
                StorageModule.save(true); this.resetForm(); this.renderList(); DashboardModule.render(); Utils.toast('Quotation saved!');
            });
        },
        resetForm() {
            document.getElementById('quotationForm').reset();
            document.getElementById('quoteEditId').value = '';
            document.getElementById('qCustomNo').value = StorageModule.peekNextId('quote');
            document.getElementById('qDate').value = Utils.todayISO();
            document.getElementById('quoteFormHeading').textContent = '📐 Create New Fabrication Quotation / Estimate';
            document.getElementById('quoteItemsBody').innerHTML = '';
            this.addItemRow({ desc: 'MS Fabrication & Erection Work', spec: 'Heavy Duty', qty: 1, unit: 'Job', rate: 0 });
        },
        addItemRow(item = { desc: '', spec: '', qty: 1, unit: 'Sq.Ft', rate: 0 }) {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td class="p-1.5"><input type="text" class="qi-desc w-full px-2 py-1.5 rounded-lg border border-slate-300 font-semibold" value="${Utils.esc(item.desc)}" required></td>
                <td class="p-1.5"><input type="text" class="qi-spec w-full px-2 py-1.5 rounded-lg border border-slate-300" value="${Utils.esc(item.spec)}"></td>
                <td class="p-1.5"><input type="number" step="0.01" class="qi-qty w-full px-2 py-1.5 rounded-lg border border-slate-300 font-bold" value="${item.qty}" min="0.01"></td>
                <td class="p-1.5"><select class="qi-unit w-full px-1.5 py-1.5 rounded-lg border border-slate-300 font-bold bg-white">${['Sq.Ft','Kg','Nos','Rft','Ton','Job'].map(u=>`<option value="${u}" ${item.unit===u?'selected':''}>${u}</option>`).join('')}</select></td>
                <td class="p-1.5"><input type="number" step="0.01" class="qi-rate w-full px-2 py-1.5 rounded-lg border border-slate-300 font-bold" value="${item.rate}" min="0"></td>
                <td class="p-1.5 text-right font-black text-slate-800 qi-total">₹0.00</td>
                <td class="p-1.5 text-center"><button type="button" class="text-rose-600 font-black px-1.5 py-1">✕</button></td>`;
            tr.querySelector('button').onclick = () => { tr.remove(); this.recalcFormTotal(); };
            tr.querySelectorAll('input').forEach(inp => inp.addEventListener('input', () => this.recalcFormTotal()));
            document.getElementById('quoteItemsBody').appendChild(tr); this.recalcFormTotal();
        },
        collectItems() {
            return Array.from(document.querySelectorAll('#quoteItemsBody tr')).map(tr => ({
                desc: tr.querySelector('.qi-desc').value.trim(), spec: tr.querySelector('.qi-spec').value.trim(),
                qty: Number(tr.querySelector('.qi-qty').value) || 0, unit: tr.querySelector('.qi-unit').value, rate: Number(tr.querySelector('.qi-rate').value) || 0
            })).filter(i => i.desc);
        },
        calcTotals(q) {
            const sub = (q.items || []).reduce((s, it) => s + (it.qty * it.rate), 0);
            const afterDisc = Math.max(0, sub - (Number(q.discount) || 0));
            const gstAmt = afterDisc * ((Number(q.gstRate) || 0) / 100);
            return { sub, afterDisc, gstAmt, grand: afterDisc + gstAmt };
        },
        recalcFormTotal() {
            let sub = 0;
            document.querySelectorAll('#quoteItemsBody tr').forEach(tr => {
                const amt = (Number(tr.querySelector('.qi-qty').value) || 0) * (Number(tr.querySelector('.qi-rate').value) || 0);
                sub += amt; tr.querySelector('.qi-total').textContent = Utils.inr(amt);
            });
            const taxable = Math.max(0, sub - (Number(document.getElementById('qDiscount').value) || 0));
            document.getElementById('qGrandTotalDisplay').textContent = Utils.inr(taxable + (taxable * (Number(document.getElementById('qGstRate').value) || 0) / 100));
        },
        editQuote(id) {
            const q = StorageModule.state.quotations.find(x => x.id === id); if (!q) return;
            document.getElementById('quoteEditId').value = q.id;
            document.getElementById('qCustomNo').value = q.id;
            document.getElementById('quoteFormHeading').textContent = `✎ Editing Quotation: ${q.id}`;
            document.getElementById('qClientName').value = q.clientName; document.getElementById('qClientMobile').value = q.clientMobile || '';
            document.getElementById('qDate').value = q.date; document.getElementById('qStatus').value = q.status;
            document.getElementById('qClientAddress').value = q.clientAddress || ''; document.getElementById('qSubject').value = q.subject || '';
            document.getElementById('qDiscount').value = q.discount || 0; document.getElementById('qGstRate').value = q.gstRate ?? 18;
            document.getElementById('qTerms').value = q.terms || '';
            document.getElementById('quoteItemsBody').innerHTML = '';
            (q.items || []).forEach(it => this.addItemRow(it));
            window.scrollTo({ top: 0, behavior: 'smooth' });
        },
        changeStatus(id, newStatus) {
            const q = StorageModule.state.quotations.find(x => x.id === id); if (!q) return;
            q.status = newStatus; StorageModule.save(true); this.renderList(); DashboardModule.render();
        },
        convertToInvoice(id) {
            const q = StorageModule.state.quotations.find(x => x.id === id); if (!q) return;
            const invId = StorageModule.peekNextId('invoice');
            StorageModule.state.invoices.unshift({
                id: invId, quoteRef: q.id, date: Utils.todayISO(), clientName: q.clientName,
                clientMobile: q.clientMobile || '', clientGstin: '', clientAddress: q.clientAddress || '',
                payStatus: 'Unpaid', paidAmount: 0, notes: `Converted from Quotation ${q.id}`,
                discount: q.discount || 0, gstRate: q.gstRate ?? 18, items: (q.items || []).map(it => ({ ...it }))
            });
            StorageModule.state.counters.invoice = (StorageModule.state.counters.invoice || 0) + 1;
            q.status = 'Approved'; StorageModule.save(true); InvoicesModule.renderList(); InvoicesModule.resetForm(); DashboardModule.render();
            Utils.toast(`Converted to Tax Invoice ${invId}!`); PrintModule.printTaxInvoice(invId);
        },
        deleteQuote(id) {
            Utils.confirm('Delete Quotation?', `Delete ${id} permanently?`, () => {
                StorageModule.state.quotations = StorageModule.state.quotations.filter(q => q.id !== id);
                StorageModule.save(true); this.renderList(); DashboardModule.render();
            });
        },
        renderList() {
            const all = StorageModule.state.quotations;
            const tabs = [
                { key: 'ALL', label: `All (${all.length})` },
                { key: 'Pending', label: `⏳ Pending (${all.filter(q=>q.status==='Pending').length})` },
                { key: 'Approved', label: `✅ Approved (${all.filter(q=>q.status==='Approved').length})` },
                { key: 'Work Completed', label: `🏁 Completed (${all.filter(q=>q.status==='Work Completed').length})` },
                { key: 'Rejected', label: `❌ Rejected (${all.filter(q=>q.status==='Rejected').length})` }
            ];
            document.getElementById('quoteStatusFilterBar').innerHTML = tabs.map(t => `<button type="button" onclick="QuotationsModule.activeStatusFilter='${t.key}'; QuotationsModule.renderList();" class="px-3 py-1.5 rounded-xl font-extrabold text-[11px] ${this.activeStatusFilter === t.key ? 'bg-emerald-700 text-white shadow-xs' : 'bg-slate-100 text-slate-700'}">${t.label}</button>`).join('');
            const search = (document.getElementById('quoteSearchInput').value || '').toLowerCase();
            const filtered = all.filter(q => (this.activeStatusFilter === 'ALL' || q.status === this.activeStatusFilter) && (!search || q.id.toLowerCase().includes(search) || q.clientName.toLowerCase().includes(search) || (q.clientMobile || '').includes(search) || (q.subject || '').toLowerCase().includes(search)));
            document.getElementById('quotesListBody').innerHTML = filtered.map(q => `<tr class="hover:bg-slate-50">
                <td class="p-2.5"><div class="font-mono font-black text-emerald-800">${Utils.esc(q.id)}</div><div class="text-[11px] text-slate-500">${Utils.formatDateIN(q.date)}</div></td>
                <td class="p-2.5"><div class="font-black text-slate-900">${Utils.esc(q.clientName)}</div><div class="text-[11px] text-slate-600 truncate max-w-xs">${Utils.esc(q.subject || '-')}</div></td>
                <td class="p-2.5 text-right font-black text-slate-900">${Utils.inr(this.calcTotals(q).grand)}</td>
                <td class="p-2.5"><select onchange="QuotationsModule.changeStatus('${q.id}', this.value)" class="px-2 py-1 rounded-lg border border-slate-300 font-extrabold text-[11px] bg-white">${['Pending','Approved','Work Completed','Rejected'].map(st=>`<option value="${st}" ${q.status===st?'selected':''}>${st}</option>`).join('')}</select></td>
                <td class="p-2.5 text-center"><div class="inline-flex flex-wrap justify-center gap-1">
                    <button type="button" onclick="PrintModule.printQuotation('${q.id}')" class="px-2.5 py-1 rounded-lg bg-emerald-700 text-white font-extrabold text-[11px]">🖨️ View/Print</button>
                    <button type="button" onclick="QuotationsModule.convertToInvoice('${q.id}')" class="px-2.5 py-1 rounded-lg bg-amber-400 text-slate-950 font-black text-[11px]">🧾 To Invoice</button>
                    <button type="button" onclick="QuotationsModule.editQuote('${q.id}')" class="px-2 py-1 rounded-lg bg-blue-50 text-blue-900 font-extrabold text-[11px]">✎</button>
                    <button type="button" onclick="QuotationsModule.deleteQuote('${q.id}')" class="px-2 py-1 rounded-lg bg-rose-50 text-rose-700 font-extrabold text-[11px]">🗑</button>
                </div></td></tr>`).join('') || `<tr><td colspan="5" class="p-6 text-center text-slate-400 font-bold">No quotations found.</td></tr>`;
        }
    };

    /* ==================== 9. INVOICES MODULE ==================== */
    const InvoicesModule = {
        init() {
            document.getElementById('iDate').value = Utils.todayISO();
            this.resetForm();
            document.getElementById('btnResetInvForm').addEventListener('click', () => this.resetForm());
            document.getElementById('btnAddInvItem').addEventListener('click', () => this.addItemRow());
            document.getElementById('iDiscount').addEventListener('input', () => this.recalcFormTotal());
            document.getElementById('iGstRate').addEventListener('change', () => this.recalcFormTotal());
            document.getElementById('invSearchInput').addEventListener('input', () => this.renderList());
            document.getElementById('invoiceForm').addEventListener('submit', (e) => {
                e.preventDefault();
                const items = this.collectItems();
                if (!items.length) return Utils.toast('Add at least one invoice item!', true);
                const editId = document.getElementById('invEditId').value;
                const customNo = (document.getElementById('iCustomNo').value || '').trim().toUpperCase();
                const payload = {
                    id: customNo || StorageModule.peekNextId('invoice'),
                    date: document.getElementById('iDate').value || Utils.todayISO(),
                    clientName: document.getElementById('iClientName').value.trim(),
                    clientMobile: document.getElementById('iClientMobile').value.trim(),
                    clientGstin: document.getElementById('iClientGstin').value.trim().toUpperCase(),
                    clientAddress: document.getElementById('iClientAddress').value.trim(),
                    payStatus: document.getElementById('iPayStatus').value,
                    paidAmount: Number(document.getElementById('iPaidAmount').value) || 0,
                    notes: document.getElementById('iNotes').value.trim(),
                    discount: Number(document.getElementById('iDiscount').value) || 0,
                    gstRate: Number(document.getElementById('iGstRate').value) || 0,
                    items
                };
                if (editId) {
                    const idx = StorageModule.state.invoices.findIndex(x => x.id === editId);
                    if (idx >= 0) StorageModule.state.invoices[idx] = payload;
                } else {
                    StorageModule.state.invoices.unshift(payload);
                    StorageModule.state.counters.invoice = (StorageModule.state.counters.invoice || 0) + 1;
                }
                StorageModule.save(true); this.resetForm(); this.renderList(); DashboardModule.render(); Utils.toast('Tax Invoice saved!');
            });
        },
        resetForm() {
            document.getElementById('invoiceForm').reset();
            document.getElementById('invEditId').value = '';
            document.getElementById('iCustomNo').value = StorageModule.peekNextId('invoice');
            document.getElementById('iDate').value = Utils.todayISO();
            document.getElementById('invFormHeading').textContent = '🧾 Create Official Tax Invoice / Bill';
            document.getElementById('invItemsBody').innerHTML = '';
            this.addItemRow({ desc: 'MS Structural Fabrication Work', spec: '7308', qty: 1, unit: 'Job', rate: 0 });
        },
        addItemRow(item = { desc: '', spec: '7308', qty: 1, unit: 'Sq.Ft', rate: 0 }) {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td class="p-1.5"><input type="text" class="ii-desc w-full px-2 py-1.5 rounded-lg border border-slate-300 font-semibold" value="${Utils.esc(item.desc)}" required></td>
                <td class="p-1.5"><input type="text" class="ii-spec w-full px-2 py-1.5 rounded-lg border border-slate-300" value="${Utils.esc(item.spec)}"></td>
                <td class="p-1.5"><input type="number" step="0.01" class="ii-qty w-full px-2 py-1.5 rounded-lg border border-slate-300 font-bold" value="${item.qty}" min="0.01"></td>
                <td class="p-1.5"><select class="ii-unit w-full px-1.5 py-1.5 rounded-lg border border-slate-300 font-bold bg-white">${['Sq.Ft','Kg','Nos','Rft','Ton','Job'].map(u=>`<option value="${u}" ${item.unit===u?'selected':''}>${u}</option>`).join('')}</select></td>
                <td class="p-1.5"><input type="number" step="0.01" class="ii-rate w-full px-2 py-1.5 rounded-lg border border-slate-300 font-bold" value="${item.rate}" min="0"></td>
                <td class="p-1.5 text-right font-black text-slate-800 ii-total">₹0.00</td>
                <td class="p-1.5 text-center"><button type="button" class="text-rose-600 font-black px-1.5 py-1">✕</button></td>`;
            tr.querySelector('button').onclick = () => { tr.remove(); this.recalcFormTotal(); };
            tr.querySelectorAll('input').forEach(inp => inp.addEventListener('input', () => this.recalcFormTotal()));
            document.getElementById('invItemsBody').appendChild(tr); this.recalcFormTotal();
        },
        collectItems() {
            return Array.from(document.querySelectorAll('#invItemsBody tr')).map(tr => ({
                desc: tr.querySelector('.ii-desc').value.trim(), spec: tr.querySelector('.ii-spec').value.trim(),
                qty: Number(tr.querySelector('.ii-qty').value) || 0, unit: tr.querySelector('.ii-unit').value, rate: Number(tr.querySelector('.ii-rate').value) || 0
            })).filter(i => i.desc);
        },
        recalcFormTotal() {
            let sub = 0;
            document.querySelectorAll('#invItemsBody tr').forEach(tr => {
                const amt = (Number(tr.querySelector('.ii-qty').value) || 0) * (Number(tr.querySelector('.ii-rate').value) || 0);
                sub += amt; tr.querySelector('.ii-total').textContent = Utils.inr(amt);
            });
            const taxable = Math.max(0, sub - (Number(document.getElementById('iDiscount').value) || 0));
            document.getElementById('iGrandTotalDisplay').textContent = Utils.inr(taxable + (taxable * (Number(document.getElementById('iGstRate').value) || 0) / 100));
        },
        editInvoice(id) {
            const inv = StorageModule.state.invoices.find(x => x.id === id); if (!inv) return;
            document.getElementById('invEditId').value = inv.id;
            document.getElementById('iCustomNo').value = inv.id;
            document.getElementById('invFormHeading').textContent = `✎ Editing Invoice: ${inv.id}`;
            document.getElementById('iClientName').value = inv.clientName; document.getElementById('iClientMobile').value = inv.clientMobile || '';
            document.getElementById('iClientGstin').value = inv.clientGstin || ''; document.getElementById('iDate').value = inv.date;
            document.getElementById('iClientAddress').value = inv.clientAddress || ''; document.getElementById('iPayStatus').value = inv.payStatus || 'Unpaid';
            document.getElementById('iPaidAmount').value = inv.paidAmount || 0; document.getElementById('iNotes').value = inv.notes || '';
            document.getElementById('iDiscount').value = inv.discount || 0; document.getElementById('iGstRate').value = inv.gstRate ?? 18;
            document.getElementById('invItemsBody').innerHTML = '';
            (inv.items || []).forEach(it => this.addItemRow(it));
            window.scrollTo({ top: 0, behavior: 'smooth' });
        },
        deleteInvoice(id) {
            Utils.confirm('Delete Invoice?', `Delete Tax Invoice ${id}?`, () => {
                StorageModule.state.invoices = StorageModule.state.invoices.filter(x => x.id !== id);
                StorageModule.save(true); this.renderList(); DashboardModule.render();
            });
        },
        renderList() {
            const search = (document.getElementById('invSearchInput').value || '').toLowerCase();
            const list = StorageModule.state.invoices.filter(inv => !search || inv.id.toLowerCase().includes(search) || inv.clientName.toLowerCase().includes(search) || (inv.clientMobile || '').includes(search));
            document.getElementById('invoicesListBody').innerHTML = list.map(inv => {
                const tot = QuotationsModule.calcTotals(inv).grand;
                const paid = Number(inv.paidAmount) || 0;
                const due = Math.max(0, tot - paid);
                const badge = inv.payStatus === 'Paid' ? 'bg-emerald-100 text-emerald-900' : (inv.payStatus === 'Partial Paid' ? 'bg-amber-100 text-amber-900' : 'bg-rose-100 text-rose-800');
                return `<tr class="hover:bg-slate-50">
                    <td class="p-2.5"><div class="font-mono font-black text-blue-950">${Utils.esc(inv.id)}</div><div class="text-[11px] text-slate-500">${Utils.formatDateIN(inv.date)}</div></td>
                    <td class="p-2.5"><div class="font-black text-slate-900">${Utils.esc(inv.clientName)}</div><div class="text-[11px] text-slate-500">${Utils.esc(inv.clientMobile || '-')}</div></td>
                    <td class="p-2.5 text-right font-black text-slate-900">${Utils.inr(tot)}</td>
                    <td class="p-2.5 text-right"><div class="text-emerald-700 font-bold">Paid: ${Utils.inr(paid)}</div><div class="text-rose-700 font-black">Due: ${Utils.inr(due)}</div></td>
                    <td class="p-2.5"><span class="px-2.5 py-1 rounded-full font-extrabold text-[11px] ${badge}">${Utils.esc(inv.payStatus)}</span></td>
                    <td class="p-2.5 text-center"><div class="inline-flex gap-1">
                        <button type="button" onclick="PrintModule.printTaxInvoice('${inv.id}')" class="px-2.5 py-1 rounded-lg bg-blue-950 text-amber-300 font-black text-[11px]">🖨️ Print A4</button>
                        <button type="button" onclick="InvoicesModule.editInvoice('${inv.id}')" class="px-2 py-1 rounded-lg bg-blue-50 text-blue-900 font-extrabold text-[11px]">✎</button>
                        <button type="button" onclick="InvoicesModule.deleteInvoice('${inv.id}')" class="px-2 py-1 rounded-lg bg-rose-50 text-rose-700 font-extrabold text-[11px]">🗑</button>
                    </div></td></tr>`;
            }).join('') || `<tr><td colspan="6" class="p-6 text-center text-slate-400 font-bold">No invoices recorded yet.</td></tr>`;
        }
    };

    /* ==================== 10. EXPENSES MODULE ==================== */
    const ExpensesModule = {
        tempBillImage: '',
        init() {
            const today = Utils.todayISO();
            document.getElementById('expDate').value = today;
            document.getElementById('expFilterFrom').value = `${Utils.currentMonthISO()}-01`;
            document.getElementById('expFilterTo').value = today;
            ['expFilterFrom', 'expFilterTo', 'expFilterCat', 'expSearchInput'].forEach(id => document.getElementById(id).addEventListener('input', () => this.render()));
            document.getElementById('btnPrintExpenseReport').addEventListener('click', () => PrintModule.printExpenseStatement(document.getElementById('expFilterFrom').value, document.getElementById('expFilterTo').value));

            document.getElementById('expBillFile').addEventListener('change', async (e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                try {
                    this.tempBillImage = await Utils.readImageFile(file, 900);
                    document.getElementById('expBillLabel').textContent = '✅ Bill Attached';
                    Utils.toast('Bill photo attached! Click Save to store securely.');
                } catch (err) {
                    Utils.toast('Unable to read bill photo', true);
                }
            });

            document.getElementById('expenseForm').addEventListener('submit', (e) => {
                e.preventDefault();
                const editId = document.getElementById('expEditId').value;
                const existing = editId ? StorageModule.state.expenses.find(x => x.id === editId) : null;
                const payload = {
                    id: editId || `EXP-${String((StorageModule.state.counters.expense || 0) + 1).padStart(3, '0')}`,
                    date: document.getElementById('expDate').value || today,
                    category: document.getElementById('expCategory').value, title: document.getElementById('expTitle').value.trim(),
                    vendor: document.getElementById('expVendor').value.trim(), mode: document.getElementById('expMode').value,
                    billImage: this.tempBillImage || (existing ? existing.billImage || '' : ''),
                    amount: Number(document.getElementById('expAmount').value) || 0
                };
                if (!payload.title || payload.amount <= 0) return;
                if (editId) {
                    const idx = StorageModule.state.expenses.findIndex(x => x.id === editId);
                    if (idx >= 0) StorageModule.state.expenses[idx] = payload;
                } else {
                    StorageModule.state.expenses.unshift(payload);
                    StorageModule.state.counters.expense = (StorageModule.state.counters.expense || 0) + 1;
                }
                StorageModule.save(true);
                document.getElementById('expenseForm').reset();
                document.getElementById('expEditId').value = '';
                document.getElementById('expDate').value = today;
                this.tempBillImage = '';
                document.getElementById('expBillLabel').textContent = '📎 Upload Bill';
                this.render(); DashboardModule.render(); Utils.toast('Expense & bill saved securely!');
            });
        },
        viewBill(id) {
            const ex = StorageModule.state.expenses.find(x => x.id === id);
            if (!ex || !ex.billImage) return Utils.toast('Is entry ke saath koi bill upload nahi hai.', true);
            const html = `
                <div class="a4-paper-base" style="padding:20px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;">
                    <div style="width:100%;border-bottom:2px solid #881337;padding-bottom:10px;margin-bottom:14px;display:flex;justify-content:space-between;">
                        <div>
                            <div style="font-size:15px;font-weight:900;color:#881337;">EXPENSE BILL / VOUCHER PROOF (${Utils.esc(ex.id)})</div>
                            <div style="font-size:11px;color:#334155;"><b>${Utils.esc(ex.title)}</b> • Vendor: ${Utils.esc(ex.vendor || '-')}</div>
                        </div>
                        <div style="text-align:right;font-size:11px;">
                            <div>Date: <b>${Utils.formatDateIN(ex.date)}</b></div>
                            <div>Amount: <b style="color:#881337;font-size:13px;">${Utils.inr(ex.amount)}</b> (${Utils.esc(ex.mode)})</div>
                        </div>
                    </div>
                    <img src="${ex.billImage}" style="max-width:100%;max-height:235mm;object-fit:contain;border:1px solid #cbd5e1;border-radius:8px;">
                    <div style="width:100%;text-align:center;font-size:10px;color:#64748b;margin-top:10px;">Stored Securely in Hindustan Fabrication ERP</div>
                </div>
            `;
            PrintModule.openPreview(`Bill Receipt - ${ex.title} (${ex.id})`, html);
        },
        editExpense(id) {
            const ex = StorageModule.state.expenses.find(x => x.id === id); if (!ex) return;
            document.getElementById('expEditId').value = ex.id; document.getElementById('expDate').value = ex.date;
            document.getElementById('expCategory').value = ex.category; document.getElementById('expTitle').value = ex.title;
            document.getElementById('expVendor').value = ex.vendor || ''; document.getElementById('expMode').value = ex.mode || 'Cash';
            document.getElementById('expAmount').value = ex.amount;
            this.tempBillImage = ex.billImage || '';
            document.getElementById('expBillLabel').textContent = ex.billImage ? '✅ Bill Saved (Change)' : '📎 Upload Bill';
            window.scrollTo({ top: 0, behavior: 'smooth' });
        },
        deleteExpense(id) {
            Utils.confirm('Delete Expense?', 'Remove this expense entry?', () => {
                StorageModule.state.expenses = StorageModule.state.expenses.filter(x => x.id !== id);
                StorageModule.save(true); this.render(); DashboardModule.render();
            });
        },
        getFiltered() {
            const from = document.getElementById('expFilterFrom').value, to = document.getElementById('expFilterTo').value;
            const cat = document.getElementById('expFilterCat').value, q = (document.getElementById('expSearchInput').value || '').toLowerCase();
            return StorageModule.state.expenses.filter(ex => (!from || ex.date >= from) && (!to || ex.date <= to) && (cat === 'ALL' || ex.category === cat) && (!q || ex.title.toLowerCase().includes(q) || (ex.vendor || '').toLowerCase().includes(q)));
        },
        render() {
            const list = this.getFiltered();
            let total = 0, cash = 0, digital = 0;
            list.forEach(ex => { total += ex.amount; if (ex.mode === 'Cash') cash += ex.amount; else digital += ex.amount; });
            document.getElementById('expenseKpiGrid').innerHTML = `
                <div class="bg-gradient-to-r from-rose-900 to-rose-700 text-white p-3.5 rounded-2xl"><div class="text-[11px] font-bold text-rose-200">Filtered Total</div><div class="text-xl font-black text-amber-300">${Utils.inr(total)}</div></div>
                <div class="bg-white/95 p-3.5 rounded-2xl border border-slate-200"><div class="text-[11px] font-bold text-slate-500">Cash Paid</div><div class="text-lg font-black text-slate-900">${Utils.inr(cash)}</div></div>
                <div class="bg-white/95 p-3.5 rounded-2xl border border-slate-200"><div class="text-[11px] font-bold text-slate-500">UPI / Bank</div><div class="text-lg font-black text-indigo-800">${Utils.inr(digital)}</div></div>
                <div class="bg-white/95 p-3.5 rounded-2xl border border-slate-200"><div class="text-[11px] font-bold text-slate-500">Vouchers</div><div class="text-lg font-black text-slate-900">${list.length}</div></div>`;
            document.getElementById('expensesListBody').innerHTML = list.map(ex => `<tr class="hover:bg-slate-50">
                <td class="p-2.5 font-bold text-slate-700">${Utils.formatDateIN(ex.date)}</td>
                <td class="p-2.5"><span class="px-2 py-0.5 rounded-lg bg-rose-50 text-rose-900 font-extrabold text-[11px]">${Utils.esc(ex.category)}</span></td>
                <td class="p-2.5"><div class="font-black text-slate-900">${Utils.esc(ex.title)}</div><div class="text-[11px] text-slate-500">${Utils.esc(ex.vendor || '-')}</div></td>
                <td class="p-2.5 font-bold">${Utils.esc(ex.mode)}</td>
                <td class="p-2.5 text-center">${ex.billImage ? `<button type="button" onclick="ExpensesModule.viewBill('${ex.id}')" class="px-2.5 py-1 rounded-lg bg-emerald-100 hover:bg-emerald-200 text-emerald-900 font-extrabold text-[11px]">🧾 View Bill</button>` : `<span class="text-[10px] text-slate-400">No Bill</span>`}</td>
                <td class="p-2.5 text-right font-black text-rose-700">${Utils.inr(ex.amount)}</td>
                <td class="p-2.5 text-center"><button type="button" onclick="ExpensesModule.editExpense('${ex.id}')" class="px-2 py-1 rounded-lg bg-blue-50 text-blue-900 font-extrabold text-[11px]">✎</button> <button type="button" onclick="ExpensesModule.deleteExpense('${ex.id}')" class="px-2 py-1 rounded-lg bg-rose-50 text-rose-700 font-extrabold text-[11px]">🗑</button></td></tr>`).join('') || `<tr><td colspan="7" class="p-6 text-center text-slate-400 font-bold">No expense records.</td></tr>`;
        }
    };

    /* ==================== 11. PRINT & A4 RENDER ENGINE (WITH EMPLOYEE ATTENDANCE SLIPS) ==================== */
    const PrintModule = {
        getCompanyContactLines(docType) {
            const biz = StorageModule.state.business;
            const gCfg = StorageModule.state.settings.gstEmailConfig || {};
            const showGst = docType === 'invoice' ? gCfg.gstInvoice !== false : docType === 'quotation' ? gCfg.gstQuote !== false : docType === 'report' ? gCfg.gstReport !== false : docType === 'slip' ? gCfg.gstSlip !== false : gCfg.gstExpense !== false;
            const showEmail = docType === 'invoice' ? gCfg.emailInvoice !== false : docType === 'quotation' ? gCfg.emailQuote !== false : docType === 'report' ? gCfg.emailReport !== false : docType === 'slip' ? gCfg.emailSlip !== false : gCfg.emailExpense !== false;
            return {
                gstLine: (showGst && biz.gstin) ? ` | GSTIN: ${Utils.esc(biz.gstin)}` : '',
                emailLine: (showEmail && biz.email) ? ` | Email: ${Utils.esc(biz.email)}` : ''
            };
        },
        watermarkHTML(docType) {
            const list = StorageModule.state.settings.watermarks || [];
            const visKey = { quotation: 'showQuote', invoice: 'showInvoice', expense: 'showExpense', report: 'showReport', slip: 'showSlip' }[docType] || 'showReport';
            const posCss = { center: 'inset:0;display:flex;align-items:center;justify-content:center;', 'top-left': 'top:95px;left:42px;', 'top-right': 'top:95px;right:42px;', 'bottom-left': 'bottom:95px;left:42px;', 'bottom-right': 'bottom:95px;right:42px;' };
            return list.filter(w => w.enabled && w[visKey] !== false).map(w => {
                const rot = Number(w.rotate) || 0, op = Math.min(0.25, Number(w.opacity) || 0.08), sz = Number(w.size) || 48;
                if (w.position === 'tiled') {
                    const inner = w.type === 'image' && w.image
                        ? `<img src="${w.image}" style="width:${sz * 1.8}px;transform:rotate(${rot}deg);opacity:${op};object-fit:contain;">`
                        : `<span style="font-size:${Math.max(12, sz * 0.45)}px;font-weight:900;color:${w.color || '#0f172a'};opacity:${op};transform:rotate(${rot}deg);display:inline-block;white-space:nowrap;">${Utils.esc(w.text || '')}</span>`;
                    return `<div style="position:absolute;inset:60px 24px;display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:repeat(4,1fr);pointer-events:none;z-index:0;overflow:hidden;">${Array.from({ length: 12 }).map(() => `<div style="display:flex;align-items:center;justify-content:center;">${inner}</div>`).join('')}</div>`;
                }
                const p = posCss[w.position] || posCss.center;
                if (w.type === 'image' && w.image) {
                    return `<div style="position:absolute;${p}pointer-events:none;z-index:0;overflow:hidden;"><img src="${w.image}" style="width:${sz * 3.2}px;max-width:75%;transform:rotate(${rot}deg);opacity:${op};object-fit:contain;"></div>`;
                }
                return `<div style="position:absolute;${p}pointer-events:none;z-index:0;overflow:hidden;"><div style="transform:rotate(${rot}deg);font-size:${sz}px;font-weight:900;letter-spacing:4px;color:${w.color || '#0f172a'};opacity:${op};white-space:nowrap;text-transform:uppercase;">${Utils.esc(w.text || '')}</div></div>`;
            }).join('');
        },
        signatureBlockHTML(docType, label) {
            const biz = StorageModule.state.business, sc = StorageModule.state.settings.signatureConfig || {};
            const show = ({ quotation: sc.showQuote, invoice: sc.showInvoice, expense: sc.showExpense, report: sc.showReport, slip: sc.showSlip }[docType] !== false) && biz.signature;
            const align = sc.align === 'left' ? 'flex-start' : (sc.align === 'center' ? 'center' : 'flex-end');
            return `<div style="display:flex;justify-content:${align};margin-top:8px;"><div style="text-align:center;min-width:175px;">${show ? `<img src="${biz.signature}" style="height:${sc.height || 48}px;margin:0 auto 4px auto;object-fit:contain;display:block;">` : `<div style="height:36px;"></div>`}<div style="border-top:1.5px solid #334155;padding-top:4px;font-size:10px;font-weight:800;color:#1e293b;">${Utils.esc(label || 'Authorized Signatory')}</div></div></div>`;
        },
        buildDecoratedSheet({ docType, themeKey, serialNo, customBannerTitle, verifyText, innerBodyHTML }) {
            const biz = StorageModule.state.business;
            const sheetLogo = (!biz.logo || biz.logo === 'DEFAULT_HF_LOGO') ? DEFAULT_HF_LOGO_SVG : biz.logo;
            const theme = StorageModule.state.settings.docThemes[themeKey] || StorageModule.state.settings.docThemes.letterhead;
            const { gstLine, emailLine } = this.getCompanyContactLines(docType);
            const qrId = `qr-${serialNo.replace(/[^a-zA-Z0-9]/g, '')}`;
            const bannerText = customBannerTitle || theme.bannerTitle;
            let decorSVG = '';
            if (theme.shape === 'architectural') {
                decorSVG = `<svg viewBox="0 0 794 1123" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:1;"><polygon points="0,0 794,0 794,95 0,48" fill="${theme.primary}"/><polygon points="0,48 794,95 794,112 0,60" fill="${theme.accent}"/><rect x="18" y="18" width="758" height="1087" rx="14" fill="none" stroke="${theme.primary}" stroke-width="2" opacity="0.35"/><polygon points="0,1075 794,1035 794,1123 0,1123" fill="${theme.primary}"/><polygon points="0,1065 794,1025 794,1035 0,1075" fill="${theme.accent}"/></svg>`;
            } else if (theme.shape === 'royal-corner') {
                decorSVG = `<svg viewBox="0 0 794 1123" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:1;"><rect x="16" y="16" width="762" height="1091" fill="none" stroke="${theme.primary}" stroke-width="3"/><rect x="23" y="23" width="748" height="1077" fill="none" stroke="${theme.accent}" stroke-width="1.5"/><polygon points="16,16 140,16 16,140" fill="${theme.primary}"/><polygon points="778,16 654,16 778,140" fill="${theme.accent}"/><polygon points="16,1107 140,1107 16,983" fill="${theme.accent}"/><polygon points="778,1107 654,1107 778,983" fill="${theme.primary}"/></svg>`;
            } else if (theme.shape === 'ledger-diagonal') {
                decorSVG = `<svg viewBox="0 0 794 1123" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:1;"><path d="M0,0 L794,0 L794,85 L0,85 Z" fill="${theme.primary}"/><rect x="0" y="85" width="794" height="8" fill="${theme.accent}"/><rect x="20" y="20" width="754" height="1083" rx="8" fill="none" stroke="${theme.primary}" stroke-width="1.5" stroke-dasharray="6,4" opacity="0.45"/><rect x="0" y="1095" width="794" height="28" fill="${theme.primary}"/></svg>`;
            } else {
                decorSVG = `<svg viewBox="0 0 794 1123" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:1;"><defs><linearGradient id="cwTop-${qrId}" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#f97316"/><stop offset="22%" stop-color="#f59e0b"/><stop offset="42%" stop-color="#22c55e"/><stop offset="65%" stop-color="${theme.primary}"/><stop offset="100%" stop-color="#0052cc"/></linearGradient><linearGradient id="cwBot-${qrId}" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#0052cc"/><stop offset="35%" stop-color="${theme.primary}"/><stop offset="58%" stop-color="#22c55e"/><stop offset="78%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#f97316"/></linearGradient></defs><path d="M 0,0 L 794,0 L 794,58 Q 380,-20 0,52 Z" fill="url(#cwTop-${qrId})"/><path d="M 0,1123 L 794,1123 L 794,1068 Q 414,1146 0,1062 Z" fill="url(#cwBot-${qrId})"/></svg>`;
            }
            const isDark = theme.shape === 'architectural' || theme.shape === 'ledger-diagonal';
            return `<div class="a4-paper-base" style="background:${theme.shape === 'royal-corner' ? '#fffdf7' : '#ffffff'};">${decorSVG}${this.watermarkHTML(docType)}<div class="a4-layer-content"><div>
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding-top:${theme.shape === 'curved-wave' ? '16px' : '4px'};">
                    <div style="display:flex;align-items:center;gap:12px;">${sheetLogo ? `<img src="${sheetLogo}" style="width:62px;height:54px;border-radius:10px;object-fit:contain;background:#fff;padding:2px;border:2px solid ${theme.accent};">` : ''}<div>
                        <div style="font-size:21px;font-weight:900;color:${isDark ? '#fff' : '#0f172a'};">${Utils.esc(biz.name)}</div>
                        <div style="font-size:10.5px;font-weight:700;color:${isDark ? '#e2e8f0' : '#475569'};">${Utils.esc(biz.tagline)}</div>
                        <div style="font-size:10px;color:${isDark ? '#e2e8f0' : '#475569'};">${Utils.esc(biz.address)} • Mob: ${Utils.esc(biz.mobile)}${gstLine}${emailLine}</div>
                    </div></div>
                    <div style="text-align:right;background:rgba(255,255,255,0.95);border:1.5px solid ${theme.primary};padding:6px 10px;border-radius:10px;flex-shrink:0;">
                        <div style="font-size:9px;font-weight:800;color:#64748b;">DOC SERIAL NO.</div>
                        <div style="font-size:10.5px;font-weight:900;font-family:monospace;color:${theme.primary};">${Utils.esc(serialNo)}</div>
                    </div>
                </div>
                <div style="margin:14px 0 12px 0;padding:7px 14px;border-radius:10px;background:${theme.primary};color:#fff;display:flex;justify-content:space-between;align-items:center;border-left:6px solid ${theme.accent};">
                    <span style="font-size:12.5px;font-weight:900;letter-spacing:0.8px;">${Utils.esc(bannerText)}</span>
                    <span style="font-size:10px;font-weight:700;color:#fef3c7;">Printed: ${Utils.formatDateIN(Utils.todayISO())}</span>
                </div>
                <div style="font-size:11px;line-height:1.45;">${innerBodyHTML}</div>
            </div>
            <div style="margin-top:14px;padding-top:10px;padding-bottom:${theme.shape === 'curved-wave' ? '14px' : '2px'};border-top:1.5px dashed #cbd5e1;display:flex;justify-content:space-between;align-items:flex-end;gap:12px;">
                <div style="display:flex;align-items:center;gap:10px;">
                    <div class="qr-mount-box" data-qr-text="${Utils.esc(verifyText)}" style="width:58px;height:58px;padding:3px;background:#fff;border:1px solid #cbd5e1;border-radius:8px;"></div>
                    <div style="font-size:9.5px;color:#475569;"><div style="font-weight:900;color:#0f172a;">DIGITALLY VERIFIED DOCUMENT</div><div>Serial ID: <b>${Utils.esc(serialNo)}</b></div><div>${Utils.esc(biz.website || biz.mobile)}</div></div>
                </div>
                ${this.signatureBlockHTML(docType, theme.signLabel)}
            </div></div></div>`;
        },
        mountQRs(container) {
            if (typeof QRCode === 'undefined') return;
            container.querySelectorAll('.qr-mount-box').forEach(el => {
                el.innerHTML = '';
                try { new QRCode(el, { text: el.getAttribute('data-qr-text') || 'HF', width: 50, height: 50 }); } catch (e) {}
            });
        },
        openPreview(title, htmlContent) {
            document.getElementById('printPreviewTitle').textContent = title;
            const body = document.getElementById('printModalBody');
            body.innerHTML = htmlContent; this.mountQRs(body);
            document.getElementById('printPreviewModal').classList.remove('hidden');
            document.getElementById('btnClosePrintModal').onclick = () => document.getElementById('printPreviewModal').classList.add('hidden');
            document.getElementById('btnModalDirectPrint').onclick = () => {
                const stage = document.getElementById('print-stage');
                stage.innerHTML = htmlContent; this.mountQRs(stage); stage.classList.remove('hidden');
                setTimeout(() => { window.print(); stage.classList.add('hidden'); }, 250);
            };
            document.getElementById('btnModalPopupPrint').onclick = () => {
                const w = window.open('', '_blank', 'width=900,height=1100');
                if (!w) return Utils.toast('Popup blocked.', true);
                const styles = Array.from(document.querySelectorAll('style')).map(s => s.outerHTML).join('\n');
                w.document.open();
                w.document.write(`<!DOCTYPE html><html><head><title>${Utils.esc(title)}</title>${styles}<script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"><\/script></head><body style="background:#fff;padding:0;margin:0;">${htmlContent}<script>window.onload=function(){document.querySelectorAll('.qr-mount-box').forEach(function(el){new QRCode(el,{text:el.getAttribute('data-qr-text')||'HF',width:50,height:50});});setTimeout(function(){window.print();},350);};<\/script></body></html>`);
                w.document.close();
            };
        },

        /* EMPLOYEE ATTENDANCE PRINT SLIP (SINGLE EMPLOYEE) */
        async buildEmployeeAttendanceSlipPage(emp, fromDate, toDate) {
            const serial = await StorageModule.nextUniqueSerial('HF-ATTSLIP');
            const sum = AttendanceModule.getEmployeeAttendanceSummary(emp, fromDate, toDate);
            const rows = sum.records.map((r, i) => `
                <tr style="border-bottom:1px solid #e2e8f0;">
                    <td style="padding:5px;font-weight:700;">${i + 1}</td>
                    <td style="padding:5px;font-weight:800;">${Utils.formatDateIN(r.date)}</td>
                    <td style="padding:5px;text-align:center;font-weight:900;color:${r.status === 'P' ? '#15803d' : (r.status === 'HD' ? '#b45309' : '#be123c')};">${r.status === 'P' ? 'Present (P)' : (r.status === 'HD' ? 'Half Day (HD)' : 'Absent (A)')}</td>
                    <td style="padding:5px;text-align:center;">${r.inTime}</td>
                    <td style="padding:5px;text-align:center;">${r.outTime}</td>
                    <td style="padding:5px;text-align:center;font-family:monospace;">${Utils.secondsToHMS(r.otSeconds)}</td>
                    <td style="padding:5px;text-align:right;font-weight:800;">${Utils.inr(r.dayTotal)}</td>
                </tr>
            `).join('');

            const inner = `
                <div style="display:flex;justify-content:space-between;gap:12px;background:#f0f9ff;border:1.5px solid #0284c7;border-radius:12px;padding:10px 12px;margin-bottom:12px;">
                    <div>
                        <div style="font-size:9px;font-weight:900;color:#0369a1;">EMPLOYEE ATTENDANCE SLIP</div>
                        <div style="font-size:15px;font-weight:900;color:#0f172a;">${Utils.esc(emp.name)} <span style="font-size:11px;font-family:monospace;color:#0369a1;">(${Utils.esc(emp.id)})</span></div>
                        <div>Trade / Role: <b>${Utils.esc(emp.role)}</b> | Mobile: <b>${Utils.esc(emp.mobile || '-')}</b></div>
                        <div>Daily Rate: <b>${Utils.inr(emp.wage)} / Day</b> (OT: ${emp.otMult || 1}x)</div>
                    </div>
                    <div style="text-align:right;">
                        <div>Period From: <b>${Utils.formatDateIN(fromDate)}</b></div>
                        <div>Period To: <b>${Utils.formatDateIN(toDate)}</b></div>
                        <div style="margin-top:4px;font-size:12px;font-weight:900;color:#15803d;">Paid Days: ${sum.paidDays} Days</div>
                    </div>
                </div>

                <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-bottom:12px;text-align:center;">
                    <div style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:8px;padding:6px;"><div style="font-size:9px;color:#065f46;font-weight:800;">PRESENT</div><div style="font-size:13px;font-weight:900;color:#065f46;">${sum.pDays}</div></div>
                    <div style="background:#fffbeb;border:1px solid #fde68a;border-radius:8px;padding:6px;"><div style="font-size:9px;color:#92400e;font-weight:800;">HALF DAY</div><div style="font-size:13px;font-weight:900;color:#92400e;">${sum.hdDays}</div></div>
                    <div style="background:#fff1f2;border:1px solid #fecdd3;border-radius:8px;padding:6px;"><div style="font-size:9px;color:#9f1239;font-weight:800;">ABSENT</div><div style="font-size:13px;font-weight:900;color:#9f1239;">${sum.aDays}</div></div>
                    <div style="background:#eef2ff;border:1px solid #c7d2fe;border-radius:8px;padding:6px;"><div style="font-size:9px;color:#3730a3;font-weight:800;">TOTAL OT</div><div style="font-size:12px;font-weight:900;font-family:monospace;color:#3730a3;">${Utils.secondsToHMS(sum.otSec)}</div></div>
                    <div style="background:#0f172a;border-radius:8px;padding:6px;"><div style="font-size:9px;color:#bae6fd;font-weight:800;">EARNED</div><div style="font-size:12px;font-weight:900;color:#fbbf24;">${Utils.inr(sum.totalEarn)}</div></div>
                </div>

                <table style="width:100%;border-collapse:collapse;margin-bottom:12px;">
                    <thead>
                        <tr style="background:#0f172a;color:#fff;font-size:9.5px;">
                            <th style="padding:6px;text-align:left;">#</th>
                            <th style="padding:6px;text-align:left;">Date</th>
                            <th style="padding:6px;text-align:center;">Attendance Status</th>
                            <th style="padding:6px;text-align:center;">In Time</th>
                            <th style="padding:6px;text-align:center;">Out Time</th>
                            <th style="padding:6px;text-align:center;">OT (H:M:S)</th>
                            <th style="padding:6px;text-align:right;">Day Amount</th>
                        </tr>
                    </thead>
                    <tbody>${rows || '<tr><td colspan="7" style="padding:12px;text-align:center;">No attendance entries recorded in this period.</td></tr>'}</tbody>
                </table>

                <div style="display:flex;justify-content:space-between;align-items:center;padding-top:10px;font-size:10px;color:#334155;">
                    <div>Employee Signature: ______________________</div>
                    <div>Verified Attendance Slip (${Utils.esc(emp.id)})</div>
                </div>
            `;

            return this.buildDecoratedSheet({
                docType: 'report',
                themeKey: 'letterhead',
                serialNo: serial,
                customBannerTitle: 'OFFICIAL EMPLOYEE ATTENDANCE SLIP',
                verifyText: `${serial}|ATT-SLIP|${emp.id}|${fromDate}_${toDate}|P:${sum.pDays}`,
                innerBodyHTML: inner
            });
        },

        async printEmployeeAttendanceSlip(empId, fromDate, toDate) {
            const emp = StorageModule.state.employees.find(e => e.id === empId);
            if (!emp) return;
            const pageHtml = await this.buildEmployeeAttendanceSlipPage(emp, fromDate, toDate);
            this.openPreview(`Employee Attendance Slip - ${emp.name} (${emp.id})`, pageHtml);
        },

        async printAllEmployeesAttendanceSlips(fromDate, toDate) {
            const pages = [];
            for (const emp of StorageModule.state.employees) {
                pages.push(await this.buildEmployeeAttendanceSlipPage(emp, fromDate, toDate));
            }
            this.openPreview(`All Employees Attendance Slips (${pages.length} Pages)`, pages.join('\n'));
        },

        async printTotalAttendanceRegister(monthISO) {
            const serial = await StorageModule.nextUniqueSerial('HF-ATTREG');
            const from = `${monthISO}-01`, to = `${monthISO}-31`;
            let totP = 0, totHD = 0, totA = 0, totPaid = 0, totEarn = 0;
            const rows = StorageModule.state.employees.map((emp, idx) => {
                const sum = AttendanceModule.getEmployeeAttendanceSummary(emp, from, to);
                totP += sum.pDays; totHD += sum.hdDays; totA += sum.aDays; totPaid += sum.paidDays; totEarn += sum.totalEarn;
                return `
                    <tr style="border-bottom:1px solid #e2e8f0;">
                        <td style="padding:6px;">${idx + 1}</td>
                        <td style="padding:6px;font-weight:800;">${Utils.esc(emp.name)} <span style="font-family:monospace;color:#64748b;">(${Utils.esc(emp.id)})</span></td>
                        <td style="padding:6px;">${Utils.esc(emp.role)}</td>
                        <td style="padding:6px;text-align:center;font-weight:800;color:#15803d;">${sum.pDays}</td>
                        <td style="padding:6px;text-align:center;font-weight:800;color:#b45309;">${sum.hdDays}</td>
                        <td style="padding:6px;text-align:center;font-weight:800;color:#be123c;">${sum.aDays}</td>
                        <td style="padding:6px;text-align:center;font-weight:900;">${sum.paidDays}</td>
                        <td style="padding:6px;text-align:center;font-family:monospace;">${Utils.secondsToHMS(sum.otSec)}</td>
                        <td style="padding:6px;text-align:right;font-weight:900;">${Utils.inr(sum.totalEarn)}</td>
                    </tr>
                `;
            }).join('');

            const inner = `
                <div style="display:flex;justify-content:space-between;background:#f0f9ff;border:1.5px solid #0284c7;border-radius:10px;padding:10px;margin-bottom:12px;">
                    <div><b>Master Attendance Register Month:</b> ${Utils.esc(monthISO)}</div>
                    <div><b>Total Staff:</b> ${StorageModule.state.employees.length} | <b>Total Earned:</b> ${Utils.inr(totEarn)}</div>
                </div>
                <table style="width:100%;border-collapse:collapse;">
                    <thead>
                        <tr style="background:#0f172a;color:#fff;font-size:9.5px;">
                            <th style="padding:6px;text-align:left;">#</th>
                            <th style="padding:6px;text-align:left;">Employee Name & ID</th>
                            <th style="padding:6px;text-align:left;">Trade</th>
                            <th style="padding:6px;text-align:center;">P</th>
                            <th style="padding:6px;text-align:center;">HD</th>
                            <th style="padding:6px;text-align:center;">A</th>
                            <th style="padding:6px;text-align:center;">Paid Days</th>
                            <th style="padding:6px;text-align:center;">Total OT</th>
                            <th style="padding:6px;text-align:right;">Total Earned</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${rows}
                        <tr style="background:#f1f5f9;font-weight:900;">
                            <td colspan="3" style="padding:7px;">GRAND TOTAL</td>
                            <td style="padding:7px;text-align:center;color:#15803d;">${totP}</td>
                            <td style="padding:7px;text-align:center;color:#b45309;">${totHD}</td>
                            <td style="padding:7px;text-align:center;color:#be123c;">${totA}</td>
                            <td style="padding:7px;text-align:center;">${totPaid}</td>
                            <td style="padding:7px;text-align:center;">-</td>
                            <td style="padding:7px;text-align:right;color:#0369a1;">${Utils.inr(totEarn)}</td>
                        </tr>
                    </tbody>
                </table>
            `;
            this.openPreview(`Total Employee Attendance Register (${monthISO})`, this.buildDecoratedSheet({
                docType: 'report',
                themeKey: 'letterhead',
                serialNo: serial,
                customBannerTitle: 'MASTER ALL-EMPLOYEE ATTENDANCE REGISTER',
                verifyText: `${serial}|ATT-REG|${monthISO}|${totEarn.toFixed(2)}`,
                innerBodyHTML: inner
            }));
        },

        async printQuotation(quoteId) {
            const q = StorageModule.state.quotations.find(x => x.id === quoteId); if (!q) return;
            const serial = await StorageModule.nextUniqueSerial('HF-QT');
            const tot = QuotationsModule.calcTotals(q), theme = StorageModule.state.settings.docThemes.quotation;
            const rows = (q.items || []).map((it, idx) => `<tr style="border-bottom:1px solid #e2e8f0;"><td style="padding:6px;font-weight:700;">${idx+1}</td><td style="padding:6px;font-weight:800;">${Utils.esc(it.desc)}</td><td style="padding:6px;">${Utils.esc(it.spec||'-')}</td><td style="padding:6px;text-align:right;font-weight:700;">${it.qty} ${Utils.esc(it.unit)}</td><td style="padding:6px;text-align:right;">${Utils.inr(it.rate)}</td><td style="padding:6px;text-align:right;font-weight:900;">${Utils.inr(it.qty*it.rate)}</td></tr>`).join('');
            const inner = `<div style="display:flex;justify-content:space-between;gap:12px;background:#f8fafc;border:1.5px solid ${theme.primary};border-radius:10px;padding:10px;margin-bottom:12px;"><div><div style="font-size:9.5px;font-weight:900;color:${theme.primary};">${Utils.esc(theme.clientLabel)}</div><div style="font-size:14px;font-weight:900;">${Utils.esc(q.clientName)}</div><div>Mobile: <b>${Utils.esc(q.clientMobile||'-')}</b></div><div>Address: ${Utils.esc(q.clientAddress||'-')}</div></div><div style="text-align:right;"><div>Ref: <b style="color:${theme.primary};">${Utils.esc(q.id)}</b></div><div>Date: <b>${Utils.formatDateIN(q.date)}</b></div><div>Status: <b>${Utils.esc(q.status)}</b></div></div></div>
            ${q.subject ? `<div style="margin-bottom:10px;padding:6px 10px;background:#fff7ed;border-left:4px solid ${theme.accent};font-weight:800;">Subject: ${Utils.esc(q.subject)}</div>` : ''}
            <table style="width:100%;border-collapse:collapse;margin-bottom:12px;"><thead><tr style="background:${theme.primary};color:#fff;font-size:10px;"><th style="padding:6px;text-align:left;">#</th><th style="padding:6px;text-align:left;">Description</th><th style="padding:6px;text-align:left;">Spec</th><th style="padding:6px;text-align:right;">Qty</th><th style="padding:6px;text-align:right;">Rate</th><th style="padding:6px;text-align:right;">Amount</th></tr></thead><tbody>${rows}</tbody></table>
            <div style="display:flex;justify-content:space-between;gap:16px;"><div style="flex:1;background:#f8fafc;padding:8px 10px;border-radius:8px;border:1px solid #e2e8f0;font-size:10px;"><b>Terms:</b> ${Utils.esc(q.terms||'')}</div><div style="width:230px;background:#f8fafc;border:1.5px solid ${theme.primary};border-radius:10px;padding:8px 10px;"><div style="display:flex;justify-content:space-between;"><span>Sub Total:</span><b>${Utils.inr(tot.sub)}</b></div><div style="display:flex;justify-content:space-between;"><span>GST (${q.gstRate}%):</span><b>${Utils.inr(tot.gstAmt)}</b></div><div style="display:flex;justify-content:space-between;font-size:13px;font-weight:900;color:${theme.primary};border-top:1.5px solid #cbd5e1;padding-top:4px;margin-top:4px;"><span>TOTAL:</span><span>${Utils.inr(tot.grand)}</span></div></div></div>`;
            this.openPreview(`Quotation ${q.id}`, this.buildDecoratedSheet({ docType: 'quotation', themeKey: 'quotation', serialNo: serial, verifyText: `${serial}|${q.id}|${tot.grand.toFixed(2)}`, innerBodyHTML: inner }));
        },
        async printTaxInvoice(invId) {
            const inv = StorageModule.state.invoices.find(x => x.id === invId); if (!inv) return;
            const serial = await StorageModule.nextUniqueSerial('HF-INV');
            const tot = QuotationsModule.calcTotals(inv), paid = Number(inv.paidAmount)||0, due = Math.max(0, tot.grand - paid);
            const theme = StorageModule.state.settings.docThemes.invoice, biz = StorageModule.state.business;
            const rows = (inv.items || []).map((it, idx) => `<tr style="border-bottom:1px solid #e2e8f0;"><td style="padding:6px;font-weight:700;">${idx+1}</td><td style="padding:6px;font-weight:800;">${Utils.esc(it.desc)}</td><td style="padding:6px;">${Utils.esc(it.spec||'-')}</td><td style="padding:6px;text-align:right;font-weight:700;">${it.qty} ${Utils.esc(it.unit)}</td><td style="padding:6px;text-align:right;">${Utils.inr(it.rate)}</td><td style="padding:6px;text-align:right;font-weight:900;">${Utils.inr(it.qty*it.rate)}</td></tr>`).join('');
            const inner = `<div style="display:flex;justify-content:space-between;gap:12px;background:#fffbeb;border:1.5px solid ${theme.accent};border-radius:10px;padding:10px;margin-bottom:12px;"><div><div style="font-size:9.5px;font-weight:900;color:${theme.primary};">${Utils.esc(theme.clientLabel)}</div><div style="font-size:14px;font-weight:900;">${Utils.esc(inv.clientName)}</div><div>Mobile: <b>${Utils.esc(inv.clientMobile||'-')}</b> ${inv.clientGstin?`| GSTIN: <b>${Utils.esc(inv.clientGstin)}</b>`:''}</div><div>Address: ${Utils.esc(inv.clientAddress||'-')}</div></div><div style="text-align:right;"><div>Invoice No: <b style="color:${theme.primary};">${Utils.esc(inv.id)}</b></div><div>Date: <b>${Utils.formatDateIN(inv.date)}</b></div><div>Status: <b>${Utils.esc(inv.payStatus)}</b></div></div></div>
            <table style="width:100%;border-collapse:collapse;margin-bottom:12px;"><thead><tr style="background:${theme.primary};color:#fef3c7;font-size:10px;"><th style="padding:6px;text-align:left;">#</th><th style="padding:6px;text-align:left;">Description</th><th style="padding:6px;text-align:left;">HSN</th><th style="padding:6px;text-align:right;">Qty</th><th style="padding:6px;text-align:right;">Rate</th><th style="padding:6px;text-align:right;">Amount</th></tr></thead><tbody>${rows}</tbody></table>
            <div style="display:flex;justify-content:space-between;gap:16px;"><div style="flex:1;background:#f8fafc;padding:8px 10px;border-radius:8px;border:1px solid #cbd5e1;font-size:10px;"><b>Bank & UPI:</b> ${Utils.esc(biz.bankDetails||'')}</div><div style="width:240px;background:#fffbeb;border:1.5px solid ${theme.primary};border-radius:10px;padding:8px 10px;"><div style="display:flex;justify-content:space-between;"><span>Taxable:</span><b>${Utils.inr(tot.afterDisc)}</b></div><div style="display:flex;justify-content:space-between;"><span>GST (${inv.gstRate}%):</span><b>${Utils.inr(tot.gstAmt)}</b></div><div style="display:flex;justify-content:space-between;font-size:13px;font-weight:900;color:${theme.primary};border-top:1.5px solid #cbd5e1;padding-top:4px;margin-top:4px;"><span>TOTAL:</span><span>${Utils.inr(tot.grand)}</span></div><div style="display:flex;justify-content:space-between;color:#15803d;font-weight:800;"><span>Paid:</span><span>${Utils.inr(paid)}</span></div><div style="display:flex;justify-content:space-between;color:#b91c1c;font-weight:900;"><span>Due:</span><span>${Utils.inr(due)}</span></div></div></div>`;
            this.openPreview(`Tax Invoice ${inv.id}`, this.buildDecoratedSheet({ docType: 'invoice', themeKey: 'invoice', serialNo: serial, verifyText: `${serial}|${inv.id}|${tot.grand.toFixed(2)}`, innerBodyHTML: inner }));
        },
        async printExpenseStatement(fromDate, toDate) {
            const serial = await StorageModule.nextUniqueSerial('HF-EXP');
            const list = StorageModule.state.expenses.filter(ex => (!fromDate || ex.date >= fromDate) && (!toDate || ex.date <= toDate));
            const total = list.reduce((s, e) => s + e.amount, 0), theme = StorageModule.state.settings.docThemes.expense;
            const rows = list.map((ex, i) => `<tr style="border-bottom:1px solid #e2e8f0;"><td style="padding:5px;">${i+1}</td><td style="padding:5px;">${Utils.formatDateIN(ex.date)}</td><td style="padding:5px;font-weight:700;">${Utils.esc(ex.category)}</td><td style="padding:5px;font-weight:800;">${Utils.esc(ex.title)}</td><td style="padding:5px;">${Utils.esc(ex.mode)}</td><td style="padding:5px;text-align:right;font-weight:900;">${Utils.inr(ex.amount)}</td></tr>`).join('');
            const inner = `<div style="display:flex;justify-content:space-between;background:#fff1f2;border:1.5px solid ${theme.primary};border-radius:10px;padding:10px;margin-bottom:12px;"><div><b>Period:</b> ${Utils.formatDateIN(fromDate)} to ${Utils.formatDateIN(toDate)}</div><div><b style="color:${theme.primary};font-size:13px;">Total Expense: ${Utils.inr(total)}</b></div></div><table style="width:100%;border-collapse:collapse;"><thead><tr style="background:${theme.primary};color:#fff;font-size:10px;"><th style="padding:6px;text-align:left;">#</th><th style="padding:6px;text-align:left;">Date</th><th style="padding:6px;text-align:left;">Category</th><th style="padding:6px;text-align:left;">Description</th><th style="padding:6px;text-align:left;">Mode</th><th style="padding:6px;text-align:right;">Amount</th></tr></thead><tbody>${rows}</tbody></table>`;
            this.openPreview(`Expense Statement`, this.buildDecoratedSheet({ docType: 'expense', themeKey: 'expense', serialNo: serial, verifyText: `${serial}|EXPENSE|${total.toFixed(2)}`, innerBodyHTML: inner }));
        },
        async printMonthlyPayrollReport(monthISO) {
            const serial = await StorageModule.nextUniqueSerial('HF-PAY');
            let grandNet = 0;
            const rows = StorageModule.state.employees.map((emp, idx) => {
                const c = PayrollModule.calcMonthlyForEmployee(emp, monthISO); grandNet += c.netPayable;
                return `<tr style="border-bottom:1px solid #e2e8f0;"><td style="padding:6px;">${idx+1}</td><td style="padding:6px;font-weight:800;">${Utils.esc(emp.name)} (${Utils.esc(emp.id)})</td><td style="padding:6px;text-align:right;">${Utils.inr(emp.wage)}</td><td style="padding:6px;text-align:center;">${c.pDays}P/${c.hdDays}HD</td><td style="padding:6px;text-align:center;font-family:monospace;">${Utils.secondsToHMS(c.otSec)}</td><td style="padding:6px;text-align:right;">${Utils.inr(c.gross)}</td><td style="padding:6px;text-align:right;color:#be123c;">-${Utils.inr(c.deductions)}</td><td style="padding:6px;text-align:right;font-weight:900;color:#15803d;">${Utils.inr(c.netPayable)}</td></tr>`;
            }).join('');
            const inner = `<div style="display:flex;justify-content:space-between;background:#f0f9ff;border:1.5px solid #0284c7;border-radius:10px;padding:10px;margin-bottom:12px;"><div><b>Month:</b> ${Utils.esc(monthISO)}</div><div><b>Total Net Payable:</b> <span style="font-size:13px;font-weight:900;color:#0369a1;">${Utils.inr(grandNet)}</span></div></div><table style="width:100%;border-collapse:collapse;"><thead><tr style="background:#0f172a;color:#fff;font-size:10px;"><th style="padding:6px;text-align:left;">#</th><th style="padding:6px;text-align:left;">Employee</th><th style="padding:6px;text-align:right;">Rate</th><th style="padding:6px;text-align:center;">Days</th><th style="padding:6px;text-align:center;">OT</th><th style="padding:6px;text-align:right;">Gross</th><th style="padding:6px;text-align:right;">Adv/Paid</th><th style="padding:6px;text-align:right;">Net</th></tr></thead><tbody>${rows}</tbody></table>`;
            this.openPreview(`Monthly Payroll (${monthISO})`, this.buildDecoratedSheet({ docType: 'report', themeKey: 'letterhead', serialNo: serial, verifyText: `${serial}|PAYROLL|${monthISO}`, innerBodyHTML: inner }));
        },
        async printDailyAttendanceSheet(dateStr) {
            const serial = await StorageModule.nextUniqueSerial('HF-ATT');
            const dayLog = StorageModule.state.attendance[dateStr] || {};
            const rows = StorageModule.state.employees.map((emp, idx) => {
                const r = dayLog[emp.id] || { status: 'A', inTime: '-', outTime: '-', otSeconds: 0 };
                return `<tr style="border-bottom:1px solid #e2e8f0;"><td style="padding:6px;">${idx+1}</td><td style="padding:6px;font-weight:800;">${Utils.esc(emp.name)} (${Utils.esc(emp.id)})</td><td style="padding:6px;">${Utils.esc(emp.role)}</td><td style="padding:6px;text-align:center;font-weight:900;">${r.status}</td><td style="padding:6px;text-align:center;">${r.inTime||'-'} - ${r.outTime||'-'}</td><td style="padding:6px;text-align:right;font-family:monospace;">${Utils.secondsToHMS(r.otSeconds)}</td></tr>`;
            }).join('');
            const inner = `<div style="background:#f8fafc;border:1.5px solid #0284c7;border-radius:10px;padding:10px;margin-bottom:12px;"><b>Daily Attendance Date:</b> ${Utils.formatDateIN(dateStr)}</div><table style="width:100%;border-collapse:collapse;"><thead><tr style="background:#0f172a;color:#fff;font-size:10px;"><th style="padding:6px;text-align:left;">#</th><th style="padding:6px;text-align:left;">Worker</th><th style="padding:6px;text-align:left;">Trade</th><th style="padding:6px;text-align:center;">Status</th><th style="padding:6px;text-align:center;">Timing</th><th style="padding:6px;text-align:right;">OT</th></tr></thead><tbody>${rows}</tbody></table>`;
            this.openPreview(`Daily Attendance (${dateStr})`, this.buildDecoratedSheet({ docType: 'report', themeKey: 'letterhead', serialNo: serial, customBannerTitle: 'DAILY WORKSHOP ATTENDANCE SHEET', verifyText: `${serial}|ATT|${dateStr}`, innerBodyHTML: inner }));
        },
        async printSalarySlip(empId, monthISO) {
            const emp = StorageModule.state.employees.find(e => e.id === empId); if (!emp) return;
            const c = PayrollModule.calcMonthlyForEmployee(emp, monthISO);
            const serial = await StorageModule.nextUniqueSerial('HF-SLP');
            const inner = `<div style="background:#f8fafc;border:1.5px solid #0284c7;border-radius:12px;padding:12px;margin-bottom:14px;display:flex;justify-content:space-between;"><div><div style="font-size:14px;font-weight:900;">${Utils.esc(emp.name)}</div><div>ID: <b>${Utils.esc(emp.id)}</b> | Role: <b>${Utils.esc(emp.role)}</b></div></div><div style="text-align:right;"><div>Month: <b>${Utils.esc(monthISO)}</b></div><div>Rate: <b>${Utils.inr(emp.wage)}/day</b></div></div></div><table style="width:100%;border-collapse:collapse;"><tbody><tr style="border-bottom:1px solid #e2e8f0;"><td style="padding:8px;">Shift Wages (${c.pDays} P + ${c.hdDays} HD)</td><td style="padding:8px;text-align:right;font-weight:800;">${Utils.inr(c.baseWage)}</td></tr><tr style="border-bottom:1px solid #e2e8f0;"><td style="padding:8px;">Overtime (${Utils.secondsToHMS(c.otSec)})</td><td style="padding:8px;text-align:right;font-weight:800;">${Utils.inr(c.otWage)}</td></tr><tr style="border-bottom:1px solid #e2e8f0;color:#be123c;"><td style="padding:8px;">Less: Advance / Paid</td><td style="padding:8px;text-align:right;font-weight:800;">-${Utils.inr(c.deductions)}</td></tr><tr style="background:#ecfdf5;font-size:14px;font-weight:900;color:#065f46;"><td style="padding:10px;">NET SALARY PAYABLE</td><td style="padding:10px;text-align:right;">${Utils.inr(c.netPayable)}</td></tr></tbody></table>`;
            this.openPreview(`Salary Slip - ${emp.name}`, this.buildDecoratedSheet({ docType: 'slip', themeKey: 'letterhead', serialNo: serial, customBannerTitle: 'MONTHLY EMPLOYEE SALARY SLIP', verifyText: `${serial}|SLIP|${emp.id}`, innerBodyHTML: inner }));
        },
        async printEmployeeIdCard(empId) {
            const emp = StorageModule.state.employees.find(e => e.id === empId); if (!emp) return;
            const biz = StorageModule.state.business, serial = await StorageModule.nextUniqueSerial('HF-IDC');
            const cardHtml = `<div style="padding:24px;display:flex;justify-content:center;align-items:center;"><div class="id-card-box" style="display:flex;flex-direction:column;justify-content:space-between;"><div style="background:linear-gradient(90deg,#1e3a8a,#0284c7);color:#fff;padding:6px 10px;display:flex;justify-content:space-between;align-items:center;"><div style="font-size:10px;font-weight:900;">${Utils.esc(biz.name)}</div><div style="font-size:8px;background:#fbbf24;color:#0f172a;padding:1px 6px;border-radius:99px;font-weight:900;">STAFF ID</div></div><div style="padding:8px 10px;display:flex;gap:10px;align-items:center;flex:1;"><div style="width:52px;height:60px;border-radius:8px;background:#e2e8f0;border:1.5px solid #1e3a8a;overflow:hidden;display:flex;align-items:center;justify-content:center;font-weight:900;color:#1e3a8a;flex-shrink:0;">${emp.photo ? `<img src="${emp.photo}" style="width:100%;height:100%;object-fit:cover;">` : Utils.esc(emp.name.slice(0,2).toUpperCase())}</div><div style="flex:1;min-width:0;font-size:9px;line-height:1.35;"><div style="font-size:11.5px;font-weight:900;">${Utils.esc(emp.name)}</div><div style="font-weight:800;color:#0284c7;">${Utils.esc(emp.role)}</div><div>ID: <b>${Utils.esc(emp.id)}</b> | Blood: <b style="color:#be123c;">${Utils.esc(emp.blood||'-')}</b></div><div>Mob: <b>${Utils.esc(emp.mobile||'-')}</b></div></div><div class="qr-mount-box" data-qr-text="${Utils.esc(serial+'|'+emp.id)}" style="width:52px;height:52px;padding:2px;border:1px solid #cbd5e1;border-radius:6px;background:#fff;"></div></div><div style="background:#f1f5f9;border-top:1px solid #cbd5e1;padding:3px 10px;font-size:7.5px;font-weight:700;display:flex;justify-content:space-between;"><span>${Utils.esc(biz.mobile)}</span><span>${Utils.esc(serial)}</span></div></div></div>`;
            this.openPreview(`ID Card - ${emp.name}`, cardHtml);
        }
    };

    /* ==================== 12. SETTINGS & 105 WALLPAPERS STUDIO ==================== */
    const SettingsModule = {
        wallpapers: [],
        activeWpCat: 'all',
        generate105Wallpapers() {
            const list = [];
            [['Cool Slate','#f1f5f9'],['Soft Sky','#f0f9ff'],['Mint Breeze','#ecfdf5'],['Warm Cream','#fffbeb'],['Lavender Mist','#f5f3ff'],['Rose Petal','#fff1f2'],['Peach Glow','#fff7ed'],['Ice Cyan','#ecfeff'],['Sage Leaf','#f0fdf4'],['Pearl Gray','#f8fafc'],['Buttercup','#fefce8'],['Lilac Cloud','#faf5ff'],['Blush Pink','#fdf2f8'],['Powder Blue','#eff6ff'],['Sandstone','#fafaf9'],['Seafoam','#f0fdfa'],['Apricot Silk','#ffedd5'],['Periwinkle','#eef2ff'],['Soft Coral','#ffe4e6'],['Ivory Linen','#fef9c3'],['Mist Teal','#ccfbf1'],['Cloud White','#f4f4f5'],['Soft Indigo','#e0e7ff'],['Pale Emerald','#d1fae5'],['Morning Dew','#e0f2fe']].forEach((c, i) => list.push({ id: `wp-${i+1}`, name: c[0], cat: 'soft', css: c[1], isDark: false }));
            const grads = [['Ocean Horizon','linear-gradient(135deg, #e0f2fe 0%, #bae6fd 50%, #e0e7ff 100%)'],['Emerald Silk','linear-gradient(135deg, #ecfdf5 0%, #a7f3d0 50%, #ccfbf1 100%)'],['Sunset Gold','linear-gradient(135deg, #fffbeb 0%, #fde68a 50%, #fed7aa 100%)'],['Royal Mist','linear-gradient(135deg, #eef2ff 0%, #c7d2fe 50%, #f5d0fe 100%)'],['Rose Quartz','linear-gradient(135deg, #fff1f2 0%, #fecdd3 50%, #fed7aa 100%)']];
            for (let i = 0; i < 30; i++) { const b = grads[i % grads.length]; list.push({ id: `wp-${26+i}`, name: `${b[0]} ${Math.floor(i/5)+1}`, cat: 'gradient', css: b[1].replace(/\d+deg/, `${(110+i*15)%360}deg`), isDark: false }); }
            const pats = [['Blueprint Grid','radial-gradient(#93c5fd 1px, #eff6ff 1px); background-size: 18px 18px'],['Steel Dots','radial-gradient(#cbd5e1 1.2px, #f8fafc 1.2px); background-size: 16px 16px'],['Emerald Graph','linear-gradient(to right, #d1fae5 1px, transparent 1px), linear-gradient(to bottom, #d1fae5 1px, #f0fdf4 1px); background-size: 20px 20px']];
            for (let i = 0; i < 25; i++) { const p = pats[i % pats.length]; list.push({ id: `wp-${56+i}`, name: `${p[0]} #${i+1}`, cat: 'pattern', css: p[1], isDark: false }); }
            const darks = [['Midnight Navy','linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%)'],['Carbon Steel','linear-gradient(135deg, #18181b 0%, #3f3f46 100%)'],['Deep Emerald','linear-gradient(135deg, #022c22 0%, #065f46 100%)']];
            for (let i = 0; i < 25; i++) { const d = darks[i % darks.length]; list.push({ id: `wp-${81+i}`, name: `${d[0]} ${Math.floor(i/3)+1}`, cat: 'dark', css: d[1], isDark: true }); }
            this.wallpapers = list;
        },
        init() {
            this.generate105Wallpapers();
            this.renderDocThemesForm(); this.renderSignatureAndWatermarkForm(); this.renderModuleStudioForm();
            this.renderCustomModulesBuilder();
            this.renderPermissionsAndMaintForm(); this.renderWallpaperGallery(); this.renderGstEmailForm();

            document.getElementById('btnAddCustomModule').addEventListener('click', () => {
                if (!Array.isArray(StorageModule.state.settings.customModules)) StorageModule.state.settings.customModules = [];
                const modId = `cmod_${Date.now().toString(36)}`;
                StorageModule.state.settings.customModules.push({
                    id: modId,
                    enabled: true,
                    icon: '🧩',
                    name: `Custom Module ${StorageModule.state.settings.customModules.length + 1}`,
                    htmlCode: `<div class="bg-white/95 rounded-2xl border border-indigo-200 p-5 shadow-xs space-y-3 text-xs">\n  <h2 class="text-lg font-black text-indigo-950">🧩 Custom Synced Module</h2>\n  <p class="text-slate-600">Total Workers: <b id="cmEmpCount">0</b> | Total Invoices: <b id="cmInvCount">0</b></p>\n  <button type="button" onclick="HF_ERP.toast('Synced with ERP!')" class="px-4 py-2 rounded-xl bg-indigo-700 text-white font-extrabold">Test Live Sync</button>\n</div>`,
                    jsCode: `const st = HF_ERP.getState();\nconst eEl = root.querySelector('#cmEmpCount');\nconst iEl = root.querySelector('#cmInvCount');\nif(eEl) eEl.textContent = st.employees.length;\nif(iEl) iEl.textContent = st.invoices.length;`
                });
                StorageModule.save(true);
                this.renderCustomModulesBuilder();
                App.renderCustomModulesViews();
                App.renderNav();
                DashboardModule.render();
                Utils.toast('Naya Custom Module add ho gaya! Code edit karke Save karein.');
            });

            document.getElementById('btnRecoverLegacyData').addEventListener('click', () => {
                const found = StorageModule.findBestBrowserBackup();
                if (!found || !StorageModule.hasRealRecords(found)) {
                    return Utils.toast('Browser mein koi purana backup nahi mila. 5. Business se .json file restore karein.', true);
                }
                StorageModule.state = StorageModule.mergeStateSafely(StorageModule.state, found);
                StorageModule.save(true);
                App.refreshAll();
                BusinessModule.populateForm();
                BusinessModule.renderHeader();
                Utils.toast('✅ Purana data successfully recover ho gaya!');
            });

            document.getElementById('btnSaveDocThemes').addEventListener('click', () => {
                ['quotation', 'invoice', 'expense', 'letterhead'].forEach(key => {
                    const t = StorageModule.state.settings.docThemes[key];
                    t.shape = document.getElementById(`dt-shape-${key}`).value;
                    t.primary = document.getElementById(`dt-primary-${key}`).value;
                    t.accent = document.getElementById(`dt-accent-${key}`).value;
                    t.bannerTitle = document.getElementById(`dt-banner-${key}`).value.trim();
                    t.clientLabel = document.getElementById(`dt-client-${key}`).value.trim();
                    t.signLabel = document.getElementById(`dt-sign-${key}`).value.trim();
                });
                StorageModule.save(true); Utils.toast('Paper themes saved!');
            });
            document.getElementById('btnSaveSignSettings').addEventListener('click', () => {
                const sc = StorageModule.state.settings.signatureConfig;
                sc.showQuote = document.getElementById('signShowQuote').checked; sc.showInvoice = document.getElementById('signShowInvoice').checked;
                sc.showExpense = document.getElementById('signShowExpense').checked; sc.showReport = document.getElementById('signShowReport').checked;
                sc.showSlip = document.getElementById('signShowSlip').checked; sc.height = Number(document.getElementById('signHeightInput').value) || 48;
                sc.align = document.getElementById('signAlignSelect').value;
                StorageModule.save(true); Utils.toast('Signature placement saved!');
            });
            document.getElementById('btnAddTextWatermark').addEventListener('click', () => {
                StorageModule.state.settings.watermarks.push({ id: Utils.uid('WM'), enabled: true, type: 'text', text: StorageModule.state.business.name || 'HINDUSTAN FABRICATION', image: '', size: 44, rotate: -30, color: '#0284c7', opacity: 0.08, position: 'center', showQuote: true, showInvoice: true, showExpense: true, showReport: true, showSlip: true });
                StorageModule.save(true); this.renderSignatureAndWatermarkForm(); Utils.toast('Text watermark layer added!');
            });
            document.getElementById('addImgWatermarkFile').addEventListener('change', async (e) => {
                const file = e.target.files?.[0]; if (!file) return;
                const imgData = await Utils.readImageFile(file, 500);
                StorageModule.state.settings.watermarks.push({ id: Utils.uid('WM'), enabled: true, type: 'image', text: file.name, image: imgData, size: 65, rotate: 0, color: '#0f172a', opacity: 0.12, position: 'center', showQuote: true, showInvoice: true, showExpense: true, showReport: true, showSlip: true });
                StorageModule.save(true); this.renderSignatureAndWatermarkForm(); e.target.value = ''; Utils.toast('Image watermark added!');
            });
            document.getElementById('btnSaveWatermark').addEventListener('click', () => { StorageModule.save(true); Utils.toast('Watermarks saved!'); });
            document.getElementById('btnSaveModuleStudio').addEventListener('click', () => {
                const ml = StorageModule.state.settings.moduleLayout;
                ml.shape = document.getElementById('modTabShapeSelect').value; ml.align = document.getElementById('modNavAlignSelect').value; ml.lineStyle = document.getElementById('modLineStyleSelect').value;
                ml.order.forEach(k => { const inp = document.getElementById(`mod-label-${k}`); if (inp && inp.value.trim()) ml.labels[k] = inp.value.trim(); });
                StorageModule.save(true); App.renderNav(); DashboardModule.render(); Utils.toast('Module layout applied!');
            });
            document.getElementById('btnSavePermissions').addEventListener('click', () => {
                const perms = StorageModule.state.settings.permissions;
                Object.keys(perms).forEach(k => { const cb = document.getElementById(`perm-cb-${k}`); if (cb) perms[k] = k === 'settings' ? true : cb.checked; });
                StorageModule.save(true); App.renderNav(); DashboardModule.render(); Utils.toast('Permissions saved!');
            });
            document.getElementById('btnSaveMaint').addEventListener('click', () => {
                const m = StorageModule.state.settings.maintenance;
                m.enabled = document.getElementById('maintEnabledCheck').checked; m.message = document.getElementById('maintMsgInput').value.trim();
                StorageModule.save(true); this.applyPermissionsAndMaintenance(); Utils.toast('Maintenance updated!');
            });
            document.getElementById('btnRecalcAllOt').addEventListener('click', () => {
                Object.values(StorageModule.state.attendance).forEach(dm => Object.values(dm).forEach(r => { if (r.inTime && r.outTime) r.otSeconds = Utils.calcOtSeconds(r.inTime, r.outTime); }));
                StorageModule.save(true); App.refreshAll(); Utils.toast('All OT recalculated!');
            });
            document.getElementById('btnFactoryReset').addEventListener('click', () => {
                Utils.confirm('Clear All Data?', 'Kya aap sabhi records clear karke bilkul fresh shuruat karna chahte hain?', async () => {
                    localStorage.removeItem(StorageModule.LOCAL_MIRROR_KEY);
                    const res = await fetch('/api/reset', { method: 'POST', headers: StorageModule.authHeaders() });
                    if (res.ok) {
                        const data = await res.json();
                        StorageModule.state = data.state;
                        App.refreshAll(); BusinessModule.populateForm();
                        Utils.toast('Fresh Clean Database Ready!');
                    }
                });
            });
            document.querySelectorAll('#wpCatButtons button').forEach(btn => {
                btn.addEventListener('click', () => {
                    this.activeWpCat = btn.getAttribute('data-wp-cat');
                    document.querySelectorAll('#wpCatButtons button').forEach(b => b.className = b === btn ? 'px-2.5 py-1 rounded-lg bg-blue-900 text-white text-[11px] font-extrabold' : 'px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 text-[11px] font-extrabold');
                    this.renderWallpaperGallery();
                });
            });
            document.getElementById('customWallpaperFile').addEventListener('change', async (e) => {
                const file = e.target.files?.[0]; if (!file) return;
                StorageModule.state.settings.wallpaper.customImage = await Utils.readImageFile(file, 1400);
                StorageModule.state.settings.wallpaper.selectedId = 'custom';
                StorageModule.save(true); this.applyWallpaper(); this.renderWallpaperGallery(); Utils.toast('Custom wallpaper applied!');
            });
            document.getElementById('btnResetWallpaper').addEventListener('click', () => {
                StorageModule.state.settings.wallpaper = { selectedId: 'wp-26', customImage: '' };
                StorageModule.save(true); this.applyWallpaper(); this.renderWallpaperGallery();
            });
            document.getElementById('btnSaveGstEmailConfig').addEventListener('click', () => {
                const g = StorageModule.state.settings.gstEmailConfig;
                g.gstHeader = document.getElementById('gstShowHeader').checked; g.gstInvoice = document.getElementById('gstShowInvoice').checked;
                g.gstQuote = document.getElementById('gstShowQuote').checked; g.gstReport = document.getElementById('gstShowReport').checked;
                g.gstSlip = document.getElementById('gstShowSlip').checked; g.gstExpense = document.getElementById('gstShowExpense').checked;
                g.emailHeader = document.getElementById('emailShowHeader').checked; g.emailInvoice = document.getElementById('emailShowInvoice').checked;
                g.emailQuote = document.getElementById('emailShowQuote').checked; g.emailReport = document.getElementById('emailShowReport').checked;
                g.emailSlip = document.getElementById('emailShowSlip').checked; g.emailExpense = document.getElementById('emailShowExpense').checked;
                StorageModule.save(true); BusinessModule.renderHeader(); Utils.toast('GST & Email display settings saved!');
            });
        },
        renderDocThemesForm() {
            const meta = [
                { key: 'quotation', title: '📐 Quotation Paper', shapes: [['architectural', 'Angular Architectural'], ['curved-wave', 'Curved Wave'], ['royal-corner', 'Royal Corner Frame'], ['ledger-diagonal', 'Diagonal Ledger']] },
                { key: 'invoice', title: '🧾 Tax Invoice Paper', shapes: [['royal-corner', 'Royal Gold Corner'], ['architectural', 'Angular Architectural'], ['curved-wave', 'Curved Wave'], ['ledger-diagonal', 'Diagonal Ledger']] },
                { key: 'expense', title: '💸 Expense Sheet Paper', shapes: [['ledger-diagonal', 'Diagonal Ledger'], ['curved-wave', 'Curved Wave'], ['architectural', 'Angular Architectural'], ['royal-corner', 'Royal Corner Frame']] },
                { key: 'letterhead', title: '📊 Attendance Slips & Reports', shapes: [['curved-wave', 'Curved Wave Rainbow'], ['architectural', 'Angular Architectural'], ['royal-corner', 'Royal Corner Frame'], ['ledger-diagonal', 'Diagonal Ledger']] }
            ];
            document.getElementById('docThemesCustomizerGrid').innerHTML = meta.map(m => {
                const t = StorageModule.state.settings.docThemes[m.key];
                return `<div class="p-3.5 rounded-2xl bg-slate-50 border border-slate-200 space-y-2.5"><div class="font-black text-slate-900">${m.title}</div><div class="grid grid-cols-3 gap-2"><div class="col-span-2"><label class="block text-[10px] font-bold text-slate-500">Shape</label><select id="dt-shape-${m.key}" class="w-full px-2 py-1.5 rounded-lg border border-slate-300 font-bold bg-white">${m.shapes.map(s=>`<option value="${s[0]}" ${t.shape===s[0]?'selected':''}>${s[1]}</option>`).join('')}</select></div><div class="flex gap-1.5"><div class="flex-1"><label class="block text-[10px] font-bold text-slate-500">Primary</label><input type="color" id="dt-primary-${m.key}" value="${t.primary}" class="w-full h-8 rounded-lg border border-slate-300"></div><div class="flex-1"><label class="block text-[10px] font-bold text-slate-500">Accent</label><input type="color" id="dt-accent-${m.key}" value="${t.accent}" class="w-full h-8 rounded-lg border border-slate-300"></div></div></div><div class="grid grid-cols-1 sm:grid-cols-3 gap-2"><div><label class="block text-[10px] font-bold text-slate-500">Banner Text</label><input type="text" id="dt-banner-${m.key}" value="${Utils.esc(t.bannerTitle)}" class="w-full px-2 py-1 rounded-lg border border-slate-300 font-bold"></div><div><label class="block text-[10px] font-bold text-slate-500">Section Label</label><input type="text" id="dt-client-${m.key}" value="${Utils.esc(t.clientLabel)}" class="w-full px-2 py-1 rounded-lg border border-slate-300 font-bold"></div><div><label class="block text-[10px] font-bold text-slate-500">Signatory</label><input type="text" id="dt-sign-${m.key}" value="${Utils.esc(t.signLabel)}" class="w-full px-2 py-1 rounded-lg border border-slate-300 font-bold"></div></div></div>`;
            }).join('');
        },
        renderSignatureAndWatermarkForm() {
            const sc = StorageModule.state.settings.signatureConfig;
            document.getElementById('signShowQuote').checked = sc.showQuote !== false; document.getElementById('signShowInvoice').checked = sc.showInvoice !== false;
            document.getElementById('signShowExpense').checked = sc.showExpense !== false; document.getElementById('signShowReport').checked = sc.showReport !== false;
            document.getElementById('signShowSlip').checked = sc.showSlip !== false; document.getElementById('signHeightInput').value = sc.height || 48;
            document.getElementById('signAlignSelect').value = sc.align || 'right';

            const wms = StorageModule.state.settings.watermarks || [];
            document.getElementById('multiWatermarksList').innerHTML = wms.map((w, idx) => `
                <div class="p-3.5 rounded-2xl bg-slate-50 border border-slate-200 space-y-2.5">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <div class="flex items-center gap-2"><input type="checkbox" ${w.enabled ? 'checked' : ''} onchange="SettingsModule.updateWatermarkField(${idx}, 'enabled', this.checked)"><span class="px-2 py-0.5 rounded-md font-black text-[10px] ${w.type === 'image' ? 'bg-indigo-100 text-indigo-900' : 'bg-sky-100 text-sky-900'}">LAYER #${idx+1} • ${w.type === 'image' ? '🖼️ IMAGE' : '🔤 TEXT'}</span></div>
                        <button type="button" onclick="SettingsModule.deleteWatermarkLayer(${idx})" class="px-2.5 py-1 rounded-lg bg-rose-100 text-rose-800 font-extrabold text-[11px]">🗑 Remove</button>
                    </div>
                    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 items-end">
                        <div class="lg:col-span-2">${w.type === 'image' ? `<div class="flex items-center gap-2 bg-white p-1.5 rounded-xl border border-slate-300"><img src="${w.image}" class="w-10 h-10 object-contain rounded"><label class="px-2.5 py-1 rounded-lg bg-indigo-700 text-white font-bold cursor-pointer text-[11px]">Change Image<input type="file" accept="image/*" onchange="SettingsModule.replaceWatermarkImage(${idx}, this)" class="hidden"></label></div>` : `<div><label class="block text-[10px] font-bold text-slate-500">Watermark Text</label><input type="text" value="${Utils.esc(w.text || '')}" oninput="SettingsModule.updateWatermarkField(${idx}, 'text', this.value)" class="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 font-extrabold"></div>`}</div>
                        <div><label class="block text-[10px] font-bold text-slate-500">Size: <b>${w.size}</b></label><input type="range" min="16" max="130" value="${w.size || 48}" oninput="SettingsModule.updateWatermarkField(${idx}, 'size', Number(this.value)); this.previousElementSibling.querySelector('b').textContent=this.value;" class="w-full"></div>
                        <div><label class="block text-[10px] font-bold text-slate-500">Rotate: <b>${w.rotate}°</b></label><input type="range" min="-180" max="180" value="${w.rotate || 0}" oninput="SettingsModule.updateWatermarkField(${idx}, 'rotate', Number(this.value)); this.previousElementSibling.querySelector('b').textContent=this.value+'°';" class="w-full"></div>
                        <div><label class="block text-[10px] font-bold text-slate-500">Opacity: <b>${Math.round((w.opacity || 0.08) * 100)}%</b></label><input type="range" min="0.03" max="1" step="0.01" value="${w.opacity || 0.08}" oninput="SettingsModule.updateWatermarkField(${idx}, 'opacity', Number(this.value)); this.previousElementSibling.querySelector('b').textContent=Math.round(this.value*100)+'%';" class="w-full"></div>
                        <div class="flex gap-2">${w.type === 'text' ? `<div class="w-12"><label class="block text-[10px] font-bold text-slate-500">Colour</label><input type="color" value="${w.color || '#0f172a'}" onchange="SettingsModule.updateWatermarkField(${idx}, 'color', this.value)" class="w-full h-8 rounded-lg border border-slate-300"></div>` : ''}<div class="flex-1"><label class="block text-[10px] font-bold text-slate-500">Position</label><select onchange="SettingsModule.updateWatermarkField(${idx}, 'position', this.value)" class="w-full px-2 py-1.5 rounded-lg border border-slate-300 font-bold bg-white">${['center','tiled','top-left','top-right','bottom-left','bottom-right'].map(p=>`<option value="${p}" ${w.position===p?'selected':''}>${p}</option>`).join('')}</select></div></div>
                    </div>
                    <div class="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-200/80 text-[11px] font-bold text-slate-700">
                        <span class="text-slate-500">Show On:</span>
                        <label class="flex items-center gap-1"><input type="checkbox" ${w.showQuote !== false ? 'checked' : ''} onchange="SettingsModule.updateWatermarkField(${idx}, 'showQuote', this.checked)"> 📐 Quotation</label>
                        <label class="flex items-center gap-1"><input type="checkbox" ${w.showInvoice !== false ? 'checked' : ''} onchange="SettingsModule.updateWatermarkField(${idx}, 'showInvoice', this.checked)"> 🧾 Tax Invoice</label>
                        <label class="flex items-center gap-1"><input type="checkbox" ${w.showExpense !== false ? 'checked' : ''} onchange="SettingsModule.updateWatermarkField(${idx}, 'showExpense', this.checked)"> 💸 Expense</label>
                        <label class="flex items-center gap-1"><input type="checkbox" ${w.showReport !== false ? 'checked' : ''} onchange="SettingsModule.updateWatermarkField(${idx}, 'showReport', this.checked)"> 📊 Att. Slips & Reports</label>
                        <label class="flex items-center gap-1"><input type="checkbox" ${w.showSlip !== false ? 'checked' : ''} onchange="SettingsModule.updateWatermarkField(${idx}, 'showSlip', this.checked)"> 💳 Salary Slip</label>
                    </div>
                </div>`).join('') || `<div class="p-4 text-center text-slate-400 font-bold">No watermarks added.</div>`;
        },
        updateWatermarkField(idx, field, val) {
            if (StorageModule.state.settings.watermarks[idx]) { StorageModule.state.settings.watermarks[idx][field] = val; StorageModule.save(); }
        },
        async replaceWatermarkImage(idx, inputEl) {
            const f = inputEl.files?.[0]; if (!f) return;
            this.updateWatermarkField(idx, 'image', await Utils.readImageFile(f, 500));
            this.renderSignatureAndWatermarkForm();
        },
        deleteWatermarkLayer(idx) {
            StorageModule.state.settings.watermarks.splice(idx, 1); StorageModule.save(); this.renderSignatureAndWatermarkForm();
        },
        renderCustomModulesBuilder() {
            const list = StorageModule.state.settings.customModules || [];
            const box = document.getElementById('customModulesBuilderList');
            if (!box) return;
            if (!list.length) {
                box.innerHTML = `<div class="p-4 rounded-xl bg-slate-50 border border-dashed border-slate-300 text-center text-slate-500 font-bold">Abhi koi Custom Module nahi hai. Upar "+ Add New Custom Module" par click karke naya code module banayein.</div>`;
                return;
            }
            box.innerHTML = list.map((cm, idx) => `
                <div class="p-3.5 rounded-2xl bg-slate-50 border border-indigo-200 space-y-2.5">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <div class="flex items-center gap-2">
                            <input type="checkbox" ${cm.enabled !== false ? 'checked' : ''} onchange="SettingsModule.updateCustomModule(${idx}, 'enabled', this.checked)">
                            <input type="text" value="${Utils.esc(cm.icon || '🧩')}" oninput="SettingsModule.updateCustomModule(${idx}, 'icon', this.value)" class="w-12 px-2 py-1 rounded-lg border border-slate-300 text-center font-bold bg-white" title="Icon">
                            <input type="text" value="${Utils.esc(cm.name || '')}" oninput="SettingsModule.updateCustomModule(${idx}, 'name', this.value)" class="px-3 py-1 rounded-lg border border-slate-300 font-black bg-white" placeholder="Module Tab Name">
                        </div>
                        <div class="flex gap-1.5">
                            <button type="button" onclick="SettingsModule.saveAndOpenCustomModule(${idx})" class="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-extrabold text-[11px]">▶ Save & Open Tab</button>
                            <button type="button" onclick="SettingsModule.deleteCustomModule(${idx})" class="px-2.5 py-1 rounded-lg bg-rose-100 text-rose-800 font-extrabold text-[11px]">🗑</button>
                        </div>
                    </div>
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                        <div>
                            <label class="block text-[10px] font-extrabold text-slate-600 mb-1">HTML / UI Code:</label>
                            <textarea rows="5" oninput="SettingsModule.updateCustomModule(${idx}, 'htmlCode', this.value)" class="w-full p-2 rounded-xl border border-slate-300 font-mono text-[11px] bg-white">${Utils.esc(cm.htmlCode || '')}</textarea>
                        </div>
                        <div>
                            <label class="block text-[10px] font-extrabold text-slate-600 mb-1">JavaScript Sync Logic (<code>root</code> & <code>HF_ERP</code> available):</label>
                            <textarea rows="5" oninput="SettingsModule.updateCustomModule(${idx}, 'jsCode', this.value)" class="w-full p-2 rounded-xl border border-slate-300 font-mono text-[11px] bg-slate-900 text-emerald-300">${Utils.esc(cm.jsCode || '')}</textarea>
                        </div>
                    </div>
                </div>
            `).join('');
        },
        updateCustomModule(idx, field, val) {
            const list = StorageModule.state.settings.customModules || [];
            if (!list[idx]) return;
            list[idx][field] = val;
            StorageModule.save();
            App.renderCustomModulesViews();
            App.renderNav();
            DashboardModule.render();
        },
        saveAndOpenCustomModule(idx) {
            const cm = (StorageModule.state.settings.customModules || [])[idx];
            if (!cm) return;
            StorageModule.save(true);
            App.renderCustomModulesViews();
            App.switchTab(cm.id);
            Utils.toast(`${cm.name} live & synced!`);
        },
        deleteCustomModule(idx) {
            StorageModule.state.settings.customModules.splice(idx, 1);
            StorageModule.save(true);
            this.renderCustomModulesBuilder();
            App.renderCustomModulesViews();
            App.renderNav();
            DashboardModule.render();
        },
        moveModuleOrder(index, dir) {
            const arr = StorageModule.state.settings.moduleLayout.order, target = index + dir;
            if (target < 0 || target >= arr.length) return;
            [arr[index], arr[target]] = [arr[target], arr[index]];
            StorageModule.save(); this.renderModuleStudioForm(); App.renderNav(); DashboardModule.render();
        },
        renderModuleStudioForm() {
            const ml = StorageModule.state.settings.moduleLayout;
            document.getElementById('modTabShapeSelect').value = ml.shape || 'rounded';
            document.getElementById('modNavAlignSelect').value = ml.align || 'justify-start';
            document.getElementById('modLineStyleSelect').value = ml.lineStyle || 'bottom-thin';
            document.getElementById('moduleStudioList').innerHTML = ml.order.map((key, idx) => `<div class="flex items-center gap-2 bg-slate-50 p-2 rounded-xl border border-slate-200"><div class="flex gap-1"><button type="button" onclick="SettingsModule.moveModuleOrder(${idx}, -1)" class="px-2 py-1 rounded bg-white border border-slate-300 font-black">⬆️</button><button type="button" onclick="SettingsModule.moveModuleOrder(${idx}, 1)" class="px-2 py-1 rounded bg-white border border-slate-300 font-black">⬇️</button></div><input type="text" id="mod-label-${key}" value="${Utils.esc(ml.labels[key] || key)}" class="flex-1 px-2.5 py-1 rounded-lg border border-slate-300 font-extrabold"><span class="text-[10px] font-mono text-slate-400 uppercase">${key}</span></div>`).join('');
        },
        renderPermissionsAndMaintForm() {
            const perms = StorageModule.state.settings.permissions, labels = StorageModule.state.settings.moduleLayout.labels;
            document.getElementById('permCheckboxesGrid').innerHTML = Object.keys(perms).map(k => `<label class="flex items-center gap-2"><input type="checkbox" id="perm-cb-${k}" ${perms[k] ? 'checked' : ''} ${k === 'settings' ? 'disabled' : ''}><span>${Utils.esc(labels[k] || k)}</span></label>`).join('');
            const m = StorageModule.state.settings.maintenance;
            document.getElementById('maintEnabledCheck').checked = !!m.enabled;
            document.getElementById('maintMsgInput').value = m.message || '';
        },
        renderWallpaperGallery() {
            const wpState = StorageModule.state.settings.wallpaper;
            const filtered = this.activeWpCat === 'all' ? this.wallpapers : this.wallpapers.filter(w => w.cat === this.activeWpCat);
            const activeObj = this.wallpapers.find(w => w.id === wpState.selectedId);
            document.getElementById('activeWallpaperLabel').textContent = wpState.selectedId === 'custom' ? 'Custom Uploaded Photo' : (activeObj ? activeObj.name : 'Ocean Horizon');
            document.getElementById('wallpaperGalleryGrid').innerHTML = filtered.map(wp => `<button type="button" onclick="SettingsModule.selectWallpaper('${wp.id}')" style="background:${wp.css};" class="h-14 rounded-xl border-2 ${wpState.selectedId === wp.id ? 'border-blue-600 ring-2 ring-blue-300' : 'border-slate-300'} p-1 flex items-end overflow-hidden text-left transition"><span class="text-[8px] font-extrabold px-1 rounded truncate w-full ${wp.isDark ? 'bg-black/60 text-white' : 'bg-white/85 text-slate-900'}">${Utils.esc(wp.name)}</span></button>`).join('');
        },
        selectWallpaper(id) { StorageModule.state.settings.wallpaper.selectedId = id; StorageModule.save(); this.applyWallpaper(); this.renderWallpaperGallery(); },
        applyWallpaper() {
            const wpState = StorageModule.state.settings.wallpaper;
            if (wpState.selectedId === 'custom' && wpState.customImage) { document.body.style.background = `url('${wpState.customImage}') center/cover fixed no-repeat`; return; }
            const found = this.wallpapers.find(w => w.id === wpState.selectedId);
            if (found) {
                if (found.css.includes(';')) {
                    const [bgVal, bgSize] = found.css.split(';');
                    document.body.style.background = bgVal;
                    if (bgSize) document.body.style.backgroundSize = bgSize.replace('background-size:', '').trim();
                } else document.body.style.background = found.css;
            }
        },
        renderGstEmailForm() {
            const g = StorageModule.state.settings.gstEmailConfig;
            document.getElementById('gstShowHeader').checked = g.gstHeader !== false; document.getElementById('gstShowInvoice').checked = g.gstInvoice !== false;
            document.getElementById('gstShowQuote').checked = g.gstQuote !== false; document.getElementById('gstShowReport').checked = g.gstReport !== false;
            document.getElementById('gstShowSlip').checked = g.gstSlip !== false; document.getElementById('gstShowExpense').checked = g.gstExpense !== false;
            document.getElementById('emailShowHeader').checked = g.emailHeader !== false; document.getElementById('emailShowInvoice').checked = g.emailInvoice !== false;
            document.getElementById('emailShowQuote').checked = g.emailQuote !== false; document.getElementById('emailShowReport').checked = g.emailReport !== false;
            document.getElementById('emailShowSlip').checked = g.emailSlip !== false; document.getElementById('emailShowExpense').checked = g.emailExpense !== false;
        },
        applyPermissionsAndMaintenance() {
            const m = StorageModule.state.settings.maintenance, banner = document.getElementById('maintenanceBanner');
            if (m.enabled) { document.getElementById('maintenanceBannerText').textContent = m.message || 'Maintenance Mode Active'; banner.classList.remove('hidden'); }
            else banner.classList.add('hidden');
        }
    };

    /* ==================== 13. DASHBOARD MODULE ==================== */
    const DashboardModule = {
        init() {
            document.getElementById('dashPrintAttMasterBtn').addEventListener('click', () => PrintModule.printTotalAttendanceRegister(Utils.currentMonthISO()));
            document.getElementById('dashPrintPayrollBtn').addEventListener('click', () => PrintModule.printMonthlyPayrollReport(Utils.currentMonthISO()));
            document.getElementById('dashPrintExpenseBtn').addEventListener('click', () => PrintModule.printExpenseStatement(`${Utils.currentMonthISO()}-01`, Utils.todayISO()));
        },
        render() {
            const today = Utils.todayISO(), monthISO = Utils.currentMonthISO(), emps = StorageModule.state.employees, dayLog = StorageModule.state.attendance[today] || {};
            let todayPresent = 0; emps.forEach(e => { if (dayLog[e.id]?.status === 'P') todayPresent++; });
            let monthNetPayroll = 0, monthGrossPayroll = 0, monthAdv = 0;
            emps.forEach(e => { const c = PayrollModule.calcMonthlyForEmployee(e, monthISO); monthNetPayroll += c.netPayable; monthGrossPayroll += c.gross; monthAdv += c.deductions; });
            const quotesTotal = StorageModule.state.quotations.reduce((s, q) => s + QuotationsModule.calcTotals(q).grand, 0);
            let invBilled = 0, invReceived = 0;
            StorageModule.state.invoices.forEach(inv => { invBilled += QuotationsModule.calcTotals(inv).grand; invReceived += Number(inv.paidAmount) || 0; });
            const invDue = Math.max(0, invBilled - invReceived);
            const monthExpenses = StorageModule.state.expenses.filter(ex => ex.date.startsWith(monthISO)).reduce((s, ex) => s + ex.amount, 0);

            document.getElementById('dashKpiGrid').innerHTML = `
                <div class="bg-gradient-to-br from-emerald-600 to-teal-700 text-white p-3.5 rounded-2xl shadow-sm"><div class="text-[10px] font-extrabold text-emerald-100 uppercase">Today Present</div><div class="text-xl font-black mt-0.5">${todayPresent} / ${emps.length}</div></div>
                <div class="bg-gradient-to-br from-blue-700 to-indigo-800 text-white p-3.5 rounded-2xl shadow-sm"><div class="text-[10px] font-extrabold text-blue-100 uppercase">Month Salary Due</div><div class="text-lg font-black mt-0.5">${Utils.inr(monthNetPayroll)}</div></div>
                <div class="bg-gradient-to-br from-teal-700 to-emerald-800 text-white p-3.5 rounded-2xl shadow-sm"><div class="text-[10px] font-extrabold text-teal-100 uppercase">Quotations Value</div><div class="text-lg font-black mt-0.5">${Utils.inr(quotesTotal)}</div></div>
                <div class="bg-gradient-to-br from-indigo-700 to-purple-800 text-white p-3.5 rounded-2xl shadow-sm"><div class="text-[10px] font-extrabold text-indigo-100 uppercase">Invoices Billed</div><div class="text-lg font-black mt-0.5">${Utils.inr(invBilled)}</div></div>
                <div class="bg-gradient-to-br from-amber-500 to-orange-600 text-white p-3.5 rounded-2xl shadow-sm"><div class="text-[10px] font-extrabold text-amber-100 uppercase">Customer Due</div><div class="text-lg font-black mt-0.5">${Utils.inr(invDue)}</div></div>
                <div class="bg-gradient-to-br from-rose-600 to-pink-700 text-white p-3.5 rounded-2xl shadow-sm"><div class="text-[10px] font-extrabold text-rose-100 uppercase">Month Expenses</div><div class="text-lg font-black mt-0.5">${Utils.inr(monthExpenses)}</div></div>`;

            const modStyles = {
                attendance: { icon: '📅', bg: 'from-sky-50 to-blue-50 border-blue-200 hover:from-blue-600 hover:to-indigo-700' },
                staff: { icon: '👷', bg: 'from-indigo-50 to-purple-50 border-indigo-200 hover:from-indigo-600 hover:to-purple-700' },
                payroll: { icon: '💰', bg: 'from-amber-50 to-yellow-50 border-amber-200 hover:from-amber-500 hover:to-orange-600' },
                reports: { icon: '📊', bg: 'from-cyan-50 to-sky-50 border-cyan-200 hover:from-cyan-600 hover:to-blue-700' },
                business: { icon: '🏢', bg: 'from-slate-50 to-zinc-100 border-slate-300 hover:from-slate-800 hover:to-slate-900' },
                quotations: { icon: '📐', bg: 'from-emerald-50 to-teal-50 border-emerald-200 hover:from-emerald-600 hover:to-teal-700' },
                invoices: { icon: '🧾', bg: 'from-orange-50 to-amber-50 border-orange-200 hover:from-blue-900 hover:to-indigo-950' },
                expenses: { icon: '💸', bg: 'from-rose-50 to-pink-50 border-rose-200 hover:from-rose-600 hover:to-pink-700' },
                settings: { icon: '⚙️', bg: 'from-violet-50 to-fuchsia-50 border-violet-200 hover:from-violet-700 hover:to-purple-800' }
            };
            const ml = StorageModule.state.settings.moduleLayout, perms = StorageModule.state.settings.permissions;
            const builtInCards = ml.order.filter(k => k !== 'dashboard' && perms[k] !== false).map(k => {
                const st = modStyles[k] || { icon: '📁', bg: 'from-slate-50 to-slate-100 border-slate-200 hover:from-blue-800 hover:to-blue-900' };
                return `<button type="button" onclick="App.switchTab('${k}')" class="p-3.5 rounded-2xl bg-gradient-to-br ${st.bg} hover:text-white border text-left transition group shadow-2xs"><div class="text-xl mb-1">${st.icon}</div><div class="text-xs font-black group-hover:text-white text-slate-900">${Utils.esc(ml.labels[k] || k)}</div><div class="text-[10px] font-semibold text-slate-500 group-hover:text-white/90">Open Module →</div></button>`;
            }).join('');
            const customCards = (StorageModule.state.settings.customModules || []).filter(cm => cm.enabled !== false).map(cm => `
                <button type="button" onclick="App.switchTab('${cm.id}')" class="p-3.5 rounded-2xl bg-gradient-to-br from-indigo-50 to-sky-50 border-indigo-200 hover:from-indigo-700 hover:to-blue-800 hover:text-white border text-left transition group shadow-2xs">
                    <div class="text-xl mb-1">${Utils.esc(cm.icon || '🧩')}</div>
                    <div class="text-xs font-black group-hover:text-white text-indigo-950">${Utils.esc(cm.name)}</div>
                    <div class="text-[10px] font-semibold text-indigo-600 group-hover:text-white/90">Custom Synced Module →</div>
                </button>
            `).join('');
            document.getElementById('dashModulesGrid').innerHTML = builtInCards + customCards;

            const netCashflow = invReceived - monthExpenses - monthAdv;
            document.getElementById('dashReportsSummaryGrid').innerHTML = `
                <div class="bg-gradient-to-b from-sky-50/90 to-white rounded-2xl border border-sky-200 p-4 shadow-xs space-y-2 text-xs"><div class="font-black text-sky-950 text-sm">📅 Today's Attendance Summary</div><div class="flex justify-between"><span>Registered Workers:</span><b>${emps.length}</b></div><div class="flex justify-between text-emerald-700"><span>Present Today:</span><b>${todayPresent}</b></div><div class="flex justify-between text-rose-700"><span>Absent / Half-Day:</span><b>${emps.length - todayPresent}</b></div><button type="button" onclick="App.switchTab('attendance'); AttendanceModule.switchSubView('empSlip');" class="w-full mt-2 py-2 rounded-xl bg-sky-700 text-white font-extrabold">🧾 Print Employee Attendance Slips →</button></div>
                <div class="bg-gradient-to-b from-indigo-50/90 to-white rounded-2xl border border-indigo-200 p-4 shadow-xs space-y-2 text-xs"><div class="font-black text-indigo-950 text-sm">💰 This Month Payroll (${monthISO})</div><div class="flex justify-between"><span>Gross Wages + OT:</span><b>${Utils.inr(monthGrossPayroll)}</b></div><div class="flex justify-between text-rose-700"><span>Advance / Paid:</span><b>-${Utils.inr(monthAdv)}</b></div><div class="flex justify-between text-blue-900 font-black border-t pt-1"><span>Net Payable:</span><span>${Utils.inr(monthNetPayroll)}</span></div><button type="button" onclick="PrintModule.printMonthlyPayrollReport('${monthISO}')" class="w-full mt-2 py-2 rounded-xl bg-indigo-800 text-white font-extrabold">🖨️ Print Payroll A4</button></div>
                <div class="bg-gradient-to-b from-amber-50/90 to-white rounded-2xl border border-amber-200 p-4 shadow-xs space-y-2 text-xs"><div class="font-black text-amber-950 text-sm">📈 Billing & Net Cashflow</div><div class="flex justify-between text-emerald-700"><span>Received:</span><b>${Utils.inr(invReceived)}</b></div><div class="flex justify-between text-rose-700"><span>Expenses + Adv:</span><b>-${Utils.inr(monthExpenses + monthAdv)}</b></div><div class="flex justify-between font-black border-t pt-1 ${netCashflow >= 0 ? 'text-emerald-800' : 'text-rose-700'}"><span>Net Cashflow:</span><span>${Utils.inr(netCashflow)}</span></div><button type="button" onclick="App.switchTab('invoices')" class="w-full mt-2 py-2 rounded-xl bg-amber-500 text-slate-950 font-black">Open Tax Invoices →</button></div>`;

            document.getElementById('dashRecentQuotes').innerHTML = StorageModule.state.quotations.slice(0, 4).map(q => `<div class="flex items-center justify-between p-2 rounded-xl bg-emerald-50/50 border border-emerald-100"><div><div class="font-black text-slate-900">${Utils.esc(q.clientName)} <span class="text-[10px] font-mono text-emerald-700">(${Utils.esc(q.id)})</span></div><div class="text-[10px] text-slate-500">${Utils.esc(q.status)} • ${Utils.formatDateIN(q.date)}</div></div><div class="font-black text-emerald-900">${Utils.inr(QuotationsModule.calcTotals(q).grand)}</div></div>`).join('') || `<div class="text-slate-400">No quotations yet.</div>`;
            document.getElementById('dashRecentInvoices').innerHTML = StorageModule.state.invoices.slice(0, 4).map(inv => `<div class="flex items-center justify-between p-2 rounded-xl bg-blue-50/50 border border-blue-100"><div><div class="font-black text-slate-900">${Utils.esc(inv.clientName)} <span class="text-[10px] font-mono text-blue-900">(${Utils.esc(inv.id)})</span></div><div class="text-[10px] text-slate-500">${Utils.esc(inv.payStatus)} • ${Utils.formatDateIN(inv.date)}</div></div><div class="font-black text-blue-950">${Utils.inr(QuotationsModule.calcTotals(inv).grand)}</div></div>`).join('') || `<div class="text-slate-400">No invoices yet.</div>`;
        }
    };

    /* ==================== 14. APP CONTROLLER & LIVE CUSTOM MODULE BRIDGE ==================== */
    window.HF_ERP = {
        getState() { return StorageModule.state; },
        saveState() { StorageModule.save(true); App.refreshAll(); },
        refreshAll() { App.refreshAll(); },
        toast(msg, isErr = false) { Utils.toast(msg, isErr); },
        inr(v) { return Utils.inr(v); },
        todayISO() { return Utils.todayISO(); }
    };

    const App = {
        activeTab: 'dashboard',
        renderCustomModulesViews() {
            const main = document.querySelector('main');
            main.querySelectorAll('.custom-module-view').forEach(el => el.remove());
            const list = (StorageModule.state.settings.customModules || []).filter(cm => cm.enabled !== false);
            list.forEach(cm => {
                const sec = document.createElement('section');
                sec.id = `view-${cm.id}`;
                sec.className = `app-view custom-module-view ${this.activeTab === cm.id ? '' : 'hidden'} space-y-4`;
                sec.innerHTML = cm.htmlCode || '';
                main.appendChild(sec);
                if (cm.jsCode && cm.jsCode.trim()) {
                    try {
                        const fn = new Function('root', 'HF_ERP', cm.jsCode);
                        fn(sec, window.HF_ERP);
                    } catch (err) {
                        sec.insertAdjacentHTML('beforeend', `<div class="p-3 rounded-xl bg-rose-50 border border-rose-300 text-rose-800 text-xs font-bold">Custom JS Error: ${Utils.esc(err.message)}</div>`);
                    }
                }
            });
        },
        renderNav() {
            const ml = StorageModule.state.settings.moduleLayout, perms = StorageModule.state.settings.permissions;
            const lineStyles = { 'bottom-thin': 'border-t border-slate-200 border-b border-slate-200', 'bottom-thick': 'border-t border-slate-200 border-b-4 border-blue-900', 'top-bottom': 'border-t-2 border-b-2 border-blue-900', 'dashed': 'border-t border-b-2 border-dashed border-slate-400', 'none': 'border-none' };
            document.getElementById('mainNavWrapper').className = `bg-white/95 ${lineStyles[ml.lineStyle] || lineStyles['bottom-thin']}`;
            const navBox = document.getElementById('mainNavContainer');
            navBox.className = `max-w-7xl mx-auto px-3 sm:px-6 py-2 flex items-center gap-1.5 overflow-x-auto nav-scroll ${ml.align || 'justify-start'}`;
            const builtInTabs = ml.order.filter(k => perms[k] !== false).map(k => `<button type="button" onclick="App.switchTab('${k}')" class="tab-shape-${ml.shape || 'rounded'} ${this.activeTab === k ? 'bg-gradient-to-r from-orange-500 via-emerald-600 to-blue-800 text-white shadow-sm' : 'bg-slate-100/90 hover:bg-slate-200 text-slate-700'} px-3.5 py-2 text-xs font-extrabold whitespace-nowrap transition shrink-0">${Utils.esc(ml.labels[k] || k)}</button>`).join('');
            const customTabs = (StorageModule.state.settings.customModules || []).filter(cm => cm.enabled !== false).map(cm => `<button type="button" onclick="App.switchTab('${cm.id}')" class="tab-shape-${ml.shape || 'rounded'} ${this.activeTab === cm.id ? 'bg-gradient-to-r from-indigo-700 to-blue-800 text-white shadow-sm' : 'bg-indigo-50 hover:bg-indigo-100 text-indigo-950 border border-indigo-200'} px-3.5 py-2 text-xs font-extrabold whitespace-nowrap transition shrink-0">${Utils.esc(cm.icon || '🧩')} ${Utils.esc(cm.name)}</button>`).join('');
            navBox.innerHTML = builtInTabs + customTabs;
        },
        switchTab(tabKey) {
            this.activeTab = tabKey;
            document.querySelectorAll('.app-view').forEach(sec => sec.classList.add('hidden'));
            const target = document.getElementById(`view-${tabKey}`);
            if (target) target.classList.remove('hidden');
            this.renderNav();
            window.scrollTo({ top: 0, behavior: 'smooth' });
        },
        startClock() {
            const update = () => {
                const now = new Date();
                document.getElementById('liveClockTime').textContent = now.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }).toUpperCase();
                document.getElementById('liveClockDate').textContent = now.toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' });
            };
            update(); setInterval(update, 1000);
        },
        refreshAll() {
            AttendanceModule.render(); StaffModule.render(); PayrollModule.render(); ReportsModule.render();
            QuotationsModule.renderList(); InvoicesModule.renderList(); ExpensesModule.render(); DashboardModule.render();
            this.renderCustomModulesViews();
        },
        async init() {
            await StorageModule.loadFromServer();
            this.startClock();
            document.getElementById('btnForceCloudSync').addEventListener('click', async () => {
                await StorageModule.loadFromServer(true);
                BusinessModule.renderHeader();
                this.refreshAll();
                Utils.toast('🔄 Mobile & Desktop Live Data Synced!');
            });
            document.getElementById('btnQuickDashboard').addEventListener('click', () => this.switchTab('dashboard'));
            document.querySelectorAll('[data-goto]').forEach(btn => btn.addEventListener('click', () => this.switchTab(btn.getAttribute('data-goto'))));
            AttendanceModule.init(); StaffModule.init(); PayrollModule.init(); ReportsModule.init();
            BusinessModule.init(); QuotationsModule.init(); InvoicesModule.init(); ExpensesModule.init();
            SettingsModule.init(); DashboardModule.init();
            SettingsModule.applyPermissionsAndMaintenance(); SettingsModule.applyWallpaper();
            BusinessModule.renderHeader(); this.refreshAll(); this.switchTab('dashboard');

            setInterval(async () => {
                if (!document.hidden && !StorageModule._saveTimer) {
                    try {
                        await StorageModule.loadFromServer(true);
                        BusinessModule.renderHeader();
                        this.refreshAll();
                    } catch (e) {}
                }
            }, 15000);
        }
    };

    /* ==================== 15. AUTH MODULE (STRICT SESSION-ONLY LOGIN) ==================== */
    const AuthModule = {
        TOKEN_KEY: 'HF_FASTAPI_SESSION_ONLY_V2',
        appInitialized: false,
        getToken() {
            return sessionStorage.getItem(this.TOKEN_KEY) || '';
        },
        async unlockApp() {
            try {
                if (!this.appInitialized) {
                    await App.init();
                    this.appInitialized = true;
                } else {
                    await StorageModule.loadFromServer();
                    App.refreshAll();
                }
                document.getElementById('loginOverlay').classList.add('hidden');
                document.getElementById('appShell').classList.remove('hidden');
            } catch (err) {
                sessionStorage.removeItem(this.TOKEN_KEY);
                document.getElementById('appShell').classList.add('hidden');
                document.getElementById('loginOverlay').classList.remove('hidden');
            }
        },
        async lockApp() {
            const tok = this.getToken();
            if (tok) {
                try { await fetch('/api/logout', { method: 'POST', headers: { Authorization: `Bearer ${tok}` } }); } catch (e) {}
            }
            sessionStorage.removeItem(this.TOKEN_KEY);
            localStorage.removeItem('HF_FASTAPI_TOKEN_V1');
            document.getElementById('appShell').classList.add('hidden');
            document.getElementById('loginOverlay').classList.remove('hidden');
            document.getElementById('loginPassword').value = '';
            Utils.toast('Logged out & portal locked!');
        },
        init() {
            localStorage.removeItem('HF_FASTAPI_TOKEN_V1');

            const form = document.getElementById('loginForm');
            const pwdInput = document.getElementById('loginPassword');
            const toggleBtn = document.getElementById('btnToggleLoginPwd');
            const errBox = document.getElementById('loginErrorMsg');

            toggleBtn.addEventListener('click', () => {
                const isHidden = pwdInput.type === 'password';
                pwdInput.type = isHidden ? 'text' : 'password';
                toggleBtn.textContent = isHidden ? 'Hide' : 'Show';
            });

            document.getElementById('btnLogout').addEventListener('click', () => {
                Utils.confirm('Logout & Lock Portal?', 'Are you sure you want to logout from ERP?', () => this.lockApp());
            });

            form.addEventListener('submit', async (e) => {
                e.preventDefault();
                const uid = document.getElementById('loginUserId').value.trim();
                const pass = pwdInput.value.trim();
                try {
                    const res = await fetch('/api/login', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ user_id: uid, password: pass })
                    });
                    if (!res.ok) throw new Error('Invalid credentials');
                    const data = await res.json();
                    errBox.classList.add('hidden');
                    sessionStorage.setItem(this.TOKEN_KEY, data.token);
                    await this.unlockApp();
                    Utils.toast('Welcome! ERP Connected & Auto-Save Active.');
                } catch (err) {
                    errBox.classList.remove('hidden');
                    Utils.toast('Invalid User ID or Password!', true);
                }
            });

            if (this.getToken()) {
                this.unlockApp();
            }
        }
    };

    window.addEventListener('DOMContentLoaded', () => AuthModule.init());
    </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def serve_web_app():
    return HTMLResponse(content=FRONTEND_HTML)


if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting Hindustan Fabrication ERP Server on http://127.0.0.1:8000 ...")
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)