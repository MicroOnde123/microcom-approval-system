"""Synthetic outcome reporting; SQLite covers reads, PG acceptance covers MVCC."""
from datetime import date
from decimal import Decimal
from io import BytesIO
import os
from pathlib import Path
from unittest import skipUnless
from unittest import TestCase as OfflineTestCase
from unittest.mock import patch, MagicMock
from uuid import uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase, RequestFactory, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils.translation import override, gettext as _
from openpyxl import Workbook, load_workbook

from . import test_stock_report_analytics as analytics
from .models import (Request, RequestMaterialItem, StockMovement,
                     MaterialReconciliation, MaterialReconciliationLine, RequestApproval)
from .stock_report_outcomes import load_material_outcomes, add_material_outcomes
from .stock_report_reconciliation import load_issuance_returns
from .stock_report_export import protect_text_cells
from .stock_report_interactive import enhance


class MaterialOutcomeReportTests(TestCase):
    setUpTestData = analytics.StockReportAnalyticsTests.__dict__['setUpTestData']
    make_request = analytics.StockReportAnalyticsTests.__dict__['make_request']
    export = analytics.StockReportAnalyticsTests.__dict__['export']

    def setUp(self):
        from inventory.models import Succursale
        branch = Succursale.objects.create(code='DEMO', name='Synthetic branch', physical_address='Synthetic address')
        self.req = Request.objects.get(request_number='SEP-1')
        Request.objects.filter(pk=self.req.pk).update(classification='MICROCOM', succursale=branch)
        self.item = self.req.material_items.get(material=self.cable)

    def move(self, kind, amount, material=None):
        return StockMovement.objects.create(request=self.req, material=material or self.cable,
            movement_type=kind, quantity=Decimal(amount), performed_by=self.user)

    def revision(self, allocations, *, previous=None, unit='m', item=None):
        record = MaterialReconciliation.objects.create(request=self.req, previous=previous,
            revision=previous.revision + 1 if previous else 1, recorded_by=self.user,
            reported_by=self.user, reason='=Synthetic reason', token=uuid4(), payload_digest='synthetic')
        for outcome, amount in allocations.items():
            MaterialReconciliationLine.objects.create(reconciliation=record, item=item or self.item,
                outcome=outcome, quantity=Decimal(amount), snapshot={'unit': unit, 'code': self.cable.code, 'issued_quantity': '999'})
        return record

    def rows(self):
        requests = list(Request.objects.filter(pk=self.req.pk).prefetch_related('material_items__material'))
        movements = list(StockMovement.objects.filter(request=self.req).select_related('material'))
        evidence = load_issuance_returns(self.user, requests, movements, 1000, 0)
        return load_material_outcomes(self.user, evidence, 1000, 0)

    def cable_row(self):
        return next(row for row in self.rows() if row['material'].pk == self.cable.pk)

    def test_client_installation_preserves_original_microcom_classification(self):
        self.move('OUT', '5'); self.revision({'CLIENT': '5'})
        row = self.cable_row()
        self.assertEqual((row['status'], row['client'], row['retained']), ('COMPLETE', 5, 0))
        _, wb = self.export({'q': 'SEP-1'})
        self.assertEqual(wb['Material Reconciliation']['F5'].value, 'Microcom')
        self.assertEqual(Request.objects.get(pk=self.req.pk).classification, 'MICROCOM')

    def test_mixed_outcomes_use_movements_not_snapshot_issued_quantity(self):
        self.move('OUT', '5'); self.move('RETURN', '1')
        self.revision({'CLIENT': '2', 'MICROCOM': '1', 'RETAINED': '1', 'RETURNED': '1'})
        row = self.cable_row()
        self.assertEqual([row[k] for k in ('client', 'microcom', 'retained', 'unreconciled')], [2, 1, 1, 0])

    def test_latest_revision_only(self):
        self.move('OUT', '5')
        old = self.revision({'CLIENT': '5'})
        self.revision({'RETAINED': '5'}, previous=old)
        row = self.cable_row()
        self.assertEqual((row['client'], row['retained'], row['revision'].revision), (0, 5, 2))

    def test_revision_without_this_material_has_unknown_recorded_quantities(self):
        self.move('OUT', '5'); self.revision({'CLIENT': '5'})
        self.move('OUT', '2', self.bolt)
        row = next(row for row in self.rows() if row['material'].pk == self.bolt.pk)
        self.assertEqual(row['status'], 'OUTDATED')
        self.assertIsNone(row['recorded_client'])
        self.assertIsNone(row['recorded_retained'])

    def test_subsequent_return_preserves_history_but_excludes_verified(self):
        self.move('OUT', '5'); self.revision({'CLIENT': '5'}); self.move('RETURN', '1')
        row = self.cable_row()
        self.assertEqual((row['status'], row['recorded_client'], row['client'], row['unreconciled']), ('OUTDATED', 5, None, None))

    def test_no_issuance_is_unknown(self):
        row = self.cable_row()
        self.assertEqual(row['status'], 'NO_ISSUANCE')
        self.assertIsNone(row['client'])
        _, wb = self.export({'q': 'SEP-1'})
        self.assertIsNone(wb['Material Reconciliation']['I5'].value)

    def test_unreconciled_is_not_retained(self):
        self.move('OUT', '3.25')
        row = self.cable_row()
        self.assertEqual((row['status'], row['unreconciled'], row['retained']), ('UNRECONCILED', Decimal('3.25'), None))

    def test_fully_returned_without_revision(self):
        self.move('OUT', '5'); self.move('RETURN', '5')
        row = self.cable_row()
        self.assertEqual((row['status'], row['unreconciled'], row['retained']), ('FULLY_RETURNED', 0, None))

    def test_missing_out_with_return_is_inconsistent(self):
        self.move('RETURN', '1')
        self.assertEqual(self.cable_row()['status'], 'INCONSISTENT')

    def test_nonpositive_or_excess_movements_are_not_verified(self):
        self.move('OUT', '6'); self.revision({'CLIENT': '6'})
        self.assertEqual(self.cable_row()['status'], 'INCONSISTENT')
        self.move('OUT', '-1')
        self.assertEqual(self.cable_row()['status'], 'INCONSISTENT')

    def test_duplicate_material_lines_are_not_allocated_arbitrarily(self):
        RequestMaterialItem.objects.create(request=self.req, material=self.cable, quantity=1)
        self.move('OUT', '5'); self.revision({'CLIENT': '5'})
        rows = [row for row in self.rows() if row['material'].pk == self.cable.pk]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['status'], 'INCONSISTENT')
        self.assertIsNone(rows[0]['client'])

    def test_foreign_item_ownership_invalidates_revision(self):
        other = Request.objects.get(request_number='SEP-2').material_items.get()
        self.move('OUT', '5'); self.revision({'CLIENT': '5'}, item=other)
        self.assertEqual(self.cable_row()['status'], 'INCONSISTENT')

    def test_historical_unit_discrepancy_remains_visible(self):
        self.move('OUT', '5'); self.revision({'CLIENT': '5'}, unit='box')
        row = self.cable_row()
        self.assertEqual((row['status'], row['historical_units'], row['recorded_client']), ('INCONSISTENT', 'box', 5))
        self.assertIsNone(row['client'])

    def test_malformed_snapshot_does_not_crash_or_verify(self):
        self.move('OUT', '5'); record = self.revision({'CLIENT': '5'})
        MaterialReconciliationLine.objects.filter(reconciliation=record).update(snapshot=[])
        self.assertEqual(self.cable_row()['status'], 'INCONSISTENT')

    def test_snapshot_material_identity_mismatch_is_not_verified(self):
        self.move('OUT', '5'); record = self.revision({'CLIENT': '5'})
        MaterialReconciliationLine.objects.filter(reconciliation=record).update(snapshot={'code': 'OTHER', 'unit': 'm'})
        self.assertEqual(self.cable_row()['status'], 'INCONSISTENT')

    def test_incompatible_historical_units_are_never_added_as_one_quantity(self):
        duplicate = RequestMaterialItem.objects.create(request=self.req, material=self.cable, quantity=2)
        record = self.revision({'CLIENT': '3'})
        MaterialReconciliationLine.objects.create(reconciliation=record, item=duplicate, outcome='CLIENT', quantity=2,
            snapshot={'code': self.cable.code, 'unit': 'box'})
        row = self.cable_row()
        self.assertEqual(row['recorded_client'], 'box: 2.00; m: 3.00')
        self.assertIsNone(row['client'])

    def test_large_decimal_quantity_survives_excel_without_rounding(self):
        rows = self.rows()
        rows[0]['quantity'].approved = Decimal('123456789012345.67')
        wb = Workbook(); sheet = add_material_outcomes(wb, self.user, rows)
        raw = BytesIO(); wb.save(raw); raw.seek(0)
        sheet = load_workbook(raw)[sheet.title]
        self.assertEqual(sheet['H5'].value, '123456789012345.67')
        self.assertEqual(sheet['H5'].data_type, 's')

    def test_reconciliation_line_loading_is_bounded(self):
        rows = self.rows()
        # Simulate malformed legacy data exceeding four outcomes per source row.
        with patch('requests_app.stock_report_outcomes.MaterialReconciliationLine.objects.filter') as lookup:
            lookup.return_value.values.return_value.order_by.return_value.__getitem__.return_value = [{}] * 9
            with self.assertRaises(ValidationError): load_material_outcomes(self.user, rows, 2, 0)

    def test_permissions_on_loader_and_writer(self):
        self.user.can_manage_stock = False
        with self.assertRaises(PermissionDenied): load_material_outcomes(self.user, [], 100, 0)
        with self.assertRaises(PermissionDenied): add_material_outcomes(Workbook(), self.user, [])

    def test_filters_match_original_report(self):
        for params in ({'q': 'SEP-1'}, {'department': self.other.pk}, {'date_from': '2026-10-01'}):
            _, wb = self.export(params)
            self.assertEqual({r[0] for r in list(wb.active.values)[4:]},
                             {r[0] for r in list(wb['Material Reconciliation'].values)[4:]})

    def test_row_budget(self):
        rows = self.rows()
        with self.assertRaises(ValidationError): load_material_outcomes(self.user, rows, 2, 1)

    def test_english_french_save_load_and_literal_reason(self):
        self.move('OUT', '5'); self.revision({'CLIENT': '5'})
        for language in ('en', 'fr'):
            with override(language):
                response, wb = self.export({'q': 'SEP-1'}, language)
                sheet = wb[_('Material Reconciliation')]
                self.assertLessEqual(len(sheet.title), 31)
                self.assertEqual(sheet['U5'].value, '=Synthetic reason')
                self.assertEqual(sheet['U5'].data_type, 's')
                self.assertEqual(sheet.tables['MicrocomDetail7'].ref, 'A4:AC6')
                self.assertEqual(sheet.freeze_panes, 'E5')

    def test_text_cell_budget_before_openpyxl_truncation(self):
        rows = self.rows(); rows[0]['physical_status'] = 'x' * 32768
        with self.assertRaises(ValidationError): add_material_outcomes(Workbook(), self.user, rows)

    def test_interactive_totals_exclude_history_and_separate_units(self):
        self.move('OUT', '5'); self.revision({'CLIENT': '5'}); self.move('RETURN', '1')
        _, wb = self.export({'q': 'SEP-1'})
        totals = [r for r in wb['Visible Totals'].values if r[0] == 'Material Reconciliation']
        self.assertFalse(any(str(r[1]).startswith('Recorded') for r in totals))
        self.assertEqual({r[2]: r[3] for r in totals if r[1] == 'Approved Quantity'}, {'m': 5, 'pcs': 2})
        self.assertTrue(all(r[3] == 0 for r in totals if r[1] == 'Verified Client Installed'))

    def test_loader_query_count_is_bounded(self):
        self.revision({'CLIENT': '5'})
        requests = list(Request.objects.filter(status='APPROVED').prefetch_related('material_items__material'))
        evidence = load_issuance_returns(self.user, requests, [], 1000, 0)
        with self.assertNumQueries(2): load_material_outcomes(self.user, evidence, 1000, 0)

    def test_export_reads_only_and_preserves_operational_and_financial_state(self):
        from inventory.models import Material
        from invoicing.models import Invoice
        models = (Request, RequestMaterialItem, StockMovement, RequestApproval, Material, Invoice,
                  MaterialReconciliation, MaterialReconciliationLine)
        self.move('OUT', '5'); self.revision({'CLIENT': '5'})
        before = [list(model.objects.order_by('pk').values()) for model in models]
        self.user.has_perm('invoicing.view_invoice')
        from .views import export_material_report_excel
        request = RequestFactory().get('/', {'q': 'SEP-1'}); request.user = self.user
        with CaptureQueriesContext(connection) as queries: response = export_material_report_excel(request)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(q['sql'].lstrip().upper().startswith('SELECT') for q in queries))
        self.assertEqual(before, [list(model.objects.order_by('pk').values()) for model in models])

    @skipUnless(os.environ.get('GENERATE_OUTCOME_SAMPLES') == '1', 'Opt-in synthetic acceptance workbooks')
    def test_generate_acceptance_workbooks(self):
        self.move('OUT', '5'); self.move('RETURN', '1')
        self.revision({'CLIENT': '2', 'MICROCOM': '1', 'RETAINED': '1', 'RETURNED': '1'})
        self.move('OUT', '2', self.bolt)
        for number, scenario in [('DEMO-OUTDATED', 'outdated'), ('DEMO-RETURNED', 'returned'),
                                 ('DEMO-RETAINED', 'retained'), ('DEMO-UNRECONCILED', 'unreconciled')]:
            self.req = self.make_request(number, self.destination, date(2026, 9, 5), [(self.cable, 5)])
            self.item = self.req.material_items.get()
            self.move('OUT', '5')
            if scenario == 'returned': self.move('RETURN', '5')
            elif scenario != 'unreconciled':
                self.revision({'CLIENT' if scenario == 'outdated' else 'RETAINED': '5'})
                if scenario == 'outdated': self.move('RETURN', '1')
        folder = Path(__file__).resolve().parent.parent / 'local_artifacts'
        folder.mkdir(exist_ok=True)
        for language in ('en', 'fr'):
            response, wb = self.export(language=language)
            self.assertEqual(len(wb['Graphs' if language == 'en' else 'Graphiques']._charts), 7)
            with override(language):
                sheet = wb[_('Material Reconciliation')]
                statuses = {row[15] for row in list(sheet.values)[4:]}
                self.assertTrue({_('Complete'), _('Unreconciled'), _('Outdated reconciliation'), _('Fully returned')} <= statuses)
            (folder / f'material_reconciliation_{language}.xlsx').write_bytes(response.content)


