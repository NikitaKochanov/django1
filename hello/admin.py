from django.contrib import admin
from django.utils.html import format_html
from .models import *


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'phone', 'email', 'case_count', 'created_at')
    search_fields = ('first_name', 'last_name', 'phone', 'email')
    list_filter = ('created_at',)

    def full_name(self, obj):
        return f"{obj.last_name} {obj.first_name}"

    full_name.short_description = "ФИО"

    def case_count(self, obj):
        return obj.cases.count()

    case_count.short_description = "Количество дел"


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    list_display = ('title', 'client', 'case_number', 'case_type', 'status', 'responsible', 'start_date')
    list_filter = ('status', 'case_type', 'responsible', 'created_at')
    search_fields = ('title', 'case_number', 'client__first_name', 'client__last_name')
    raw_id_fields = ('client', 'responsible')
    date_hierarchy = 'created_at'


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'document_type', 'case', 'uploaded_by', 'created_at')
    list_filter = ('document_type', 'created_at')
    search_fields = ('title', 'description')
    date_hierarchy = 'created_at'


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'assigned_to', 'priority', 'completed', 'due_date')
    list_filter = ('priority', 'completed', 'assigned_to')
    search_fields = ('title', 'description')
    date_hierarchy = 'due_date'


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
    'invoice_number', 'client', 'issued_date', 'due_date', 'status', 'total_amount', 'paid_amount', 'remaining_amount')
    list_filter = ('status', 'issued_date')
    search_fields = ('invoice_number', 'client__first_name', 'client__last_name')
    readonly_fields = ('remaining_amount_display',)

    def remaining_amount(self, obj):
        return obj.get_remaining_amount()

    remaining_amount.short_description = "Остаток"

    def remaining_amount_display(self, obj):
        remaining = obj.get_remaining_amount()
        if remaining > 0:
            return format_html('<span style="color: red;">{}</span>', remaining)
        return format_html('<span style="color: green;">{}</span>', remaining)

    remaining_amount_display.short_description = "Остаток к оплате"


# Регистрируем остальные модели
admin.site.register(ContactPerson)
admin.site.register(Interaction)
admin.site.register(Appointment)
admin.site.register(Payment)
admin.site.register(Expense)
admin.site.register(TimeEntry)