"""Read-only reporting of the latest material reconciliation outcomes."""

from collections import defaultdict
from decimal import Decimal

from django.db.models import OuterRef, Subquery
from django.core.exceptions import ValidationError

from .models import MaterialReconciliation, MaterialReconciliationLine
from .stock_report_foundations import (
    ExportBudget,
    authorize_stock_reporting,
)

from django.utils import timezone
from django.utils.translation import gettext as _, get_language

from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .stock_report_export import reporting_time, request_extras
from .stock_report_bookkeeping import exact_number

ZERO = Decimal("0")
OUTCOMES = ("CLIENT", "MICROCOM", "RETAINED", "RETURNED")


def load_material_outcomes(user, evidence, limit, used_rows):
    """Combine latest operational outcomes with physical stock evidence."""

    authorize_stock_reporting(user)

    budget = ExportBudget(limit)
    budget.reserve("existing_detail", used_rows)
    budget.reserve("material_outcomes", len(evidence))

    request_ids = {
        row["request"].pk for row in evidence
    }
    if not request_ids:
        return []

    latest_pk = MaterialReconciliation.objects.filter(
        request_id=OuterRef("request_id")
    ).order_by("-revision").values("pk")[:1]

    revisions = {
        record.request_id: record
        for record in MaterialReconciliation.objects.filter(
            request_id__in=request_ids,
            pk=Subquery(latest_pk),
        ).select_related("recorded_by", "reported_by").only(
            'request_id', 'revision', 'created_at', 'reason',
            'recorded_by__full_name', 'recorded_by__username',
            'reported_by__full_name', 'reported_by__username')
    }

    allocations = defaultdict(
        lambda: {outcome: ZERO for outcome in OUTCOMES}
    )

    snapshots = defaultdict(list)
    invalid_requests = set()
    historical_units = defaultdict(set)
    historical = defaultdict(lambda: defaultdict(lambda: defaultdict(Decimal)))
    materials = {(row['request'].pk, row['material'].pk): row['material'] for row in evidence}

    lines = MaterialReconciliationLine.objects.filter(
        reconciliation_id__in=[
            record.pk for record in revisions.values()
        ]
    ).values(
        "reconciliation__request_id",
        "item__material_id",
        "item__request_id",
        "item_id",
        "outcome",
        "quantity",
        "snapshot",
    )

    # There can be at most four outcome lines per approved item. Bound even
    # malformed legacy data before materializing its JSON snapshots.
    lines = list(lines.order_by("pk")[:4 * limit + 1])
    if len(lines) > 4 * limit:
        raise ValidationError(_("Too many reconciliation lines. Narrow the report filters."))
    item_ids = {row["request"].pk: {item.pk for item in row["request"].material_items.all()}
                for row in evidence}
    for line in lines:
        key = (
            line["reconciliation__request_id"],
            line["item__material_id"],
        )

        snapshot = line["snapshot"]
        if (line["item__request_id"] != key[0] or line["item_id"] not in item_ids[key[0]]
                or line["outcome"] not in OUTCOMES or line["quantity"] <= ZERO
                or not isinstance(snapshot, dict) or not isinstance(snapshot.get("unit"), str)
                or key not in materials or snapshot.get('code') != materials[key].code):
            invalid_requests.add(key[0])
        if line["outcome"] in OUTCOMES:
            allocations[key][line["outcome"]] += line["quantity"]
            unit = snapshot.get('unit') if isinstance(snapshot, dict) else None
            historical[key][line['outcome']][unit if isinstance(unit, str) else _('Unknown')] += line['quantity']
        if isinstance(snapshot, dict) and isinstance(snapshot.get("unit"), str):
            snapshots[key].append(snapshot)
            historical_units[key].add(snapshot["unit"])

    result = []

    for source in evidence:
        req = source["request"]
        material = source["material"]
        quantity = source["quantity"]
        key = (req.pk, material.pk)

        revision = revisions.get(req.pk)
        recorded = allocations[key]

        client = recorded["CLIENT"]
        microcom = recorded["MICROCOM"]
        retained = recorded["RETAINED"]
        returned = recorded["RETURNED"]

        recorded_total = sum(recorded.values(), ZERO)

        inconsistent = bool(
            set(source["exceptions"]) - {"partial", "missing_out"}
        ) or req.pk in invalid_requests

        unit_changed = any(
            snapshot.get("unit", "") != (material.unit or "")
            for snapshot in snapshots[key]
        )

        if inconsistent or unit_changed:
            status = "INCONSISTENT"

        elif not quantity.out_records:
            status = "NO_ISSUANCE"

        elif revision is None:
            status = "FULLY_RETURNED" if quantity.net_issued == ZERO else "UNRECONCILED"

        elif (
            recorded_total != quantity.issued
            or returned != quantity.returned
        ):
            status = "OUTDATED"

        else:
            status = "COMPLETE"

        verified = status == "COMPLETE"

        if status in ("UNRECONCILED", "FULLY_RETURNED"):
            outstanding = quantity.net_issued
        elif verified:
            outstanding = ZERO
        else:
            outstanding = None

        def historical_value(outcome):
            if revision is None or not historical[key]:
                return None
            groups = historical[key][outcome]
            if len(groups) > 1:
                return '; '.join(f'{unit}: {amount}' for unit, amount in sorted(groups.items()))
            return recorded[outcome]

        result.append({
            "request": req,
            "material": material,
            "quantity": quantity,
            "revision": revision,
            "status": status,
            "approved_known": source["approved_known"],
            "recorded_client": historical_value('CLIENT'),
            "recorded_microcom": historical_value('MICROCOM'),
            "recorded_retained": historical_value('RETAINED'),
            "recorded_returned": historical_value('RETURNED'),
            "client": client if verified else None,
            "microcom": microcom if verified else None,
            "retained": retained if verified else None,
            "unreconciled": outstanding,
            "physical_status": source["status"],
            "unit_changed": unit_changed,
            "historical_units": "; ".join(sorted(historical_units[key])) if revision else "",
        })

    return result

