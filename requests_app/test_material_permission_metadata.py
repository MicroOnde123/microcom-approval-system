from copy import deepcopy
from types import SimpleNamespace

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.translation import override

from .models import Request, StockMovement
from .views import build_permission_metadata
from .agents import rendered_names
from .site_selection import site_names
from .test_stock_safety import StockSafetyFixtures


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
)
class MaterialPermissionMetadataTests(StockSafetyFixtures, TestCase):

    def contaminated_metadata(self, group="SITE_AUTHORIZATION"):
        return {
            "permission_group": group,
            "permission_subgroup": "",
            "site": "Incorrect authorization site",
            "destination": "Incorrect destination",
            "microcom_agents": "Incorrect agent",
            "site_selections": [],
            "agent_selections": [],
        }

    def test_new_material_metadata_ignores_permission_fields(self):
        for group in ("SITE_AUTHORIZATION", "LEAVE_PERMISSION"):
            with self.subTest(group=group):
                form = SimpleNamespace(
                    cleaned_data={
                        "request_type": self.request_type,
                        **self.contaminated_metadata(group),
                    },
                    instance=SimpleNamespace(metadata_json={}),
                )
                self.assertEqual(build_permission_metadata(form), {})

    def test_edit_removes_invalid_metadata_preserves_other_data(self):
        original = {
            **self.contaminated_metadata(),
            "custom_metadata": {"preserved": True},
        }

        form = SimpleNamespace(
            cleaned_data={
                "request_type": self.request_type,
                **self.contaminated_metadata(),
            },
            instance=SimpleNamespace(
                metadata_json=deepcopy(original)
            ),
        )

        result = build_permission_metadata(form)

        self.assertEqual(
            result,
            {"custom_metadata": {"preserved": True}},
        )
        self.assertEqual(form.instance.metadata_json, original)

    def test_historical_material_ignores_authorization_names(self):
        self.req.metadata_json = self.contaminated_metadata()

        self.assertEqual(rendered_names(self.req), "")
        self.assertEqual(site_names(self.req), [])

    def test_contaminated_approved_material_document_routing(self):
        metadata = self.contaminated_metadata()

        Request.objects.filter(pk=self.req.pk).update(
            metadata_json=metadata
        )

        self.req.refresh_from_db()
        self.issue()

        self.assertEqual(self.req.status, "APPROVED")
        self.assertTrue(self.req.stock_deducted)
        self.assertEqual(self.balance(), 90)

        self.client.force_login(self.other)

        with override("en"):
            detail = self.client.get(
                reverse("request_detail", args=[self.req.pk])
            )

            self.assertEqual(detail.status_code, 200)

            permission_url = reverse(
                "permission_document", args=[self.req.pk]
            )

            self.assertNotContains(
                detail, f'href="{permission_url}"'
            )

            for kind in ("BC", "BS"):
                url = reverse(
                    "material_document",
                    args=[self.req.pk, kind],
                )

                self.assertContains(detail, url)
                self.assertEqual(
                    self.client.get(url).status_code, 200
                )

                self.assertEqual(
                    self.client.post(url).status_code, 302
                )

                self.assertEqual(
                    self.client.get(url).status_code, 200
                )

            response = self.client.get(permission_url)
            self.assertEqual(response.status_code, 302)

        self.assertEqual(self.balance(), 90)

        self.assertEqual(
            StockMovement.objects.filter(
                request=self.req,
                movement_type="OUT",
            ).count(),
            1,
        )

        self.assertEqual(
            self.req.material_documents.count(), 2
        )

        self.req.refresh_from_db()
        self.assertEqual(self.req.metadata_json, metadata)
