# QuickKart — Django e-commerce project

QuickKart is an original educational shopping website. All catalogue prices,
inventory and ratings are demo data. No real deliveries or medical sales occur.

## Start on Windows
Python 3.14.6 and Django 6.1.3 were used for testing. Open this folder in VS Code.
If Django is not installed, open the terminal and run:
    python -m pip install -r requirements.txt

Double-click START.bat. It applies migrations, seeds the sample catalogue and
starts the development server. Leave that terminal open and visit:
    http://127.0.0.1:8001/
Stop the server with Ctrl+C. Restart with START.bat whenever needed.

Alternatively in the VS Code terminal:
    python manage.py migrate
    python manage.py seed_demo
    python manage.py runserver 127.0.0.1:8001

## Administrator
Double-click CREATE_ADMIN.bat or run:
    python manage.py createsuperuser
Choose your own username, email (optional) and password.
Staff dashboard: http://127.0.0.1:8001/staff/
Django administration: http://127.0.0.1:8001/admin/
Manage products, uploaded photos, categories, banner slides, prices/offers,
inventory, customer records and order fulfilment. No default admin credentials.

## Customer features
Search, category/price sorting, discounted and stock filters; product image galleries;
registration/login, wishlist, cart, instant Buy Now, saved address management,
COD checkout, order history and tracking. Order line-item prices are saved at
checkout. Demo seed does not reset stock or orders. The tracking steps reflect
staff-updated statuses, not a live courier API.

## Online payments — optional Razorpay integration
COD works without any credentials. Online checkout is disabled by default.
To use your own Razorpay test account, set environment variables in the same
PowerShell terminal and run the server:
    $env:RAZORPAY_KEY_ID = "rzp_test_YOUR_KEY"
    $env:RAZORPAY_KEY_SECRET = "YOUR_TEST_SECRET"
    python manage.py runserver 127.0.0.1:8001
Never commit keys or share them. This project creates provider Orders, checks
the signature on the server, and checks captured status, order id, exact amount
and INR currency before placing an online order. It reserves inventory on
pending checkout and does not claim fake success. The customer may request
reconciliation from order details. PAYMENT NETWORK CALLS HAVE BEEN MOCKED IN
AUTOMATED TESTS; no provider account or real payment has been tested.
Production use needs verified provider configuration, webhook/reconciliation,
reservation expiry, refunds, cancellation/restocking policies, security review,
HTTPS and operational monitoring. Do not enable live payments before that work.

Razorpay documentation: https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps/

## Database and deployment
SQLite is used locally. For optional PostgreSQL, install
requirements-production.txt and set DB_ENGINE=postgres, DB_NAME, DB_USER,
DB_PASSWORD, DB_HOST and DB_PORT. PostgreSQL has not been tested in this build.
For deployment set DJANGO_DEBUG=0, DJANGO_SECRET_KEY and DJANGO_ALLOWED_HOSTS,
configure HTTPS and static/media hosting, run migrate and collectstatic.
Django runserver is for local development, not public hosting.

## Source structure
quickkart/    settings and root URLs
store/        models, views, forms, admin, gateway, tests and migrations
store/templates/store/  HTML pages
store/static/store/     Bootstrap 5.3.3, custom CSS and JavaScript
media/catalogue/        locally downloaded demo product images
store/management/commands/seed_demo.py  demo data
store/management/commands/catalogue_images.json  image source URLs

## Assets
Photos were downloaded from the publicly accessible DummyJSON product demo
catalogue (https://dummyjson.com/docs/products). Source URLs are retained in the
image manifest. Use for educational prototyping; confirm image/brand rights
before commercial reuse. Bootstrap 5.3.3 is distributed under the MIT license:
https://github.com/twbs/bootstrap/blob/v5.3.3/LICENSE

## Tests
    python manage.py check
    python manage.py test store -v 2
