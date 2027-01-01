from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from datetime import datetime, timedelta
from app.core.database import get_db
from app.core.security import get_current_user_id
from app.core.time import TASHKENT_TZ, ensure_utc
from app.models.subscription import Subscription
from app.models.admin import Admin, AdminRole
from typing import Optional
import io
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

router = APIRouter(prefix="/profit", tags=["profit"])

PAYMENT_METHOD_LABELS = {
    "CASH": "Naqd pul",
    "CARD": "Karta / Terminal",
    "CLICK": "Click",
    "PAYME": "Payme",
    "OTHER": "Boshqa",
}

PAYMENT_METHOD_LABELS_EN = {
    "CASH": "Cash",
    "CARD": "Card / Terminal",
    "CLICK": "Click",
    "PAYME": "Payme",
    "OTHER": "Other",
}


@router.get("/")
async def get_profit_stats(
    date_from: Optional[str] = Query(None, description="Start date YYYY-MM-DD"),
    date_to: Optional[str] = Query(None, description="End date YYYY-MM-DD"),
    tariff_id: Optional[str] = Query(None),
    admin_id_filter: Optional[str] = Query(None, alias="admin_id"),
    payment_method: Optional[str] = Query(None),
    include_deleted: bool = Query(False),
    admin_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    caller = await db.get(Admin, admin_id)
    if not caller or caller.role != AdminRole.OWNER:
        raise HTTPException(status_code=403, detail="Faqat zal egasi (OWNER) moliyaviy hisobotni ko'ra oladi")

    # Timezone-aware date boundaries (Tashkent UTC+5)
    now_local = datetime.now(TASHKENT_TZ)
    today_start = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_start = today_start - timedelta(days=1)
    yesterday_end = today_start
    start_of_week = today_start - timedelta(days=today_start.weekday())
    start_of_month = today_start.replace(day=1)

    query = (
        select(Subscription)
        .options(
            selectinload(Subscription.tariff),
            selectinload(Subscription.member),
            selectinload(Subscription.created_by_admin),
            selectinload(Subscription.deleted_by_admin),
        )
        .order_by(Subscription.created_at.desc())
    )
    result = await db.execute(query)
    all_subs = result.scalars().all()

    date_from_str = date_from
    date_to_str = date_to
    tariff_id_str = tariff_id
    admin_id_filter_str = admin_id_filter
    payment_method_str = payment_method
    include_deleted_bool = bool(include_deleted)

    # Parse date filter bounds if provided
    filter_start = None
    filter_end = None
    if date_from_str:
        try:
            d = datetime.strptime(date_from_str, "%Y-%m-%d").date()
            filter_start = datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=TASHKENT_TZ)
        except ValueError:
            pass
    if date_to_str:
        try:
            d = datetime.strptime(date_to_str, "%Y-%m-%d").date()
            # Use an exclusive next-day boundary so transactions at
            # 23:59:59.xxxxxx are still included (inclusive end date).
            filter_end = datetime(d.year, d.month, d.day, tzinfo=TASHKENT_TZ) + timedelta(days=1)
        except ValueError:
            pass

    # Global KPI metrics (all-time & standard periods, excluding cancelled)
    total_revenue = 0.0
    today_revenue = 0.0
    yesterday_revenue = 0.0
    week_revenue = 0.0
    month_revenue = 0.0
    cancelled_count = 0
    cancelled_amount = 0.0

    # 12-Month buckets
    monthly_chart = {}
    base_year, base_month = today_start.year, today_start.month
    for i in range(11, -1, -1):
        month_offset = base_month - i
        year = base_year + (month_offset - 1) // 12
        month = ((month_offset - 1) % 12) + 1
        key = f"{year:04d}-{month:02d}"
        monthly_chart[key] = {"revenue": 0.0, "count": 0}

    # Daily buckets for the current month
    days_in_current_month = (
        (today_start.replace(month=today_start.month % 12 + 1, day=1) - timedelta(days=1)).day
        if today_start.month < 12
        else 31
    )
    daily_chart = {}
    for d in range(1, days_in_current_month + 1):
        key = f"{today_start.year:04d}-{today_start.month:02d}-{d:02d}"
        daily_chart[key] = {"revenue": 0.0, "count": 0, "day": str(d)}

    # Breakdown maps
    tariff_stats = {}
    payment_method_stats = {
        "CASH": {"label": "Naqd pul", "count": 0, "revenue": 0.0},
        "CARD": {"label": "Karta / Terminal", "count": 0, "revenue": 0.0},
        "CLICK": {"label": "Click", "count": 0, "revenue": 0.0},
        "PAYME": {"label": "Payme", "count": 0, "revenue": 0.0},
        "OTHER": {"label": "Boshqa", "count": 0, "revenue": 0.0},
    }
    admin_stats = {}

    all_transactions = []
    filtered_period_revenue = 0.0
    filtered_period_count = 0

    for sub in all_subs:
        if not sub.created_at or not sub.tariff:
            continue

        # Standardize created_at to local Tashkent time
        created_at_local = ensure_utc(sub.created_at).astimezone(TASHKENT_TZ)

        p_full = float(sub.tariff.price)
        discount = float(getattr(sub, "discount_percent", 0) or 0)
        stored = float(getattr(sub, "paid_amount", 0) or 0)
        # paid_amount is the authoritative record of money received.  A zero
        # amount is valid (free/promo subscription) and must not be replaced
        # with the current tariff price.
        p = round(stored, 2)
        # Reconstruct the purchase-time list price from the amount actually
        # paid and the recorded discount.  Using the current tariff price would
        # rewrite historical receipts whenever the owner changes a tariff.
        if discount <= 0:
            p_full = p
        elif discount < 100 and p > 0:
            p_full = max(p, round(p / (1 - discount / 100), 2))
        # discount == 100 (or a legacy zero-paid row) has no inferable list
        # price; keep the current tariff price as a best-effort fallback.
        pm = getattr(sub, "payment_method", "CASH") or "CASH"
        if pm not in payment_method_stats:
            pm = "OTHER"

        is_del = getattr(sub, "is_deleted", False)

        if is_del:
            cancelled_count += 1
            cancelled_amount += p
        else:
            total_revenue += p
            if created_at_local >= today_start:
                today_revenue += p
            elif yesterday_start <= created_at_local < yesterday_end:
                yesterday_revenue += p

            if created_at_local >= start_of_week:
                week_revenue += p
            if created_at_local >= start_of_month:
                month_revenue += p

            # 12-month chart
            month_key = created_at_local.strftime("%Y-%m")
            if month_key in monthly_chart:
                monthly_chart[month_key]["revenue"] += p
                monthly_chart[month_key]["count"] += 1

            # Daily chart
            day_key = created_at_local.strftime("%Y-%m-%d")
            if day_key in daily_chart:
                daily_chart[day_key]["revenue"] += p
                daily_chart[day_key]["count"] += 1

            # By tariff
            tname = sub.tariff.name
            if tname not in tariff_stats:
                tariff_stats[tname] = {"count": 0, "revenue": 0.0}
            tariff_stats[tname]["count"] += 1
            tariff_stats[tname]["revenue"] += p

            # By payment method
            payment_method_stats[pm]["count"] += 1
            payment_method_stats[pm]["revenue"] += p

            # By admin
            aname = sub.created_by_admin.full_name if sub.created_by_admin else "Tizim"
            if aname not in admin_stats:
                admin_stats[aname] = {"count": 0, "revenue": 0.0}
            admin_stats[aname]["count"] += 1
            admin_stats[aname]["revenue"] += p

        # Check filters for transactions list
        matches_filter = True
        if not include_deleted_bool and is_del:
            matches_filter = False
        if filter_start and created_at_local < filter_start:
            matches_filter = False
        if filter_end and created_at_local >= filter_end:
            matches_filter = False
        if tariff_id_str and sub.tariff_id != tariff_id_str:
            matches_filter = False
        if admin_id_filter_str and sub.created_by_admin_id != admin_id_filter_str:
            matches_filter = False
        if payment_method_str and pm != payment_method_str:
            matches_filter = False

        if matches_filter and not is_del:
            filtered_period_revenue += p
            filtered_period_count += 1

        receipt_no = f"INV-{created_at_local.strftime('%y%m')}-{sub.id[:6].upper()}"

        tx_item = {
            "id": sub.id,
            "receipt_no": receipt_no,
            "member_id": sub.member_id,
            "member_name": (
                sub.member.full_name + (" (O'chirilgan)" if getattr(sub.member, "is_deleted", False) else "")
            ) if sub.member else "O'chirilgan mijoz",
            "member_phone": sub.member.phone if sub.member else "—",
            "tariff_id": sub.tariff_id,
            "tariff_name": sub.tariff.name,
            "price": p,
            "price_full": p_full,
            "discount_percent": discount,
            "discount_amount": max(0.0, round(p_full - p, 2)),
            "payment_method": pm,
            "start_date": sub.start_date.isoformat(),
            "end_date": sub.end_date.isoformat(),
            "is_active": sub.is_active,
            "is_deleted": is_del,
            "deleted_at": sub.deleted_at.isoformat() if getattr(sub, "deleted_at", None) else None,
            "deleted_by_admin_name": sub.deleted_by_admin.full_name if getattr(sub, "deleted_by_admin", None) else None,
            "created_by_admin_id": sub.created_by_admin_id,
            "created_by_admin_name": sub.created_by_admin.full_name if sub.created_by_admin else "Tizim",
            "date": created_at_local.isoformat(),
            "matches_filter": matches_filter,
        }
        all_transactions.append(tx_item)

    # Enrich breakdowns with percentages
    by_tariff_list = []
    for k, v in tariff_stats.items():
        pct = round((v["revenue"] / total_revenue * 100), 1) if total_revenue > 0 else 0.0
        by_tariff_list.append({"name": k, "count": v["count"], "revenue": v["revenue"], "percent": pct})
    by_tariff_list.sort(key=lambda x: x["revenue"], reverse=True)

    by_pm_list = []
    for k, v in payment_method_stats.items():
        pct = round((v["revenue"] / total_revenue * 100), 1) if total_revenue > 0 else 0.0
        by_pm_list.append({"method": k, "label": v["label"], "count": v["count"], "revenue": v["revenue"], "percent": pct})

    by_admin_list = []
    for k, v in admin_stats.items():
        pct = round((v["revenue"] / total_revenue * 100), 1) if total_revenue > 0 else 0.0
        by_admin_list.append({"admin_name": k, "count": v["count"], "revenue": v["revenue"], "percent": pct})
    by_admin_list.sort(key=lambda x: x["revenue"], reverse=True)

    active_count = len([t for t in all_transactions if not t["is_deleted"]])

    has_filter = bool(date_from_str or date_to_str or tariff_id_str or admin_id_filter_str or payment_method_str)

    return {
        "summary": {
            "total": total_revenue,
            "today": today_revenue,
            "yesterday": yesterday_revenue,
            "week": week_revenue,
            "month": month_revenue,
            "period_revenue": filtered_period_revenue if has_filter else total_revenue,
            "period_count": filtered_period_count if has_filter else active_count,
            "cancelled_count": cancelled_count,
            "cancelled_amount": cancelled_amount,
            "has_filter": has_filter,
        },
        "by_payment_method": by_pm_list,
        "by_tariff": by_tariff_list,
        "by_admin": by_admin_list,
        "chart_data": [
            {"date": k, "revenue": round(v["revenue"], 2), "count": v["count"]}
            for k, v in sorted(monthly_chart.items())
        ],
        "daily_chart": [
            {"date": k, "day": v["day"], "revenue": round(v["revenue"], 2), "count": v["count"]}
            for k, v in sorted(daily_chart.items())
        ],
        "transactions": all_transactions,
    }


