"""
Excel workbook parser using pandas.
Converts raw Excel sheet rows to OpenItemAR schema.
Mirrors parseWorkbookRows() in server.ts — same column name mapping logic.
"""
import io
from datetime import date
from typing import Any, List

import pandas as pd

VALID_PENGELOLAAN = {"ERS", "DES", "DBS", "DPS", "RWS"}
VALID_AGING_BUCKETS = {"0-3 Bulan", "4-12 Bulan", "13-24 Bulan", ">24 Bulan"}


def _coerce_float(value: Any, fallback: float = 0.0) -> float:
    """Safely convert a cell value to float."""
    if pd.isna(value):
        return fallback
    try:
        return float(value)
    except (TypeError, ValueError):
        cleaned = str(value).replace(",", "").replace(".", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return fallback


def _str(value: Any, fallback: str = "") -> str:
    if pd.isna(value) or value is None:
        return fallback
    return str(value).strip()


def parse_workbook_rows(file_bytes: bytes) -> List[dict]:
    """
    Parse an Excel workbook from raw bytes using pandas and return a list of
    OpenItemAR-compatible dictionaries.
    Supports both the original flat table format (e.g. test_large.xlsx)
    and the new grouped column/row structure in Open_Item_Snapshot_13_Agustus_2026.xlsx.
    """
    xl = pd.ExcelFile(io.BytesIO(file_bytes))
    sheet_name = xl.sheet_names[0]
    
    # Read first 10 rows to detect the format
    df_preview = xl.parse(sheet_name, header=None, nrows=10)
    
    # Find if 'BP NUM' is in any of the first 10 rows
    is_new_format = False
    header_idx = -1
    for r in range(min(10, len(df_preview))):
        row_vals = [str(x).strip().upper() for x in df_preview.iloc[r].tolist()]
        if 'BP NUM' in row_vals:
            is_new_format = True
            header_idx = r
            break

    today_str = date.today().isoformat()

    if is_new_format:
        # ─────────────────────────────────────────────────────────────────────
        # NEW SNAPSHOT FORMAT PARSING (with dynamic categories and split rows)
        # ─────────────────────────────────────────────────────────────────────
        df = xl.parse(sheet_name, header=None)
        
        row_0 = df.iloc[0].tolist()
        row_1 = df.iloc[1].tolist()
        row_2 = df.iloc[2].tolist()
        
        # Resolve total_loc_col dynamically (usually Total Sum of LOC AMOUNT)
        total_loc_col = -1
        for i, val in enumerate(row_2):
            if str(val).strip().lower() == "total sum of loc amount":
                total_loc_col = i
                break
                
        # Resolve categories dynamically from row 0
        categories = []
        for i, val in enumerate(row_0):
            val_str = str(val).strip()
            if pd.notna(val) and val_str and val_str.lower() != 'nan':
                # Skip numeric value labels that might be cell sums
                if any(char.isdigit() for char in val_str) and not any(x in val_str.upper() for x in ['AGING', 'BAYAR', 'INVOICE', 'KONTRAK', 'BAST', 'REKON', 'TERMYN', 'IDENTIK', 'KOREKSI']):
                    continue
                categories.append({'name': val_str.upper(), 'start_col': i})
        
        categories.append({'name': 'SENTINEL', 'start_col': len(row_0)})
        
        category_totals = {}
        for idx in range(len(categories) - 1):
            cat = categories[idx]
            next_cat = categories[idx + 1]
            cat_name = cat['name']
            start = cat['start_col']
            end = next_cat['start_col']
            
            # Find the TOTAL column in this category range
            total_col = -1
            for c in range(start, end):
                r2_val = str(row_2[c]).strip().upper()
                r1_val = str(row_1[c]).strip().upper()
                if r2_val == 'TOTAL' or 'TOTAL' in r2_val or 'TOTAL' in r1_val:
                    total_col = c
                    break
            if total_col == -1:
                total_col = end - 1
            category_totals[cat_name] = (start, total_col)
            
        # Helper to map aging bucket
        def map_aging(bucket_str):
            b = str(bucket_str).upper()
            if '>24' in b:
                return '3', '>24 Bulan', 25
            elif '13-24' in b:
                return '2', '13-24 Bulan', 18
            elif '7-12' in b or '4-12' in b or '4-6' in b:
                return '1', '4-12 Bulan', 8
            else:
                return '0', '0-3 Bulan', 2

        # Map pengelolaan values to the standard ones
        def map_pengelolaan(p_str):
            p = str(p_str).upper().strip()
            if p in {'ERS', 'DES', 'DBS', 'DPS', 'RWS'}:
                return p
            if 'ERS' in p: return 'ERS'
            if 'DES' in p: return 'DES'
            if 'DBS' in p: return 'DBS'
            if 'DPS' in p: return 'DPS'
            if 'RWS' in p: return 'RWS'
            # Custom corporate mapping rules
            if p == 'SBS': return 'DBS'
            if p == 'TWS': return 'RWS'
            if p == 'FRBS': return 'DBS'
            if p == 'MIS': return 'DES'
            return 'ERS'

        results = []
        for idx, row_series in enumerate(df.iloc[header_idx + 1:].values):
            bp_num = row_series[0]
            # Ignore empty rows, helper summary rows, or rows without BP NUM
            if pd.isna(bp_num) or str(bp_num).strip() == '' or str(bp_num).strip().upper() == 'TOTAL':
                continue
                
            bp_num_str = str(bp_num).split('.')[0].strip()
            name = str(row_series[3]).strip() if pd.notna(row_series[3]) else f"Customer {bp_num_str}"
            pengelolaan = map_pengelolaan(row_series[10]) if len(row_series) > 10 else 'ERS'
            
            # Regional mapping
            regional = str(row_series[22]).strip() if len(row_series) > 22 and pd.notna(row_series[22]) else 'Jakarta'
            regional_cat = 'Jakarta' if 'JAKARTA' in regional.upper() else 'Regional'
            
            # Segmen mapping
            segmen = str(row_series[8]).strip() if len(row_series) > 8 and pd.notna(row_series[8]) else 'Enterprise'
            
            # Find populated categories
            active_cats = []
            for cat_name, (start, total_col) in category_totals.items():
                if cat_name in {'SUDAH INVOICE', 'KONTRAK', 'BAST/BAPP', 'REKON/SLG', 'TERMYN', 'PROSES IDENTIFIKASI', 'KOREKSI'}:
                    val = row_series[total_col]
                    if pd.notna(val) and isinstance(val, (int, float)) and abs(val) > 0.01:
                        active_cats.append((cat_name, val, start, total_col))
                        
            if active_cats:
                for cat_name, val, start, total_col in active_cats:
                    # Determine dynamic aging bucket for this split
                    max_val = 0
                    max_bucket = '0-3 Bulan'
                    for c in range(start, total_col):
                        v = row_series[c]
                        if pd.notna(v) and isinstance(v, (int, float)) and abs(v) > abs(max_val):
                            max_val = v
                            max_bucket = row_1[c]
                    _, bucket_name, aging_m = map_aging(max_bucket)
                    
                    is_inv = cat_name == 'SUDAH INVOICE'
                    status_invoice = 'Sudah Invoiced' if is_inv else 'Belum Invoiced'
                    
                    kategori_belum = None
                    if not is_inv:
                        if 'KONTRAK' in cat_name: kategori_belum = 'Kontrak'
                        elif 'BAST' in cat_name: kategori_belum = 'BAST / BAPP'
                        elif 'REKON' in cat_name or 'SLG' in cat_name: kategori_belum = 'Rekon / SLG'
                        elif 'TERMYN' in cat_name or 'TEMIN' in cat_name: kategori_belum = 'Termin'
                        else: kategori_belum = 'Identifikasi'
                        
                    suffix = cat_name.replace('/', '_').replace(' ', '_')
                    results.append({
                        'id': f'AR-{bp_num_str}-{suffix}',
                        'nomorInvoice': '-',
                        'nomorKontrak': f'CTR-{bp_num_str}',
                        'namaPelanggan': name,
                        'segmen': segmen,
                        'pengelolaan': pengelolaan,
                        'regional': regional,
                        'regionalCategory': regional_cat,
                        'nilaiAR': float(val),
                        'tanggalAR': today_str,
                        'agingMonths': aging_m,
                        'agingBucket': bucket_name,
                        'statusLayakTagih': 'Tidak Layak Tagih' if cat_name == 'KOREKSI' else 'Layak Tagih',
                        'statusInvoice': status_invoice,
                        'kategoriBelumInvoiced': kategori_belum,
                        'isUpdated': True,
                        'uic': 'Segmen, Legal & Pelanggan',
                        'tindakLanjut': 'Follow up proses penagihan',
                        'dueDate': 'Q3',
                        'periode': 'Agustus 2026',
                        'catatan': ''
                    })
            else:
                # Uncategorized row: output a single item with the total LOC amount
                val = row_series[total_loc_col] if total_loc_col != -1 else 0
                if pd.isna(val): val = 0
                val = float(val)
                if abs(val) > 0.01:
                    # Scan main LOC columns to determine aging bucket (between total_loc_col+1 and first category start)
                    first_cat_start = list(category_totals.values())[0][0] if category_totals else len(row_series)
                    max_val = 0
                    max_bucket = '0-3 Bulan'
                    for c in range(total_loc_col + 1, first_cat_start):
                        v = row_series[c]
                        if pd.notna(v) and isinstance(v, (int, float)) and abs(v) > abs(max_val):
                            max_val = v
                            max_bucket = row_1[c]
                    _, bucket_name, aging_m = map_aging(max_bucket)
                    
                    results.append({
                        'id': f'AR-{bp_num_str}-UNCAT',
                        'nomorInvoice': '-',
                        'nomorKontrak': f'CTR-{bp_num_str}',
                        'namaPelanggan': name,
                        'segmen': segmen,
                        'pengelolaan': pengelolaan,
                        'regional': regional,
                        'regionalCategory': regional_cat,
                        'nilaiAR': val,
                        'tanggalAR': today_str,
                        'agingMonths': aging_m,
                        'agingBucket': bucket_name,
                        'statusLayakTagih': 'Layak Tagih',
                        'statusInvoice': 'Belum Invoiced',
                        'kategoriBelumInvoiced': 'Identifikasi',
                        'isUpdated': True,
                        'uic': 'Segmen, Legal & Pelanggan',
                        'tindakLanjut': 'Follow up proses penagihan',
                        'dueDate': 'Q3',
                        'periode': 'Agustus 2026',
                        'catatan': ''
                    })
        return results

    else:
        # ─────────────────────────────────────────────────────────────────────
        # ORIGINAL FLAT FORMAT PARSING (for backward compatibility)
        # ─────────────────────────────────────────────────────────────────────
        df = xl.parse(sheet_name)
        df = df.where(pd.notnull(df), None)

        results = []
        for idx, row in df.iterrows():
            row_dict = {str(k).strip(): v for k, v in row.items()}

            # ID
            item_id = _str(row_dict.get("ID AR") or row_dict.get("id") or row_dict.get("ID")) or f"AR-SHAREPOINT-{idx + 1}"

            # Nomor Kontrak / Invoice
            nomor_kontrak = _str(
                row_dict.get("Nomor Kontrak") or row_dict.get("nomorKontrak") or row_dict.get("No Kontrak")
            ) or f"CTR-SP-{idx + 100}"

            nomor_invoice = _str(
                row_dict.get("Nomor Invoice") or row_dict.get("nomorInvoice") or row_dict.get("No Invoice")
            ) or "-"

            # Pelanggan
            nama_pelanggan = _str(
                row_dict.get("Nama Pelanggan") or row_dict.get("namaPelanggan")
                or row_dict.get("Customer") or row_dict.get("Client")
            ) or f"Customer {idx + 1}"

            segmen = _str(row_dict.get("Segmen") or row_dict.get("segmen")) or "Enterprise"

            # Pengelolaan
            pengelolaan_raw = _str(
                row_dict.get("Pengelolaan") or row_dict.get("pengelolaan"), "ERS"
            ).upper()
            pengelolaan = pengelolaan_raw if pengelolaan_raw in VALID_PENGELOLAAN else "ERS"

            # Regional
            regional = _str(row_dict.get("Regional") or row_dict.get("regional")) or "Jakarta"
            regional_category = "Jakarta" if "jakarta" in regional.lower() else "Regional"

            # Nilai AR
            nilai_ar_rupiah = row_dict.get("Nilai AR (Rupiah)")
            nilai_ar_miliar = row_dict.get("Nilai AR (Miliar Rp)")
            nilai_ar_generic = row_dict.get("Nilai AR")

            if isinstance(nilai_ar_rupiah, (int, float)) and not pd.isna(nilai_ar_rupiah):
                nilai_ar = float(nilai_ar_rupiah)
            elif isinstance(nilai_ar_miliar, (int, float)) and not pd.isna(nilai_ar_miliar):
                nilai_ar = float(nilai_ar_miliar) * 1_000_000_000
            elif isinstance(nilai_ar_generic, (int, float)) and not pd.isna(nilai_ar_generic):
                v = float(nilai_ar_generic)
                nilai_ar = v if v > 10_000 else v * 1_000_000_000
            else:
                raw_str = str(nilai_ar_rupiah or nilai_ar_generic or "0")
                cleaned = "".join(c for c in raw_str if c.isdigit() or c in ".-")
                parsed = _coerce_float(cleaned, 1_000_000_000)
                nilai_ar = parsed if parsed >= 10_000 else parsed * 1_000_000_000

            # Tanggal & Aging
            tanggal_ar = _str(row_dict.get("Tanggal AR") or row_dict.get("tanggalAR")) or today_str

            aging_months_raw = row_dict.get("Aging (Bulan)") or row_dict.get("agingMonths") or 2
            try:
                aging_months = int(aging_months_raw)
            except (TypeError, ValueError):
                aging_months = 2

            aging_bucket_raw = _str(row_dict.get("Aging Bucket"))
            if aging_bucket_raw in VALID_AGING_BUCKETS:
                aging_bucket = aging_bucket_raw
            elif aging_months <= 3:
                aging_bucket = "0-3 Bulan"
            elif aging_months <= 12:
                aging_bucket = "4-12 Bulan"
            elif aging_months <= 24:
                aging_bucket = "13-24 Bulan"
            else:
                aging_bucket = ">24 Bulan"

            # Status
            status_lt_raw = _str(row_dict.get("Status Layak Tagih")).lower()
            status_layak_tagih = "Tidak Layak Tagih" if "tidak" in status_lt_raw else "Layak Tagih"

            status_inv_raw = _str(row_dict.get("Status Invoice")).lower()
            status_invoice = "Sudah Invoiced" if "sudah" in status_inv_raw else "Belum Invoiced"

            # Kategori Belum Invoiced
            kat_raw = _str(row_dict.get("Kategori Belum Invoiced") or row_dict.get("Kategori"))
            kategori_belum_invoiced = None
            if "Kontrak" in kat_raw:
                kategori_belum_invoiced = "Kontrak"
            elif "BAST" in kat_raw or "BAPP" in kat_raw:
                kategori_belum_invoiced = "BAST / BAPP"
            elif "Rekon" in kat_raw or "SLG" in kat_raw:
                kategori_belum_invoiced = "Rekon / SLG"
            elif "Termin" in kat_raw:
                kategori_belum_invoiced = "Termin"
            elif "Identifikasi" in kat_raw:
                kategori_belum_invoiced = "Identifikasi"

            # Misc
            updated_raw = _str(row_dict.get("Updated") or "Ya").lower()
            is_updated = "ya" in updated_raw or "true" in updated_raw

            uic = _str(
                row_dict.get("UIC / PIC") or row_dict.get("UIC") or row_dict.get("uic")
            ) or "Segmen, Legal & Pelanggan"

            tindak_lanjut = _str(
                row_dict.get("Tindak Lanjut AOC") or row_dict.get("Tindak Lanjut") or row_dict.get("tindakLanjut")
            ) or "Follow up proses penagihan"

            due_date = _str(row_dict.get("Due Date") or row_dict.get("dueDate")) or "Q3"
            periode = _str(row_dict.get("Periode") or row_dict.get("periode")) or "Agustus 2026"
            catatan = _str(row_dict.get("Catatan Khusus") or row_dict.get("catatan"))

            results.append({
                "id": item_id,
                "nomorInvoice": nomor_invoice,
                "nomorKontrak": nomor_kontrak,
                "namaPelanggan": nama_pelanggan,
                "segmen": segmen,
                "pengelolaan": pengelolaan,
                "regional": regional,
                "regionalCategory": regional_category,
                "nilaiAR": nilai_ar,
                "tanggalAR": tanggal_ar,
                "agingMonths": aging_months,
                "agingBucket": aging_bucket,
                "statusLayakTagih": status_layak_tagih,
                "statusInvoice": status_invoice,
                "kategoriBelumInvoiced": kategori_belum_invoiced,
                "isUpdated": is_updated,
                "uic": uic,
                "tindakLanjut": tindak_lanjut,
                "dueDate": due_date,
                "periode": periode,
                "catatan": catatan,
            })

        return results

