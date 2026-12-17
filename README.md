# Maison Crème

[Live bakery demo](https://maison-creme-omkar.vercel.app/) · [Browse 37 products](https://maison-creme-omkar.vercel.app/#collections)

A Django classroom project that connects a customer storefront to a bakery management dashboard. Customers can search the catalogue, choose pickup or delivery, submit a simulated order and track it after signing back in. Staff can manage orders and deliveries in Django Admin.

**Demo only.** Use fictional details and a unique test password. Payments are simulated. No goods are shipped. Test orders are stored in the demo database.

## What the project covers

- Five product categories, search, price filtering, sorting and a shopping bag
- Customer registration, order history, custom cake requests and feedback
- Server-side pricing, a 10% discount from ₹2,000 and a simulated 5% tax
- Staff permissions, delivery assignments and order status updates
- Dashboard charts for payments, expenses and order status, plus low-stock alerts
- Inventory and recipe records with manual stock management

## Technology

The deployment uses Python 3.13, Django 5.2, PostgreSQL on Neon, and Vercel. The browser interface uses HTML, CSS and JavaScript. The original local development version used MySQL. This repository contains the PostgreSQL deployment edition with fictional seed records.

## Run your own deployment

Use a fresh Neon database and a new Vercel project. Follow [the Windows setup guide](START_HERE.txt). The setup helper creates the unmanaged bakery tables, imports sample records, creates your administrator and configures production secrets. Django migrations alone do not create the bakery tables.

Keep the database URL and Django signing key outside version control. Never commit local environment files, Vercel credentials or database exports.

## Verify the demo

1. Open Collections and search for Lemon Meringue Tart.
2. Register with fictional details and add one tart to the bag.
3. Choose takeaway and cash. At the sample price of ₹215, the demo total is ₹225.75.
4. Sign out, sign in again and check that the order appears in history with payment pending.
5. In your own deployment, use the staff dashboard to verify the same order.

## Source guide

| Path | Purpose |
| --- | --- |
| [bakery/storefront.py](bakery/storefront.py) | Catalogue, account and checkout handling |
| [bakery/models.py](bakery/models.py) | Database models and relationships |
| [bakery/admin.py](bakery/admin.py) | Staff forms and access rules |
| [bakery/templatetags/maison_metrics.py](bakery/templatetags/maison_metrics.py) | Dashboard calculations |
| [provision.py](provision.py) | First-time database setup |
| [licenses](licenses) | Third-party font and JavaScript notices |

Product imagery is AI-generated. Prices and ingredient descriptions are illustrative.
