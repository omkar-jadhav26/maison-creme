"""Aggregate by product ID, using line amounts after discounts and before tax."""
from decimal import Decimal as D


def analyse(orders, lines):
    balances = {key: gross-tax for key, gross, tax in
                orders.values_list('pk','final_amount','tax_amount')}
    seen, by_product = set(), {}
    fields = ('order_id','product_id','product__product_name','quantity','subtotal',
              'tax_amount','recorded_cost','snapshot__pk','snapshot__approval_id')
    for oid, pid, name, qty, subtotal, tax, cost, snap, approval in lines.values_list(*fields).iterator():
        net = subtotal-tax
        seen.add(oid)
        balances[oid] = balances.get(oid,D(0))-net
        p = by_product.setdefault(pid,dict(id=pid,name=name,units=0,net=D(0),cost=D(0),
                                            sources=set(),orders=set()))
        p['orders'].add(oid)
        p['units'] += qty
        p['net'] += net
        if cost is None or cost <= 0 or qty <= 0:
            p['cost'] = None
            p['sources'].add('Missing cost' if cost is None else 'Review cost or quantity')
        else:
            if p['cost'] is not None:
                p['cost'] += cost*qty
            p['sources'].add('Legacy estimate' if snap is None else
                             'Approved at checkout' if approval else 'Catalogue at checkout')
    issues = sorted(key for key, bal in balances.items() if bal or key not in seen)
    bad = set(issues)
    rows = []
    for p in by_product.values():
        mismatch = bool(p.pop('orders') & bad)
        if mismatch:
            p['sources'].add('Check order totals')
        profit = None if mismatch or p['cost'] is None else p['net']-p['cost']
        margin = profit*100/p['net'] if profit is not None and p['net'] > 0 else None
        p.update(profit=profit,margin=margin,basis=' + '.join(sorted(p.pop('sources'))))
        rows.append(p)
    rows.sort(key=lambda p:(p['profit'] is None,-(p['profit'] or 0),p['id']))
    known = sum(p['profit'] is not None for p in rows)
    total = sum(p['profit'] for p in rows) if rows and known==len(rows) and not issues else None
    return dict(products=rows,known=known,issues=issues), total


def export_rows(data):
    yield ('Product coverage','With profit estimate',f"{data['known']} of {len(data['products'])}")
    for key in data['issues']:
        yield ('Review order',f'Order #{key}','Check net sales')
    for row in data['products']:
        section = f"Product #{row['id']}"
        yield (section, row['name'], row['basis'])
        yield (section, 'Units', str(row['units']))
        for label,key in [('Net sales','net'),('Cost','cost'),('Est. profit','profit'),('Margin','margin')]:
            value = row[key]
            yield (section,label,'N/A' if value is None else f'{value:.2f}'+('%' if key=='margin' else ''))
