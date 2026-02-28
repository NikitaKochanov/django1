from django import template

register = template.Library()

@register.filter
def status_count(queryset, status):
    """Подсчет количества дел по статусу"""
    return queryset.filter(status=status).count()