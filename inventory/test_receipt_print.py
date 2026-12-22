from decimal import Decimal
from html import unescape
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from core.models import CompanyDocumentSettings, SeasonalAppearance
from inventory.models import Material, MaterialReceiptLine
from inventory.test_material_entries import Fixtures
from requests_app.models import StockMovement


class ReceiptPrintTests(Fixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.receipt, _ = self.receive()
        self.url = reverse('material_receipt_print', args=[self.receipt.pk])
        self.client.force_login(self.user)

    def test_snapshot_multiline_and_no_financial_or_balance_information(self):
        line = self.receipt.lines.get()
        snapshot = dict(line.material_snapshot, name='Original Cable', unit_price='98765.43', currency='USD')
        line.material_snapshot = snapshot
        line.save(update_fields=['material_snapshot'])
        self.material.name = 'Changed catalogue'
        self.material.save(update_fields=['name'])
        other = Material.objects.create(name='Second item', code='ITEM2', category=self.category, unit='pcs')
        movement = StockMovement.objects.create(material=other, quantity=3, movement_type='IN', performed_by=self.user)
        MaterialReceiptLine.objects.create(receipt=self.receipt, material=other, quantity=Decimal('3'), stock_after=3, movement=movement)
        html = self.client.get(self.url).content.decode()
        for value in (self.receipt.reference, 'Original Cable', 'Second item', 'Supplier', 'DEL-1'):
            self.assertIn(value, html)
        for value in ('Changed catalogue', '98765.43', 'USD', 'Stock before', 'Stock after', 'seasonal.css', 'seasonal.js'):
            self.assertNotIn(value, html)
        self.assertIn('Current catalogue:', html)

    def test_legacy_optional_values_and_bilingual(self):
        self.receipt.transaction_type = None
        self.receipt.supplier = self.receipt.delivery_reference = self.receipt.notes = ''
        self.receipt.save(update_fields=['transaction_type', 'supplier', 'delivery_reference', 'notes'])
        self.receipt.lines.update(material_snapshot=None)
        english = unescape(self.client.get(self.url).content.decode())
        self.assertIn('Stock entry slip', english)
        self.assertIn('Current catalogue:', english)
        self.assertIn('Not recorded', english)
        self.assertNotIn('Delivery reference', english)
        self.client.cookies['django_language'] = 'fr'
        french = unescape(self.client.get(self.url).content.decode())
        self.assertIn("Bon d'entrée", french)
        self.assertIn('Catalogue actuel', french)
        self.assertIn('Imprimer / Enregistrer en PDF', french)
        self.assertNotIn('Fournisseur', french)

    def test_permissions_and_get_only(self):
        self.assertEqual(self.client.post(self.url).status_code, 405)
        self.assertEqual(self.client.get(reverse('material_receipt_print', args=[999999])).status_code, 404)
        standard = get_user_model().objects.create_user(username='standard')
        self.client.force_login(standard)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        standard.is_staff = True
        standard.save(update_fields=['is_staff'])
        self.assertEqual(self.client.get(self.url).status_code, 403)
        admin = get_user_model().objects.create_superuser(username='superuser', password='test')
        self.client.force_login(admin)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_view_is_read_only_and_never_loads_seasonal_decorations(self):
        SeasonalAppearance.objects.create(enabled=True, theme='christmas')
        before = list(MaterialReceiptLine.objects.values())
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(not q['sql'].lstrip().upper().startswith(('INSERT','UPDATE','DELETE','REPLACE')) for q in queries))
        self.assertEqual(before, list(MaterialReceiptLine.objects.values()))
        self.assertNotContains(response, 'seasonal.css')
        self.assertNotContains(response, 'seasonal.js')

    def test_branding_and_actions(self):
        CompanyDocumentSettings.objects.create(company_name='Example company', company_address='Example address', contact_details='example contact')
        self.assertContains(self.client.get(self.url), 'Example company')
        self.assertNotContains(self.client.get(self.url), 'Example address')
        self.assertNotContains(self.client.get(self.url), 'example contact')
        self.assertNotContains(self.client.get(self.url), '<img')
        self.assertContains(self.client.get(reverse('material_receipt_history')), self.url)
        self.assertContains(self.client.get(reverse('material_receipt_detail', args=[self.receipt.pk])), self.url)
        self.assertContains(self.client.get(reverse('material_entries'), {'receipt': self.receipt.pk}), self.url)
    def test_linked_movement_ids_and_unavailable_fallback(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from inventory.receipt_history import display_receipt
        from inventory.models import MaterialReceipt
        original = self.receipt.lines.get()
        self.assertContains(self.client.get(self.url), f'#{original.movement_id}')
        long_movement = StockMovement.objects.create(id=1234567890123456789, material=self.material, quantity=1, movement_type='IN')
        MaterialReceiptLine.objects.create(receipt=self.receipt, material=self.material, quantity=1, stock_after=1, movement=long_movement)
        self.assertContains(self.client.get(self.url), '#1234567890123456789')
        displayed = display_receipt(MaterialReceipt.objects.prefetch_related('lines__material__category').get(pk=self.receipt.pk))
        displayed['line_rows'][0]['line'] = SimpleNamespace(quantity=Decimal('1'), movement_id=None)
        with patch('inventory.receipt_history.display_receipt', return_value=displayed):
            self.assertContains(self.client.get(self.url), 'Unavailable')
            self.client.cookies['django_language'] = 'fr'
            self.assertContains(self.client.get(self.url), 'Non disponible')
