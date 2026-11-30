# E-Shop

A full-stack e-commerce project with a React storefront and a Django REST API.
It includes code for product browsing, account registration and JWT login,
shopping carts, and order creation.

> **Project status:** This is a work in progress, not production-ready. The
> application has integration issues listed below. The setup commands describe
> the development environment; some flows are not yet functional.

## Technology

- **Frontend:** React, React Router, Vite, Tailwind CSS
- **Backend:** Django, Django REST Framework, Simple JWT
- **Database:** PostgreSQL

## Features

- Browse products and view product details; list categories through the API.
- Register an account and log in using JWT authentication.
- Add products to a cart, change quantities, and remove items when signed in.
- Use a checkout form and an order API; order creation is currently broken (see
  [Known issues](#known-issues)).
- Manage categories, products, users, and orders through Django admin.

## User stories

These describe the intended user experience; see [Known issues](#known-issues)
for limitations.

- As a shopper, I want to browse products and view their details before buying.
- As a customer, I want to create an account and sign in to use my cart.
- As a customer, I want to add, update, and remove cart items before checkout.
- As a customer, I want to submit my delivery details and place an order.
- As a store administrator, I want to manage categories and products in admin.

## Project structure

```text
backend/
  backend/       Django settings and URL configuration
  store/         Models, serializers, and API views
frontend/
  src/           React pages, components, and cart context
  components/    Additional frontend components
```

## Local setup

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

### Frontend

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Vite prints the local URL when it starts. By default, its development server
proxies `/api/` requests to Django at `http://127.0.0.1:8000`. To use a
different backend, set `VITE_DJANGO_BASE_URL` in `frontend/.env` to its origin
without `/api` (for example `http://127.0.0.1:8000`) and configure Django CORS
for the Vite origin. When unset, requests use the same origin as the storefront.

Other frontend commands:

```sh
npm run build
npm run lint
npm run preview
```

## API routes

All routes below are prefixed with `/api/`. Cart and order routes require an
`Authorization: Bearer <access-token>` header.

| Method | Route | Purpose |
| --- | --- | --- |
| POST | `register/` | Register a user |
| POST | `token/` | Obtain JWT access and refresh tokens |
| POST | `token/refresh/` | Refresh an access token |
| GET | `products/` | List products |
| GET | `products/<id>/` | Retrieve a product |
| GET | `categories/` | List categories |
| GET | `cart/` | Retrieve the current user's cart |
| POST | `cart/add/` | Add an item |
| POST | `cart/update/` | Change an item's quantity |
| POST | `cart/remove/` | Remove an item |
| POST | `orders/create/` | Create an order from the cart |

These are the defined routes, not a guarantee that every flow currently works.

## Database design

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
| `Order` | Optional user, creation time, and stored total amount. |
| `OrderItem` | Belongs to an order and product; stores quantity and price. |

Foreign-key relationships use cascading deletion. The schema does not enforce
one cart per user or one item per product in a cart. Product images are stored
under the configured media directory, not in the database itself.

## Testing

With the backend environment activated and PostgreSQL configured, run:

```sh
cd backend
python manage.py check
python manage.py test store
```

Django's test runner uses a separate test database; the PostgreSQL user needs
permission to create it. The existing tests cover storefront routes and
registration, including password hashing and mismatched passwords; they do not
cover the complete shopping and checkout flow.

For frontend checks:

```sh
cd frontend
npm run lint
npm run build
```

For a manual smoke test, add a category and product in admin, check the
storefront, register and log in, then try the cart. Checkout cannot currently
complete an order.

## Known issues

- Ensure generated store migrations are included in version control before
  deploying; a fresh checkout may otherwise need them generated locally.
- CORS is misconfigured: `CORS_ALLOW_ALL_ORIGINS` is a nonempty list rather
  than a boolean, which currently allows all origins. Configure an explicit
  allowlist before using a separate frontend origin in production.
- Order creation references `request.usernt`, so the current checkout API
  fails. Payment options in the UI are not a payment integration.
- Cart update and removal endpoints do not restrict items to the requesting
  user's cart. Do not expose this application to untrusted users.
- The Vite proxy covers `/api/` only, not uploaded `/media/` images.

## Deployment and secrets

The current Django settings use a hardcoded development secret and `DEBUG=True`.
Production deployment, including Heroku, requires secure settings, a production
database, static and media hosting, and resolution of the issues above.

For the Heroku classic buildpacks, configure `heroku/nodejs` **before**
`heroku/python`. The Node buildpack runs the root `heroku-postbuild` script to
build the storefront; the Python buildpack then runs Django `collectstatic`.
Make sure `DISABLE_COLLECTSTATIC` is not set. WhiteNoise serves the collected
assets, and Django serves the storefront at `/` and its client-side routes.
The deployment must also configure the existing backend database variables.

A deployment workflow, after addressing the production issues above:

1. Provision a PostgreSQL database and configure `DB_NAME`, `DB_USER`,
   `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` in the hosting provider. The current
   settings do not read `DATABASE_URL` automatically.
2. Ensure the store migrations are generated and included in the deployed
   source. Configure the Node and Python buildpacks in the order above, then
   deploy the source.
3. Run `python backend/manage.py migrate` in a one-off application process
   (for example, `heroku run python backend/manage.py migrate -a <app-name>`).
   Create an admin account in a separate one-off process if needed.
4. Verify the storefront, API, admin login, and media hosting. The `Procfile`
   starts Gunicorn for the web process.

Keep local `.env` files out of Git and deployment builds. Configure production
environment variables through the hosting provider instead. Vite variables
prefixed with `VITE_` are included in browser code and must not contain secrets.
Removing an environment file from Git tracking does not remove it from existing
Git history. Rotate any credentials that have been committed.
