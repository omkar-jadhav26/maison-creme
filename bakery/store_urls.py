from django.urls import path
from . import storefront

from .invoices import download

urlpatterns = [
    path("invoice/<int:pk>/", download, name="maison_invoice"),
    path("", storefront.home, name="maison_home"),
    path("api", storefront.catalogue, name="maison_catalogue"),
    path("api/<slug:action>", storefront.submit, name="maison_submit"),
    path("cake-reference/<int:pk>/", storefront.reference, name="maison_reference"),
]