class ReportingSnapshotOfflineTests(OfflineTestCase):
    def test_postgresql_starts_read_only_repeatable_read_before_view(self):
        from .stock_report_export import report_snapshot
        with patch('requests_app.stock_report_export.connection') as db, patch('requests_app.stock_report_export.transaction.atomic'):
            db.vendor = 'postgresql'; db.in_atomic_block = False
            view = MagicMock(return_value='synthetic')
            result = report_snapshot(view)()
            db.cursor.return_value.__enter__.return_value.execute.assert_called_once_with(
                'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            self.assertEqual(result, 'synthetic')
            view.assert_called_once_with()

    def test_nested_postgresql_transaction_fails_closed(self):
        from .stock_report_export import report_snapshot
        with patch('requests_app.stock_report_export.connection') as db:
            db.vendor = 'postgresql'; db.in_atomic_block = True
            db.cursor.return_value.__enter__.return_value.fetchone.return_value = ('read committed',)
            view = MagicMock()
            self.assertEqual(report_snapshot(view)().status_code, 503)
            view.assert_not_called()

    def test_existing_repeatable_snapshot_can_be_reused(self):
        from .stock_report_export import report_snapshot
        with patch('requests_app.stock_report_export.connection') as db:
            db.vendor = 'postgresql'; db.in_atomic_block = True
            db.cursor.return_value.__enter__.return_value.fetchone.return_value = ('repeatable read',)
            view = MagicMock(return_value='synthetic')
            self.assertEqual(report_snapshot(view)(), 'synthetic')
            view.assert_called_once_with()
