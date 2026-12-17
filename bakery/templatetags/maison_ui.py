import re
from django import template
from django.templatetags.static import static
from bakery.models import ProductImages, Products
from .maison_metrics import GROUPS, COVERS

register = template.Library()

@register.simple_tag
def studio_menu(apps):
    links = {m['object_name']:m for app in apps for m in app['models'] if m.get('admin_url')}
    groups = []
    for title, names, icons in GROUPS:
        group = [(links.pop(n),i) for n,i in zip(names.split(),icons.split()) if n in links]
        if group:
            groups.append((title,group))
    if links:
        groups.append(('More',[(m,'folder') for m in links.values()]))
    return groups

@register.simple_tag
def studio_photos(cl):
    if not cl or cl.model is not Products:
        return {}
    ids = {p.pk:p.product_code for p in cl.result_list}
    photos = {}
    for pk, path in ProductImages.objects.filter(product_id__in=ids).order_by('display_order').values_list('product_id','image_path'):
        if re.fullmatch(r'(?:[0-9]|[1-4][0-9]|5[01])\.webp',path):
            photos.setdefault(pk,path)
    return {code:static('maison/'+photos.get(pk,str(COVERS.get(code,15))+'.webp')) for pk,code in ids.items() if code}
