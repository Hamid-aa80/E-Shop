# E-Shop

![E-Shop Implemented - Screenshot](Readme-img/apple-responsive-devices-mockup.png)

A full-stack e-commerce project with a React storefront and a Django REST API.
It includes code for product browsing, account registration and JWT login,
shopping carts, and order creation.

## Live links

- **Live application:** [https://e-shop-94afb17ebb6e.herokuapp.com/](https://e-shop-94afb17ebb6e.herokuapp.com/)
- **Repository:** [github.com/Hamid-aa80/E-Shop](https://github.com/Hamid-aa80/E-Shop)
- **Local admin:** [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/)
  (available only while the local backend is running)
- **Heroku app admin:** [https://e-shop-94afb17ebb6e.herokuapp.com/admin/login/?next=/admin/store/product/](https://e-shop-94afb17ebb6e.herokuapp.com/admin/login/?next=/admin/store/product/)


## Project purpose

E-Shop is a work-in-progress e-commerce application designed to demonstrate
an end-to-end online shopping experience. Customers can browse products,
create an account, manage a cart, and place orders using cash on delivery or
Stripe Checkout.

The project also gives store administrators a Django admin interface for
managing the product catalogue and orders. It provides a practical foundation
for learning and developing a full-stack application with React and Django;
it is not yet ready for production use.

## Target audience

- Shoppers who want to browse products and manage a shopping cart.
- Store administrators who need to maintain a product catalogue.
- Developers learning from or contributing to the application.

## User goals

- Find products and inspect their details.
- Create an account and sign in.
- Manage cart quantities and submit an order when checkout is functional.

## Business and site owner goals

- Present a product catalogue online.
- Maintain categories and products through an administrative interface.
- Provide the foundation for a customer order workflow.

## Technologies used

- **Frontend:** React, React Router, Vite, Tailwind CSS
- **Backend:** Django, Django REST Framework, Simple JWT
- **Database:** PostgreSQL
- **Database configuration:** dj-database-url and psycopg
- **Runtime and deployment:** Python, Node.js, Gunicorn, WhiteNoise, and Heroku
  classic buildpacks
- **Quality tools:** Django's test runner and Oxlint

## Core features (brand experience)

The storefront presents the E-Shop name and home page's Product List heading
in a shared navigation bar, with a product grid, product detail pages, and
prominent cart and sign-in controls.
Responsive layouts use Tailwind utility classes.

## Features (application)

- Browse products and view product details; list categories through the API.
- Register an account and log in using JWT authentication.
- Add products to a cart, change quantities, and remove items when signed in.
- Contact the store through the footer's Instagram, telephone, and email links.
- Return to the top of a page using the scroll-to-top button.
- Place orders with delivery details and pay by cash on delivery or hosted Stripe
  Checkout; view order activity and cancel an order within 24 hours.
- Manage categories, products, users, and orders through Django admin.

## Future features

Possible improvements, not currently implemented or guaranteed:

- Add provider webhooks for PayPal payment reconciliation.
- Add product search and filtering.
- Improve cart validation and error handling.
- Add automated frontend and end-to-end tests.

## UX design and wireframes

The current navigation follows this intended journey:

```text
Product list -> Product details -> Cart -> Checkout -> Order activity
                    |               |
                    +-> Login / signup
```

## Implemented application screenshots

![E-Shop Implemented - Screenshot](Readme-img/screenshot-1444-1797001122609.png)


## Color scheme

The page background is `#A50B5E`, and the navigation bar, footer, and product
cards use Aqua Splash (`#85CED1`) with dark text. Other content cards are white,
with blue action buttons and red for some destructive actions and error messages.
See the frontend components for the specific utility classes.

![Page background color #A50B5E](Readme-img/%23a50b5e%20Color%20Hex%20.png)

![Aqua Splash color #85CED1](Readme-img/%2385ced1%20Color%20Hex.png)

## Project structure

```text
backend/
  backend/       Django settings and URL configuration
  store/         Models, serializers, and API views
frontend/
  src/           React pages, components, and cart context
  components/    Additional frontend components
```

## Installation and usage

### Prerequisites

- Python with `venv` and `pip`
- Node.js 24 and npm
- A running PostgreSQL instance and a database for the project

### Backend

From the repository root, create a virtual environment and install the pinned
dependencies:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create `backend/.env` with your own PostgreSQL settings:

```dotenv
DB_NAME=eshop
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=localhost
DB_PORT=5432
DEBUG=true
```

`DEBUG=true` enables local debugging and localhost access. Debugging defaults to
off; only `true` and `false` are accepted (case-insensitively). Invalid values
prevent Django from starting.

Generate a unique local Django secret and append it to that file:

```sh
python -c "from django.core.management.utils import get_random_secret_key; print('SECRET_KEY=' + get_random_secret_key())" >> backend/.env
```

The backend reads this file locally; existing environment variables take
precedence. Apply the migrations and start the server. If store migrations are
missing, run `python manage.py makemigrations store` from the `backend`
directory before `migrate`:

```sh
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The development API is served at `http://127.0.0.1:8000/api/` and Django
admin at [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/). Once
the server is running, sign in with a superuser account, create a category,
and then add products to it. Product images are optional.

### Adding products

1. Sign in to the local or Heroku Django admin with a superuser account.
2. Under **Categories**, add a category with a unique name and slug.
3. Under **Products**, choose the category and enter the product name and
   price. Description and image are optional. Save the product.
4. Open the storefront or the corresponding `/api/products/` endpoint to
   confirm the product appears. The product API currently only supports
   reading products; product creation is through Django admin.

The local database and the Heroku database are separate. Products, accounts,
and uploaded images created locally are not automatically copied to Heroku.
The Heroku database needs its own superuser; see
[Heroku deployment](#heroku-deployment).

### Frontend

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Vite prints the local URL when it starts. By default, its development server
proxies `/api/` and `/media/` requests to Django at `http://127.0.0.1:8000`. To use a
different backend, set `VITE_DJANGO_BASE_URL` in `frontend/.env` to its origin
without `/api` (for example `http://127.0.0.1:8000`) and add the Vite origin
to `CORS_ALLOWED_ORIGINS` in `backend/.env`, for example
`CORS_ALLOWED_ORIGINS=http://localhost:5173`. When unset, frontend requests use
the same origin as the storefront and the Vite proxy needs no CORS allowlist.

Other frontend commands:

```sh
npm run build
npm run lint
npm run preview
```

### Checkout and payments

At checkout, customers enter their delivery details and choose cash on delivery,
Stripe Checkout, or PayPal. Cash orders are payable on delivery. Stripe and
PayPal redirect the customer to their hosted checkout pages; Stripe payment
options are managed in the Stripe Dashboard. The server captures PayPal payment
after the customer approves and returns to the storefront.

Stripe credentials are server-side environment variables:
`STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET`. PayPal checkout, capture, and
refund paths use `PAYPAL_CLIENT_ID` and `PAYPAL_CLIENT_SECRET`;
`PAYPAL_API_BASE_URL` is optional and defaults to PayPal's sandbox API. For
production PayPal API calls, configure the live endpoint
`https://api-m.paypal.com` and live credentials. Only the official PayPal
sandbox and live HTTPS API endpoints are accepted.
Set these in local `backend/.env` or the hosting provider's config vars, never
in frontend `VITE_` variables or committed files. `.env.example` contains only
empty placeholders and the sandbox endpoint.

The server calculates the order total from the cart. It creates a pending Stripe
online order and clears the cart after successfully creating its provider
checkout; if session creation fails, the cart is retained. A cancelled or failed
payment leaves the order unpaid in order history. Signed webhooks update Stripe
payments to paid or failed, including delayed payments. Customers can request
cancellation within 24 hours; payment processing or refund errors can prevent
cancellation.

For local Stripe sandbox testing:

1. Configure a restricted sandbox `STRIPE_SECRET_KEY` in `backend/.env`.
2. Run the Django server, then start the Stripe CLI listener in another terminal:

   ```sh
   stripe listen --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed --forward-to http://127.0.0.1:8000/api/payments/stripe/webhook/
   ```

3. Store the listener's signing secret as `STRIPE_WEBHOOK_SECRET` in
   `backend/.env` and restart Django. Keep both secrets out of version control.
4. If using the Vite server, set `FRONTEND_URL` in `backend/.env` to its origin
   and restart Django so Stripe returns customers to the storefront.
5. Place a sandbox order and check its payment status in order history. Keep
   the listener running to receive webhook events.

For local PayPal sandbox testing, set `PAYPAL_CLIENT_ID` and
`PAYPAL_CLIENT_SECRET` from a PayPal sandbox REST app in `backend/.env`; leave
`PAYPAL_API_BASE_URL` at its sandbox default. Choose PayPal at checkout, approve
the payment using a PayPal sandbox buyer account, and return to the storefront.
The order should show as paid only after the backend successfully captures the
approved PayPal order.

## API routes

All routes below are prefixed with `/api/`. Cart and order routes require
authentication. The storefront uses HttpOnly cookies; API clients can continue
using an `Authorization: Bearer <access-token>` header.

| Method | Route | Purpose |
| --- | --- | --- |
| POST | `register/` | Register a user |
| POST | `token/` | Obtain JWT access and refresh tokens |
| POST | `token/refresh/` | Refresh an access token |
| POST | `token/blacklist/` | Revoke a bearer client's refresh token |
| GET | `auth/csrf/` | Obtain a CSRF token for browser requests |
| POST | `auth/login/` | Sign in and set browser authentication cookies |
| POST | `auth/refresh/` | Rotate browser authentication cookies |
| POST | `auth/logout/` | Revoke the browser refresh token and clear cookies |
| GET | `auth/session/` | Check the current browser session |
| GET | `products/` | List products |
| GET | `products/<id>/` | Retrieve a product |
| GET | `categories/` | List categories |
| GET | `cart/` | Retrieve the current user's cart |
| POST | `cart/add/` | Add an item |
| POST | `cart/update/` | Change a quantity in the authenticated user's cart |
| POST | `cart/remove/` | Remove an item from the authenticated user's cart |
| POST | `orders/create/` | Create a cash-on-delivery or Stripe order from the cart |
| GET | `orders/` | List the authenticated customer's order activity |
| POST | `orders/<id>/cancel/` | Cancel the customer's order within 24 hours |
| GET/POST | `orders/<id>/payment/stripe/confirm/` | Verify a Stripe Checkout payment |
| POST | `orders/<id>/payment/paypal/capture/` | Capture an approved historical PayPal payment |
| GET | `payments/configuration/` | Report which online payment settings are incomplete |
| POST | `payments/stripe/webhook/` | Receive verified Stripe Checkout events |

These are the defined routes, not a guarantee that every flow currently works.

Registration applies Django's configured password validators, including
an eight-character minimum, common and numeric password checks, and similarity
to the username or email. Rejected passwords receive HTTP 400 with a list of
messages under the `password` field; the signup form displays those messages.
The `password` and `password2` fields must also match.

Browser login, refresh, logout and authenticated write requests require the
CSRF cookie and the token returned by `auth/csrf/` in the `X-CSRFToken` header.
The storefront manages this automatically. Access tokens last 15 minutes;
refresh tokens last one day and rotate on use. Logout revokes the current
refresh token; already-issued access tokens remain valid until they expire.
Bearer clients must store tokens securely, replace the refresh token after
each refresh, and submit it to `token/blacklist/` on logout. Existing browser
users and clients holding refresh tokens issued before this change must sign in
again.
Stripe payment confirmation uses POST with CSRF protection for cookie clients;
GET remains available to bearer-token clients.

Login is limited to 10 attempts per minute per IP and 20 per 10 minutes per
username; registration is limited to 5 attempts per hour per IP. Refresh and
blacklist requests share a limit of 30 per minute per IP. Limits are stored in
the database and apply across dynos; rejected requests return HTTP 429 with
`Retry-After`. The IP calculation trusts one Heroku proxy hop. Revisit
`NUM_PROXIES` if the proxy topology changes, and use edge protection as well
for distributed attacks.

For cart changes, use the cart item's `id` from `GET /api/cart/` (not the
product ID). Send JSON with `{"item_id": 1, "quantity": 2}` to `cart/update/`,
or `{"item_id": 1}` to `cart/remove/`. Both operations require authentication
and return 404 for missing items or items owned by another customer. Invalid
IDs or quantities below 1 return HTTP 400 without changing the cart; use the
removal endpoint to remove an item explicitly.

## Database schema and ERD

Django models define the PostgreSQL schema. Each model has a primary key; the
main entities and relationships are:

| Entity | Important fields and relationships |
| --- | --- |
| `User` | Django's built-in user, including username, email, and password hash. |
| `UserProfile` | One-to-one with a user; optional phone number and address. |
| `Category` | Unique name and slug. |
| `Product` | Belongs to a category; name, optional description and image, decimal price, and creation time. |
| `Cart` | Optional user and creation time; its total is calculated from its items. |
| `CartItem` | Belongs to a cart and product; stores a quantity. Subtotal is product price multiplied by quantity. |
| `Order` | Optional user, delivery details, payment method/status and provider references, order status, creation/cancellation times, and stored total amount. |
| `OrderItem` | Belongs to an order and product; stores quantity and price. |

Foreign-key relationships use cascading deletion. The schema does not enforce
one cart per user or one item per product in a cart. Product images are stored
under the configured media directory, not in the database itself.

```mermaid
erDiagram
    USER ||--o| USER_PROFILE : has
    USER o|--o{ CART : owns }
    USER o|--o{ ORDER : places }
    CATEGORY ||--o{ PRODUCT : contains }
    CART ||--o{ CART_ITEM : contains }
    PRODUCT ||--o{ CART_ITEM : referenced_by }
    ORDER ||--o{ ORDER_ITEM : contains }
    PRODUCT ||--o{ ORDER_ITEM : referenced_by }
```

## Testing

With the backend environment activated and PostgreSQL configured, run:

```sh
cd backend
python manage.py check
python manage.py test store
```

Django's test runner uses a separate test database; the PostgreSQL user needs
permission to create it. Tests cover storefront routes, registration, checkout
order creation, cart ownership checks, mocked provider checkout/confirmation,
customer-scoped order history, and the 24-hour cancellation and refund paths.
Payment tests also cover provider failures preserving the cart, PayPal order
creation using the server-calculated total, capture amount and currency checks,
and signed Stripe webhook handling for delayed payment outcomes.

On December 12, 2026, `python manage.py test store.tests.OrderWorkflowTests`
passed all 22 tests. These cover Stripe Checkout request creation and signed
webhook payment transitions, plus PayPal checkout and capture flows with
provider calls mocked. This is automated integration-flow evidence, not a live
payment: the tests do not contact Stripe or PayPal or move funds. Follow the
sandbox steps above for real provider testing before configuring live
credentials.

Database configuration tests also cover `DATABASE_URL` precedence, rejection
of an empty URL, and the individual `DB_*` settings fallback.

For frontend checks:

```sh
cd frontend
npm run lint
npm run build
```

For a manual smoke test, add a category and product in admin, check the
storefront, register and log in, then place an order. Confirm that it appears
under **Your orders**, can be cancelled during the first 24 hours, and is
customer-scoped. Test Stripe Checkout and webhook delivery using a Stripe sandbox
before configuring live credentials.

Provider tests mock external APIs; they do not establish that live provider
accounts, webhooks, or credentials are configured correctly.

## Development cycle (documented with commit evidence)

The following commits illustrate the development history. Their generic commit
messages limit how much intent can be inferred from them; the linked diffs show
the actual changes.

| Commit | Evidence |
| --- | --- |
| [6d500bb](https://github.com/Hamid-aa80/E-Shop/commit/6d500bb) | Initial tracked Django and frontend project files. |
| [3caa3c8](https://github.com/Hamid-aa80/E-Shop/commit/3caa3c8) | Updated serializers and tests; added deployment files and requirements. |
| [4cca012](https://github.com/Hamid-aa80/E-Shop/commit/4cca012) | Updated frontend integration, backend configuration, and tests. |
| [66f54df](https://github.com/Hamid-aa80/E-Shop/commit/66f54df) | Added the initial store migration, Vite API proxy, and documentation updates. |
| [9ce26ba](https://github.com/Hamid-aa80/E-Shop/commit/9ce26ba) | Added Heroku `DATABASE_URL` support and database configuration tests. |
| [9a495bb](https://github.com/Hamid-aa80/E-Shop/commit/9a495bb) | Added Stripe Checkout alongside cash on delivery, webhook reconciliation, and payment failure tracking. |

## Known issues

- Ensure generated store migrations are included in version control before
  deploying; a fresh checkout may otherwise need them generated locally.
- Configure payment provider credentials before accepting online payments.
- Heroku's dyno filesystem is ephemeral and not shared across dynos. Uploaded
  product images need persistent media storage and appropriate serving
  configuration; adding files to a dyno is not a permanent solution.

The Vite proxy now covers both `/api/` and uploaded `/media/` images during
local development.

## Heroku deployment

### Current production deployment

The API security hardening was deployed to `e-shop` on December 12, 2026
(release 141, commit `68765c2`). Migration
`store.0005_authenticationattempt` was applied successfully. Existing users
must sign in again because refresh tokens issued before the authentication
change are no longer accepted.

`ALLOWED_HOSTS` permits only `e-shop-94afb17ebb6e.herokuapp.com` in production.
Localhost addresses are also permitted when `DEBUG=true`. If the deployment
hostname changes, update `ALLOWED_HOSTS` before deploying to the new host.
Check the app's registered hostnames with `heroku domains -a e-shop`.

Production deployment, including Heroku, requires secure settings, a production
database, static and media hosting, and resolution of the issues above. Payment
credentials must be configured on the server, never in `VITE_` variables or
committed files: set `STRIPE_SECRET_KEY` to a restricted key with the permissions
needed for Checkout and refunds, and `STRIPE_WEBHOOK_SECRET` to the webhook
signing secret. Use the platform's secrets store, or server environment
variables if no secrets store is available. Both are required for new Stripe
orders. Use separate Stripe sandbox and production credentials.

Set `SECRET_KEY` to a unique, securely generated value in Heroku Config Vars
before deploying. Django refuses to start if it is missing or empty. Rotating
the key invalidates existing sessions, JWTs, password reset links, and other
signed data. Do not retain the previously exposed key as a fallback.
Leave `DEBUG` unset or set it to `false` in Heroku; never enable it in
production. After deploying, check the effective Django setting without
displaying secrets:

```sh
heroku run --no-tty -a e-shop -- python backend/manage.py shell -c "from django.conf import settings; print('DEBUG:', settings.DEBUG)"
```

The output must show `DEBUG: False`.

Production redirects HTTP to HTTPS, uses secure session and CSRF cookies, and
sends HSTS for one year for this hostname. HSTS is cached by browsers, so verify
HTTPS is working before deployment; it does not include subdomains.

Cross-origin access is disabled by default. If a separate frontend needs the
API, set Heroku's `CORS_ALLOWED_ORIGINS` config var to a comma-separated list
of trusted browser origins, such as `https://shop.example.com`. Include the
scheme and any port, but no path or trailing slash. The same-origin Heroku
storefront does not require this setting. CORS is not a substitute for API
authentication and authorization. Listed origins are also trusted for CSRF
and may send credentialed requests, so include only frontends you control.
Cross-site browser cookies require HTTPS and may be blocked by browser privacy
settings; a same-origin storefront is recommended.

To check the deployed policy, send a preflight request with an untrusted
origin:

```sh
curl -i -X OPTIONS https://e-shop-94afb17ebb6e.herokuapp.com/api/cart/ \
  -H 'Origin: https://untrusted.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

The response must not include `Access-Control-Allow-Origin`. To check a
configured frontend, replace the example origin with its exact origin; the
response should include `Access-Control-Allow-Origin` with that value.

Configure the Stripe webhook endpoint `/api/payments/stripe/webhook/` to receive
`checkout.session.completed`, `checkout.session.async_payment_succeeded`, and
`checkout.session.async_payment_failed`. Paid orders are reconciled by the
verified webhook even if the customer never returns to the site. Configure
`FRONTEND_URL` to the storefront origin when it differs from Django (for example
the Vite development server); otherwise it defaults to the server's own origin.
Payments are charged in GBP (override with `PAYMENT_CURRENCY`). Historical
PayPal orders retain their existing reconciliation and refund paths.
Do not fulfill a Stripe order unless its payment status is `paid`.

Product images: Heroku's filesystem is ephemeral, so set `CLOUDINARY_URL`
(`cloudinary://<api_key>:<api_secret>@<cloud_name>`, from the Cloudinary
dashboard) as a config var. Uploads then go to Cloudinary; without it, images
are stored locally in `backend/media/`. Re-upload any product images created
before enabling Cloudinary.

For the Heroku classic buildpacks, configure `heroku/nodejs` **before**
`heroku/python`. The Node buildpack runs the root `heroku-postbuild` script to
build the storefront; the Python buildpack then runs Django `collectstatic`.
Make sure `DISABLE_COLLECTSTATIC` is not set. WhiteNoise serves the collected
assets, and Django serves the storefront at `/` and its client-side routes.
The deployment must also configure the existing backend database variables.

A deployment workflow, after addressing the production issues above:

1. Provision and attach a PostgreSQL database. The application uses
   `DATABASE_URL` when present (as set by Heroku Postgres); otherwise configure
   `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`. An empty
   `DATABASE_URL` is an error. Verify that a database is attached before
   deploying; the application cannot use your local PostgreSQL server on Heroku.
2. Ensure the store migrations are generated and included in the deployed
   source. Configure the Node and Python buildpacks in the order above, then
   deploy the source. The release phase applies store and JWT blacklist
   migrations before the new web release starts.
3. Run `python backend/manage.py migrate` in a one-off application process
   (for example, `heroku run python backend/manage.py migrate -a <app-name>`).
   Create an admin account in a separate one-off process if needed.
4. Verify the storefront, API, admin login, and media hosting. The `Procfile`
   starts Gunicorn for the web process.

### Heroku commands

After installing the Heroku CLI and logging in, verify the database attachment
and apply migrations:

```sh
heroku addons -a e-shop
heroku pg:info -a e-shop
heroku run python backend/manage.py migrate -a e-shop
```

If the Heroku database has no admin account, create one interactively:

```sh
heroku run python backend/manage.py createsuperuser -a e-shop
```

To publish changes from the local `main` branch, review and commit only the
intended files, then push to GitHub and Heroku:

```sh
git status
# Stage the files you changed, for example:
git add README.md backend/backend/settings.py
git commit -m "Describe your changes"
git push origin main

# Configure the Heroku remote if it is not already present:
heroku git:remote -a e-shop
git push heroku main
```

After pushing, check the release and application:

```sh
heroku releases -a e-shop
curl -I https://e-shop-94afb17ebb6e.herokuapp.com/
```

The GitHub and Heroku pushes are separate: deploying to Heroku does not update
GitHub. Keep both in sync so a later GitHub deployment cannot restore older
code. If Heroku automatically deploys the GitHub `main` branch, the GitHub push
triggers a deployment; a separate Heroku push may trigger another build.
If a push is rejected because the remote has newer commits, reconcile those
changes before retrying instead of forcing the push. Never stage `.env` files.

Run the migration command above after deploying changes that include
migrations. A newly provisioned database starts empty; add categories and
products through the Heroku admin or arrange a separate data migration.
Heroku Postgres plans can incur charges; confirm the current price before
provisioning.

Keep local `.env` files out of Git and deployment builds. Configure production
environment variables through the hosting provider instead. Vite variables
prefixed with `VITE_` are included in browser code and must not contain secrets.
Removing an environment file from Git tracking does not remove it from existing
Git history. Rotate any credentials that have been committed.

## Troubleshooting

- **Product API returns HTTP 500:** Check `heroku logs --tail -a e-shop`, confirm
  the intended revision is deployed, the PostgreSQL add-on is attached, and
  migrations have run. Do not share logs or configuration output containing
  credentials.
- **The storefront has no products:** Check `/api/products/` on the same host.
  An empty list means that database has no products; add them in that
  environment's admin.
- **Local frontend cannot reach the API:** Start Django and Vite, check the
  backend URL or Vite proxy configuration, and restart Vite after changing
  its environment variables.
- **`git add .` fails on a nested repository:** A separate Git repository
  inside the project may not have a commit checked out. Stage the intended
  files explicitly rather than adding that directory. Do not delete the
  nested repository without checking whether it contains needed work.

## Code separation and external-source attribution

The `backend/` directory contains the Django API, models, and administration;
`frontend/` contains the React UI, routing, and cart state. The API separates
the two, although Django can also serve the built storefront. The frontend
retains a Vite template README and template assets. The product detail page
loads a shopping-cart icon from [Icons8](https://icons8.com/).

Check licenses and attribution requirements before distributing third-party
assets. The repository does not currently document the origin of every image
or external code contribution; add source-specific acknowledgements when known.

## Credits

- [Django](https://www.djangoproject.com/) and
  [Django REST Framework](https://www.django-rest-framework.org/)
- [React](https://react.dev/), [React Router](https://reactrouter.com/),
  [Vite](https://vite.dev/), and [Tailwind CSS](https://tailwindcss.com/)
- [Simple JWT](https://django-rest-framework-simplejwt.readthedocs.io/),
  [PostgreSQL](https://www.postgresql.org/), and
  [Icons8](https://icons8.com/)

## Disclaimer

This project is under development and is not production-ready. Stripe
payments use hosted checkout and require valid server-side credentials;
test with provider sandboxes before enabling live charges. The known security
and deployment issues must be resolved before use with real customers or
sensitive data.

## Author

Built by Hamidreza