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
precedence. Generate and apply the missing store migrations, then start the
server:

```sh
cd backend
python manage.py makemigrations store
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The development API is served at `http://127.0.0.1:8000/api/` and Django
admin at `http://127.0.0.1:8000/admin/`.

### Frontend

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Vite prints the local URL when it starts. Set `VITE_DJANGO_BASE_URL` in
`frontend/.env` to the backend origin (for example `http://127.0.0.1:8000`)
when using the Vite development server. Configure Django CORS for that Vite
origin. When unset, requests use the same origin as the storefront.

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

## Known issues

- Store migrations are not included in the repository.
- CORS settings need to be configured correctly for a separate frontend origin.
- Order creation references `request.usernt`, so the current checkout API
  fails. Payment options in the UI are not a payment integration.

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

Keep local `.env` files out of Git and deployment builds. Configure production
environment variables through the hosting provider instead. Vite variables
prefixed with `VITE_` are included in browser code and must not contain secrets.
Removing an environment file from Git tracking does not remove it from existing
Git history. Rotate any credentials that have been committed.
