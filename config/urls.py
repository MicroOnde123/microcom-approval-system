from requests_app import notification_views
from django.contrib import admin
from django.urls import path, include
from core.views import dashboard, open_seasonal_gift, claim_new_year_celebration
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from accounts.forms import CustomPasswordResetForm
from requests_app import material_outcome_views

from requests_app.views import (
    create_request,
    agent_user_search,
    site_search,
    my_requests,
    pending_approvals,
    approval_detail,
    request_detail,
    update_material_issue_note,
    edit_request,
    cancel_request,
    approved_document,
    material_document,
    approval_history,
    permission_document,
    material_reports,
    administration_reports,
    administration_report_document,
    bulk_print_material_documents,
    export_material_report_csv,
    notification_count, return_material_to_stock, export_material_report_excel,
)

from inventory.entry_views import material_entries, create_material_category, cancel_material_entry_draft
from inventory.price_views import material_price
from inventory.receipt_history import receipt_history, receipt_detail, receipt_print

urlpatterns = [
    path("requests/site-directory/", site_search, name="site_search"),
    path("notifications/", notification_views.inbox, name="notification_inbox"),
    path("notifications/live/", notification_views.snapshot, name="notification_snapshot"),
    path("notifications/<int:notice_id>/read/", notification_views.read, name="notification_read"),
    path("materials/entries/prices/<int:material_id>/", material_price, name="material_entry_price"),
    path("materials/entries/history/", receipt_history, name="material_receipt_history"),
    path("materials/entries/receipts/<int:receipt_id>/", receipt_detail, name="material_receipt_detail"),
    path("materials/entries/receipts/<int:receipt_id>/print/", receipt_print, name="material_receipt_print"),
    path("materials/categories/create/", create_material_category, name="create_material_category"),
    path("materials/entries/", material_entries, name="material_entries"),
    path("materials/entries/drafts/<int:draft_id>/cancel/", cancel_material_entry_draft, name="cancel_material_entry_draft"),
    path("requests/<int:request_id>/material-outcomes/", material_outcome_views.workspace, name="material_outcomes"),
    path("return-receipts/<int:receipt_id>/pdf/", material_outcome_views.receipt_pdf, name="return_receipt_pdf"),
    path("return-receipt-artifacts/<int:artifact_id>/", material_outcome_views.receipt_artifact, name="return_receipt_artifact"),
    path("requests/<int:request_id>/material-documents/<str:kind>/", material_document, name="material_document"),
    path("invoices/", include("invoicing.urls")),
    # LANGUAGE SWITCHER
    path("i18n/", include("django.conf.urls.i18n")),

    # DASHBOARD
    path("", dashboard, name="dashboard"),
    path("seasonal/gift/open/", open_seasonal_gift, name="open_seasonal_gift"),
    path("seasonal/celebration/claim/", claim_new_year_celebration, name="claim_new_year_celebration"),

    # ADMIN
    path("admin/", admin.site.urls),

    # AUTH
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    path("requests/agent-users/", agent_user_search, name="agent_user_search"),
    # REQUESTS
    path("requests/", my_requests, name="my_requests"),
    path("requests/create/", create_request, name="create_request"),
    path("requests/<int:request_id>/", request_detail, name="request_detail"),
    path(
        "requests/<int:request_id>/material-issue-note/",
        update_material_issue_note,
        name="update_material_issue_note",
    ),
    path("requests/<int:request_id>/edit/", edit_request, name="edit_request"),
    path("requests/<int:request_id>/cancel/", cancel_request, name="cancel_request"),
    

    # APPROVALS
    path("approvals/pending/", pending_approvals, name="pending_approvals"),
    path("approvals/<int:approval_id>/", approval_detail, name="approval_detail"),
    path("approvals/history/", approval_history, name="approval_history"),

    # DOCUMENTS
    path(
        "requests/<int:request_id>/approved-document/",
        approved_document,
        name="approved_document",
    ),

    path(
        "requests/<int:request_id>/permission-document/",
        permission_document,
        name="permission_document",
    ),

    path("administration/reports/", administration_reports, name="administration_reports"),
    path("administration/reports/<int:request_id>/document/", administration_report_document, name="administration_report_document"),

    # MATERIAL REPORTS
    path(
        "materials/reports/",
        material_reports,
        name="material_reports",
    ),

    path(
        "materials/reports/bulk-print/",
        bulk_print_material_documents,
        name="bulk_print_material_documents",
    ),

    path(
        "materials/reports/export-csv/",
        export_material_report_csv,
        name="export_material_report_csv",
    ),

    path(
        "notifications/count/",
        notification_count,
        name="notification_count",
    ),
    path(
        "materials/return/<int:item_id>/",
        return_material_to_stock,
        name="return_material_to_stock",
    ),
    path(
        "materials/reports/export-excel/",
        export_material_report_excel,
        name="export_material_report_excel",
    ),

    # PASSWORD RESET
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="auth/password_reset.html",
            form_class=CustomPasswordResetForm,
            extra_email_context={
                "domain": "10.100.100.150",
                "protocol": "http",
                "site_name": "Microcom Approval System",
            },
        ),
        name="password_reset",
    ),

    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="auth/password_reset_done.html"
        ),
        name="password_reset_done",
    ),

    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="auth/password_reset_confirm.html"
        ),
        name="password_reset_confirm",
    ),

    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="auth/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Localize Material Entries denials; all other paths retain Django defaults.
handler403 = "inventory.entry_i18n.permission_denied"