@router.get("/export/excel")
async def export_profit_excel(
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    tariff_id: Optional[str] = Query(None),
    admin_id_filter: Optional[str] = Query(None, alias="admin_id"),
    payment_method: Optional[str] = Query(None),
    include_deleted: bool = Query(False),
    lang: str = Query("uz"),
    admin_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """Generate and stream a professional Excel report of financial transactions."""
    caller = await db.get(Admin, admin_id)
    if not caller or caller.role != AdminRole.OWNER:
        raise HTTPException(status_code=403, detail="Faqat zal egasi (OWNER) eksport qila oladi")

    # Fetch stats with filters applied
    data = await get_profit_stats(
        date_from=date_from,
        date_to=date_to,
        tariff_id=tariff_id,
        admin_id_filter=admin_id_filter,
        payment_method=payment_method,
        include_deleted=include_deleted,
        admin_id=admin_id,
        db=db,
    )

    transactions = [t for t in data["transactions"] if t.get("matches_filter", True)]
    is_en = lang.lower() == "en"

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Financial Report" if is_en else "Moliyaviy Hisobot"

    # Styling constants
    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=14, bold=True, color="1F2937")
    sub_font = Font(name="Calibri", size=10, italic=True, color="6B7280")
    bold_font = Font(name="Calibri", size=11, bold=True)
    regular_font = Font(name="Calibri", size=10)
    total_fill = PatternFill(start_color="F3F4F6", end_color="F3F4F6", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="E5E7EB"),
        right=Side(style="thin", color="E5E7EB"),
        top=Side(style="thin", color="E5E7EB"),
        bottom=Side(style="thin", color="E5E7EB"),
    )

    # Title block
    ws.merge_cells("A1:L1")
    ws["A1"] = (
        "GYMSYSTEM — FINANCIAL REPORT AND TRANSACTIONS"
        if is_en
        else "GYMSYSTEM — MOLIYAVIY HISOBOT VA TRANZAKSIYALAR"
    )
    ws["A1"].font = title_font
    ws["A1"].alignment = Alignment(vertical="center")

    now_str = datetime.now(TASHKENT_TZ).strftime("%Y-%m-%d %H:%M")
    if is_en:
        filter_desc = f"Generated: {now_str}"
        if date_from or date_to:
            filter_desc += f" | Period: {date_from or 'Beginning'} to {date_to or 'Today'}"
        if tariff_id:
            filter_desc += f" | Tariff: {tariff_id}"
        if admin_id_filter:
            filter_desc += f" | Admin: {admin_id_filter}"
        if payment_method:
            filter_desc += f" | Payment: {payment_method}"
        if include_deleted:
            filter_desc += " | Including cancelled"
    else:
        filter_desc = f"Shakllantirildi: {now_str}"
        if date_from or date_to:
            filter_desc += f" | Davr: {date_from or 'Boshidan'} dan {date_to or 'Bugungacha'}"
        if tariff_id:
            filter_desc += f" | Tarif: {tariff_id}"
        if admin_id_filter:
            filter_desc += f" | Admin: {admin_id_filter}"
        if payment_method:
            filter_desc += f" | To'lov: {payment_method}"
        if include_deleted:
            filter_desc += " | Bekor qilinganlar bilan"
    ws.merge_cells("A2:L2")
    ws["A2"] = filter_desc
    ws["A2"].font = sub_font

    headers = [
        "No.",
        "Receipt #",
        "Date & Time",
        "Member Full Name",
        "Phone",
        "Tariff",
        "Amount Paid (UZS)",
        "Original Price (UZS)",
        "Discount (%)",
        "Payment Method",
        "Received By (Cashier)",
        "Status",
    ] if is_en else [
        "№",
        "Kvitansiya #",
        "Sana va vaqt",
        "Mijoz F.I.SH.",
        "Telefon",
        "Tarif",
        "To'lov summasi (so'm)",
        "Asl narxi (so'm)",
        "Chegirma (%)",
        "To'lov turi",
        "Qabul qildi (Kassir)",
        "Holati",
    ]

    row_num = 4
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=row_num, column=col_idx, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws.row_dimensions[row_num].height = 26

    # Data rows
    total_sum = 0.0
    for idx, tx in enumerate(transactions, start=1):
        row_num += 1
        ws.row_dimensions[row_num].height = 20
        if not tx["is_deleted"]:
            total_sum += tx["price"]

        if is_en:
            pm_label = PAYMENT_METHOD_LABELS_EN.get(tx["payment_method"], tx["payment_method"])
            status_label = "Cancelled" if tx["is_deleted"] else ("Active" if tx["is_active"] else "Old")
        else:
            pm_label = PAYMENT_METHOD_LABELS.get(tx["payment_method"], tx["payment_method"])
            status_label = "Bekor qilingan" if tx["is_deleted"] else ("Faol" if tx["is_active"] else "Eski")

        dt_str = tx["date"].replace("T", " ")[:16] if tx["date"] else ""

        row_values = [
            idx,
            tx["receipt_no"],
            dt_str,
            tx["member_name"],
            tx["member_phone"],
            tx["tariff_name"],
            tx["price"],
            tx["price_full"],
            f"{tx['discount_percent']}%" if tx["discount_percent"] > 0 else "0%",
            pm_label,
            tx["created_by_admin_name"],
            status_label,
        ]

        for col_idx, val in enumerate(row_values, start=1):
            cell = ws.cell(row=row_num, column=col_idx, value=val)
            cell.font = regular_font
            cell.border = thin_border
            if col_idx in (1, 2, 9, 10, 12):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx in (7, 8):
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = "#,##0"
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    # Total Row
    row_num += 1
    ws.row_dimensions[row_num].height = 24
    ws.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=6)
    tot_label = ws.cell(row=row_num, column=1, value="TOTAL REVENUE:" if is_en else "JAMI DAROMAD:")
    tot_label.font = bold_font
    tot_label.alignment = Alignment(horizontal="right", vertical="center")
    tot_label.fill = total_fill

    tot_val = ws.cell(row=row_num, column=7, value=total_sum)
    tot_val.font = bold_font
    tot_val.fill = total_fill
    tot_val.number_format = "#,##0"
    tot_val.alignment = Alignment(horizontal="right", vertical="center")

    for c in range(8, 13):
        cell = ws.cell(row=row_num, column=c, value="")
        cell.fill = total_fill
        cell.border = thin_border

    # Adjust column widths
    col_widths = {
        "A": 6,
        "B": 18,
        "C": 18,
        "D": 26,
        "E": 18,
        "F": 18,
        "G": 22,
        "H": 18,
        "I": 14,
        "J": 18,
        "K": 20,
        "L": 15,
    }
    for col, width in col_widths.items():
        ws.column_dimensions[col].width = width

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    report_name = "Financial_Report" if is_en else "Moliyaviy_Hisobot"
    filename = f"{report_name}_{datetime.now(TASHKENT_TZ).strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
