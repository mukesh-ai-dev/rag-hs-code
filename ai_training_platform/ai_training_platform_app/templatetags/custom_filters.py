# your_app/templatetags/custom_filters.py
from django import template

register = template.Library()

@register.filter
def split(value, arg):
    """Splits a string by the given delimiter and returns a list."""
    return value.split(arg)
