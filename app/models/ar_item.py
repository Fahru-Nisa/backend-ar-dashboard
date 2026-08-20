"""
Pydantic models for AR data — mirrors TypeScript interfaces in types.ts.
"""
from typing import Literal, Optional

from pydantic import BaseModel

AgingBucket = Literal["0-3 Bulan", "4-12 Bulan", "13-24 Bulan", ">24 Bulan"]
StatusLayakTagih = Literal["Layak Tagih", "Tidak Layak Tagih"]
StatusInvoice = Literal["Sudah Invoiced", "Belum Invoiced"]
KategoriBelumInvoiced = Literal["Kontrak", "BAST / BAPP", "Rekon / SLG", "Termin", "Identifikasi"]
RegionalCategory = Literal["Jakarta", "Regional"]
PengelolaanType = Literal["ERS", "DES", "DBS", "DPS", "RWS"]


class OpenItemAR(BaseModel):
    """Represents a single Open Account Receivable item."""
    id: str
    nomor_invoice: Optional[str] = "-"
    nomor_kontrak: str
    nama_pelanggan: str
    segmen: str
    pengelolaan: PengelolaanType = "ERS"
    regional: str
    regional_category: RegionalCategory = "Jakarta"
    nilai_ar: float  # in Rupiah
    tanggal_ar: str
    aging_months: int
    aging_bucket: AgingBucket = "0-3 Bulan"
    status_layak_tagih: StatusLayakTagih = "Layak Tagih"
    status_invoice: StatusInvoice = "Belum Invoiced"
    kategori_belum_invoiced: Optional[KategoriBelumInvoiced] = None
    is_updated: bool = True
    uic: str = "Segmen, Legal & Pelanggan"
    tindak_lanjut: str = "Follow up proses penagihan"
    due_date: str = "Q3"
    periode: str = "Agustus 2026"
    catatan: Optional[str] = ""


class TindakLanjutAOC(BaseModel):
    """Represents a follow-up action for an AR item."""
    id: str
    kategori: KategoriBelumInvoiced
    nilai: float  # in billions
    tindak_lanjut: str
    uic: str
    due_date: str
    status: Literal["Open", "In Progress", "Resolved"] = "Open"
    last_updated: str
