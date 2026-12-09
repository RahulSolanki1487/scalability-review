"""Django views. See tests/dummies/README.md for the PLANTED marker format."""
from django.http import JsonResponse

from .models import Country, Order


def order_list(request):
    # PLANTED:DATA-UNBOUNDED the whole table is loaded; there is no pagination
    orders = Order.objects.all()
    rows = []
    for o in orders:
        # PLANTED:GAP the lazy foreign key issues one query per order (missing select_related); the scanner has no Django ORM pattern
        rows.append({"id": o.id, "customer": o.customer.name})
    return JsonResponse({"orders": rows})


def country_choices():
    # PLANTED:FALSEPOS:DATA-UNBOUNDED a tiny fixed lookup table (about 200 rows) is fine to load whole; the scanner cannot tell
    return [c.name for c in Country.objects.all()]