def add_material_outcomes(workbook, user, rows):
    """Export operational reconciliation without changing stock or invoices."""

    authorize_stock_reporting(user)

    sheet = workbook.create_sheet(_("Material Reconciliation"))

    headers = [
        _("Request Number"),
        _("Material Code"),
        _("Material"),
        _("Unit"),
        _("Requester"),
        _("Request Classification"),
        _("Succursale"),
        _("Approved Quantity"),
        _("Quantity Issued"),
        _("Quantity Returned"),
        _("Net Issued Quantity"),
        _("Verified Client Installed"),
        _("Verified Microcom Used"),
        _("Verified Retained"),
        _("Unreconciled Quantity"),
        _("Outcome Status"),
        _("Latest Revision"),
        _("Reconciliation Date"),
        _("Reported By"),
        _("Recorded By"),
        _("Reconciliation Reason"),
        _("Recorded Client Installed"),
        _("Recorded Microcom Used"),
        _("Recorded Retained"),
        _("Recorded Returned"),
        _("Issuance Evidence"),
        _("Material ID"),
        _("Historical Outcome Units"),
    ]

    last_column = get_column_letter(len(headers))

    sheet.append([
        _("Latest available reconciliation at export time for selected approved requests; not the historical state at the selected date.")
    ])
    sheet.merge_cells(f"A1:{last_column}1")

    sheet.append([
        _("Generated At"),
        reporting_time(timezone.now()),
        "Africa/Kinshasa",
    ])

    sheet.append([
        _("Verified outcomes exclude outdated or inconsistent reconciliations. "
          "Recorded outcomes preserve the latest historical declaration. "
          "Physical returns come from stock movements. "
          "Physical quantities use current catalogue units; historical outcome units are separate. "
          "Blank quantities are unknown or unverified. "
          "Original classification and financial records remain unchanged.")
    ])
    sheet.merge_cells(f"A3:{last_column}3")

    sheet.append(headers)

    statuses = {
        "COMPLETE": _("Complete"),
        "UNRECONCILED": _("Unreconciled"),
        "OUTDATED": _("Outdated reconciliation"),
        "NO_ISSUANCE": _("No confirmed issuance"),
        "INCONSISTENT": _("Inconsistent evidence"),
        "FULLY_RETURNED": _("Fully returned"),
    }

    def display_user(actor):
        if actor is None:
            return ""
        return actor.full_name or actor.username

    for row in rows:
        req = row["request"]
        material = row["material"]
        quantity = row["quantity"]
        revision = row["revision"]

        classification, branch = request_extras(req)[:2]

        values = [
            req.request_number,
            material.code,
            material.name,
            material.unit,
            display_user(req.submitted_by),
            classification,
            branch,
            quantity.approved if row["approved_known"] else None,
            quantity.issued if quantity.out_records else None,
            quantity.returned,
            quantity.net_issued if quantity.out_records else None,
            row["client"],
            row["microcom"],
            row["retained"],
            row["unreconciled"],
            statuses[row["status"]],
            revision.revision if revision else None,
            reporting_time(revision.created_at) if revision else "",
            display_user(revision.reported_by) if revision else "",
            display_user(revision.recorded_by) if revision else "",
            revision.reason if revision else "",
            row["recorded_client"],
            row["recorded_microcom"],
            row["recorded_retained"],
            row["recorded_returned"],
            row["physical_status"],
            material.pk,
            row["historical_units"],
        ]
        for value in values:
            if isinstance(value, str):
                if len(value) > 32767:
                    raise ValidationError(_("Reconciliation text exceeds Excel's cell limit."))
        sheet.append([exact_number(value) for value in values])
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"

    if not rows:
        sheet.append([
            _("No material reconciliation evidence for the selected requests.")
        ])

    sheet.freeze_panes = "E5"
    sheet.auto_filter.ref = (
        f"A4:{last_column}{max(4, 4 + len(rows))}"
    )

    sheet.sheet_view.showGridLines = False

    widths = (
        24, 20, 32, 12, 28, 24, 24,
        18, 18, 18, 18, 22, 22, 18,
        22, 28, 16, 24, 28, 28, 55,
        22, 22, 20, 20, 45, 14, 24,
    )

    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[
            get_column_letter(index)
        ].width = width

    for cell in sheet[4]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="17365D")

    for cells in sheet:
        for cell in cells:
            cell.alignment = Alignment(
                wrap_text=True,
                vertical="top",
            )

    status_colors = {
        "COMPLETE": "E2EFDA",
        "UNRECONCILED": "FFF2CC",
        "OUTDATED": "FCE4D6",
        "NO_ISSUANCE": "E7E6E6",
        "INCONSISTENT": "FFC7CE",
        "FULLY_RETURNED": "E2EFDA",
    }

    for index, row in enumerate(rows, 5):
        for column in (*range(8, 16), *range(22, 26)):
            sheet.cell(index, column).number_format = "#,##0.00"

        sheet.cell(index, 16).fill = PatternFill(
            "solid",
            fgColor=status_colors[row["status"]],
        )

    sheet.row_dimensions[1].height = 32
    sheet.row_dimensions[3].height = 48
    sheet.row_dimensions[4].height = 42

    sheet.print_title_rows = "1:4"
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A3
    sheet.page_setup.fitToWidth = 2
    sheet.print_title_cols = 'A:D'
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.print_area = f"A1:{last_column}{sheet.max_row}"

    return sheet
