from django.urls import path
from . import views

urlpatterns = [
    # PUBLIC
    path("", views.welcome_page, name="welcome_page"),
    path("apply/<slug:company_slug>/", views.apply_home, name="visa_apply"),
    path(
        "apply/<slug:company_slug>/track/",
        views.track_application,
        name="track_application",
    ),
    path(
        "apply/<slug:company_slug>/confirm/<str:token>/",
        views.confirmation,
        name="visa_confirmation",
    ),
    # PUBLIC LINK (Stage 4)
    path("f/<str:token>/", views.apply_via_link, name="apply_via_link"),
    path("f/<str:token>/track/", views.track_via_link, name="track_via_link"),
    path(
        "f/<str:token>/confirm/<str:app_token>/",
        views.confirm_via_link,
        name="visa_confirmation_via_link",
    ),
    # API
    path(
        "api/<slug:company_slug>/visa-types/",
        views.visa_types_json,
        name="visa_types_json",
    ),
    path(
        "api/<slug:company_slug>/checklist/",
        views.checklist_json,
        name="checklist_json",
    ),
    path("api/ocr-scan/", views.ocr_scan_api, name="ocr_scan"),
    # OTP
    path("send-otp/", views.send_otp, name="send_otp"),
    path("verify-otp/", views.verify_otp, name="verify_otp"),
    path("check-otp/", views.check_otp, name="check_otp"),
    # LANGUAGE SWITCH
    path(
        "lang/<str:lang>/",
        views.switch_language_redirect,
        name="switch_language_redirect",
    ),
    # ADMIN PANEL
    path("admin-panel/dashboard/", views.agency_dashboard, name="agency_dashboard"),
    path("admin-panel/applications/", views.application_list, name="application_list"),
    path("admin-panel/clients/", views.manage_clients, name="manage_clients"),
    path(
        "admin-panel/clients/<str:phone>/",
        views.client_detail,
        name="client_detail",
    ),
    path(
        "admin-panel/toggle-documents/",
        views.toggle_documents_section,
        name="toggle_documents_section",
    ),
    path(
        "admin-panel/frontend-settings/",
        views.frontend_settings,
        name="frontend_settings",
    ),
    path(
        "admin-panel/application/<int:application_id>/",
        views.application_detail,
        name="visa_application_detail",
    ),
    path(
        "admin-panel/application/<int:application_id>/print/",
        views.application_print,
        name="application_print",
    ),
    path(
        "admin-panel/application/<int:application_id>/download-all/",
        views.download_all_documents,
        name="download_all_documents",
    ),
    path(
        "admin-panel/document/<int:document_id>/download/",
        views.secure_document_download,
        name="secure_document_download",
    ),
    # CHECKLIST MANAGER
    path("admin-panel/checklist/", views.manage_checklist, name="manage_checklist"),
    path("admin-panel/checklist/edit/", views.edit_requirement, name="add_requirement"),
    path(
        "admin-panel/checklist/edit/<int:requirement_id>/",
        views.edit_requirement,
        name="edit_requirement",
    ),
    path(
        "admin-panel/checklist/<int:requirement_id>/delete/",
        views.confirm_delete_requirement,
        name="confirm_delete_requirement",
    ),
    path(
        "admin-panel/checklist/<int:requirement_id>/delete/confirm/",
        views.delete_requirement,
        name="delete_requirement",
    ),
    # EMBEDDED DJANGO ADMIN
    path(
        "admin-panel/django-admin/", views.django_admin_embed, name="django_admin_embed"
    ),
    # ROOT ADMIN
    path("admin-panel/companies/", views.manage_companies, name="manage_companies"),
    path("admin-panel/companies/create/", views.create_company, name="create_company"),
    # COMPANY MANAGEMENT (Stage 2)
    path(
        "admin-panel/companies/<slug:slug>/",
        views.company_detail,
        name="company_detail",
    ),
    path(
        "admin-panel/companies/<slug:slug>/edit/",
        views.edit_company,
        name="edit_company",
    ),
    path(
        "admin-panel/companies/<slug:slug>/suspend/",
        views.suspend_company,
        name="suspend_company",
    ),
    path(
        "admin-panel/companies/<slug:slug>/activate/",
        views.activate_company,
        name="activate_company",
    ),
    path(
        "admin-panel/companies/<slug:slug>/archive/",
        views.archive_company,
        name="archive_company",
    ),
    path(
        "admin-panel/companies/<slug:slug>/stats/",
        views.company_stats,
        name="company_stats",
    ),
    # STAFF MANAGEMENT
    path("admin-panel/staff/", views.manage_staff, name="manage_staff"),
    path("admin-panel/staff/create/", views.create_staff, name="create_staff"),
    # PUBLIC LINK MANAGEMENT (Stage 4)
    path(
        "admin-panel/public-links/",
        views.manage_public_links,
        name="manage_public_links",
    ),
    path(
        "admin-panel/public-links/create/",
        views.create_public_link,
        name="create_public_link",
    ),
    path(
        "admin-panel/public-links/<int:link_id>/edit/",
        views.edit_public_link,
        name="edit_public_link",
    ),
    path(
        "admin-panel/public-links/<int:link_id>/toggle/",
        views.toggle_public_link,
        name="toggle_public_link",
    ),
    path(
        "admin-panel/public-links/<int:link_id>/qr.png",
        views.public_link_qr,
        name="public_link_qr",
    ),
    path(
        "admin-panel/public-links/<int:link_id>/preview/",
        views.public_link_preview,
        name="public_link_preview",
    ),
]
