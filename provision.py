"""Create the classroom copy on an empty PostgreSQL database only."""
import csv,json,os,secrets,sys,subprocess,shutil
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit
from decimal import Decimal
ROOT=Path(__file__).resolve().parent

def seed():
    from django.db import connection,transaction,models
    from django.core.management import call_command
    from django.apps import apps
    from django.core.management.color import no_style
    from bakery.models import Categories,Products,ProductImages
    with transaction.atomic():
        if connection.introspection.table_names():
            raise SystemExit("Database already contains tables. Stopped without changing it.")
        call_command("migrate",interactive=False,verbosity=0)
        tables={m._meta.db_table:m for m in apps.get_app_config("bakery").get_models()}
        with connection.schema_editor() as editor:
            for model in tables.values():
                editor.create_model(model)
        with connection.cursor() as cursor:
            for name,rows in json.loads((ROOT/'sample.json').read_text(encoding='utf-8')).items():
                fields=tables[name]._meta.fields
                columns=','.join(connection.ops.quote_name(f.column) for f in fields)
                placeholders=','.join(['%s']*len(fields))
                if name=='products':
                    rows=[r+[None,None,False] for r in rows]
                for row in rows:
                    if len(row)!=len(fields):
                        raise ValueError(name)
                    for i,f in enumerate(fields):
                        if isinstance(f,models.BooleanField) and row[i] is not None:
                            row[i]=bool(row[i])
                    cursor.execute(f'INSERT INTO "{name}" ({columns}) VALUES ({placeholders})',row)
            for stmt in connection.ops.sequence_reset_sql(no_style(),list(tables.values())):
                cursor.execute(stmt)
        with (ROOT/'products.tsv').open(encoding='utf-8') as f:
            cats={c.category_name:c for c in Categories.objects.all()}
            for i,r in enumerate(csv.DictReader(f,delimiter='\t'),20):
                price=Decimal(r['price'])
                p=Products.objects.create(product_code=f'MC25-{i:03}',product_name=r['name'],category=cats[r['category']],
                  selling_price=price,description=r['description'],is_customizable=price>=700,
                  allergen_info='Demo item. Confirm ingredients and allergens with the bakery.')
                ProductImages.objects.create(product=p,image_path=f'{i}.webp',alt_text=p.product_name)
        if Products.objects.count()!=37:
            raise ValueError("Check product imports")
    print('Cloud tables ready. 37 products.')

def main():
    os.chdir(ROOT)
    if not (ROOT/'.vercel/project.json').exists():
        sys.exit('Run vercel link first. Use a NEW project.')
    npx=shutil.which('npx.cmd' if os.name=='nt' else 'npx')
    if not npx:sys.exit('Node.js and npx required.')
    addr=getpass('Paste Neon connection string (hidden): ').strip()
    host=urlsplit(addr).hostname or ''
    if not host.endswith('.neon.tech') or not addr.startswith(('postgresql://','postgres://')):
        sys.exit('Copy the raw Neon connection string only.')
    os.environ.update(DATABASE_URL=addr,DJANGO_SECRET_KEY=secrets.token_urlsafe(55),DJANGO_SETTINGS_MODULE='config.settings')
    import django
    django.setup()
    from django.core.management import call_command
    from django.db import connection
    from django.contrib.auth import get_user_model
    print('Cloud host:',host)
    if not connection.introspection.table_names():
        if input('Create demo tables in this empty Neon database? Type YES: ')!='YES':return
        seed()
    else:
        from bakery.models import Products,PrivatePhoto
        if PrivatePhoto._meta.db_table not in connection.introspection.table_names() or Products.objects.filter(product_code__startswith='MC25-').count()!=32:
            sys.exit('Unrecognized database. Use a new empty Neon project.')
    if not get_user_model().objects.filter(is_superuser=True).exists():
        call_command('createsuperuser')
    call_command('check',databases=['default'])
    print('Linked Vercel project:',json.loads((ROOT/'.vercel/project.json').read_text())['projectId'])
    if input('Save two production secrets on this new Vercel project? Type YES: ')!='YES':return
    for key in ['DATABASE_URL','DJANGO_SECRET_KEY']:
        result=subprocess.run([npx,'--yes','vercel@69.4.0','env','add',key,'--environment','production','--sensitive','--yes'],input=os.environ[key].encode(),env={k:v for k,v in os.environ.items() if k not in ('DATABASE_URL','DJANGO_SECRET_KEY')})
        if result.returncode:
            sys.exit('Stopped. Check existing Vercel environment variables before retrying.')
    print('Ready. Run npx --yes vercel@69.4.0 deploy --prod')
if __name__=='__main__':main()
