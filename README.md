# EVENTIFY

**Discover Events. Book Experiences.**

EVENTIFY is a full-stack event ticket booking application built with Django REST Framework and React. Customers can discover upcoming events, register and sign in, book tickets, review their bookings, and cancel eligible bookings. Administrators can manage events and seats and review booking totals.

## Features

- Email-based customer accounts with securely hashed passwords and JWT access/refresh tokens.
- Registration never accepts an administrator role from the client.
- Role-protected administrator dashboard and event management.
- Event catalog with search, category, date-range, and price filters.
- Authenticated ticket reservations with transactional inventory updates and a price snapshot.
- Razorpay online payments in INR, verified by the backend and reconciled with signed webhooks.
- Expiring ticket reservations are released on checkout cancellation/timeout; confirmed online cancellations initiate a refund.
- Owner-only cancellation before an event starts; cancelled seats are restored.
- Admin booking overview and event history, including past events.
- Responsive layouts, loading/error/empty states, form validation, and notifications.
- SQLite configuration for local development and PostgreSQL support through environment variables.

## Technology

| Area | Technologies |
| --- | --- |
| Frontend | React 19, Vite, Tailwind CSS 4, React Router, Axios, Lucide |
| Backend | Python 3.13, Django 5.2, Django REST Framework |
| Authentication | Simple JWT with refresh-token blacklisting on logout |
| Database | SQLite locally; PostgreSQL supported |
| Backend tests | pytest, pytest-django, DRF APIClient |
| Frontend quality checks | Oxlint and Vite production build |

## Architecture

```text
backend/
  config/       Django settings and URL routing
  accounts/     Custom user model, registration, JWT, profile
  events/       Event model, filtering, permissions, event APIs
  bookings/     Booking model, transactional services, booking APIs
frontend/
  src/
    components/ Shared layout, event cards, route guards, states
    context/    Authentication and notification providers
    contexts/   React context definitions
    hooks/      Context hooks
    pages/      Landing, explore, details, auth, bookings, admin
    services/   Axios client and API error formatting
    utils/      Event date and price formatting
prompts/        The original user-provided assessment brief
docs/
  screenshots/ Application screenshots
```

Business rules live in backend service functions rather than being embedded in API views. Event writes are restricted to users with the administrator role. Booking inventory changes and booking records are committed together; the inventory update is conditional so concurrent requests cannot sell more seats than remain. PostgreSQL supports row-level locks; SQLite uses the conditional update and bounded handling of transient database lock contention.

## Database design

- **User** — email (unique, case-insensitive), full name, customer/admin role, password hash, and Django permission fields.
- **Event** — unique event code, name, description, venue, category, date/time, ticket price, available seats, and optional image URL.
- **Booking** — protected references to its user and event, ticket count, unit price and total captured at booking time, payment provider/status, gateway references, reservation expiry, booking timestamp, and pending/confirmed/cancelled status.

Bookings protect their event and customer rows from deletion. Event deletion returns a conflict while bookings exist.

## Requirements

- Python 3.11 or newer (tested here with Python 3.13).
- Node.js 20.19+ or 22.12+ (tested here with Node 24).
- npm.
- PostgreSQL is optional for local development; SQLite is the default.

## Local setup (Windows)

Commands below use Command Prompt. Run backend commands from `backend`.

### Backend

```cmd
cd /d "D:\Event Ticket Booking & Management System\backend"
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
```

Generate a development secret and put the result in `backend\.env` as `DJANGO_SECRET_KEY`:

```cmd
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Then migrate the database and create an administrator account:

```cmd
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The API is available at `http://127.0.0.1:8000/api/`. `createsuperuser` creates an administrator-role user; ordinary registration always creates a customer.

### Frontend

Install dependencies once:

```cmd
cd /d "D:\Event Ticket Booking & Management System\frontend"
npm install
copy .env.example .env
```

This project folder contains an ampersand, which can confuse Windows' npm script runner when running scripts from the long path. Create a short directory junction once, then use it to start Vite:

```cmd
mklink /J D:\eventify "D:\Event Ticket Booking & Management System"
cd /d D:\eventify\frontend
npm run dev
```

Keep the frontend and backend terminals open. The app is at `http://127.0.0.1:5173/`. The frontend API base URL can be changed with `VITE_API_BASE_URL` in `frontend\.env`.

### Razorpay test payments

The app uses Razorpay Checkout for online-only ticket purchases. All event prices are interpreted and displayed as **INR**; existing local event price values are unchanged numerically and should be reviewed as rupee amounts.

1. Create or sign in to a Razorpay account and select **Test Mode**. Copy its test Key ID and Key Secret to `backend\.env` as `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`. Keep both secrets on the backend; never use them in frontend environment variables or commit them.
2. Restart Django after changing `.env`. The frontend loads Razorpay Checkout from `https://checkout.razorpay.com/v1/checkout.js`, so the browser needs internet access.
3. Configure a Razorpay webhook for `payment.authorized`, `payment.captured`, and `order.paid`, using `<your-public-base-url>/api/bookings/payments/webhook/`. Put the exact webhook signing secret from the Razorpay dashboard in `RAZORPAY_WEBHOOK_SECRET`. For local webhook testing, expose the backend with a trusted HTTPS tunnel and use that URL; the browser payment callback also verifies the payment directly with the backend.
4. Test with Razorpay's test-mode payment details. The server creates the order, reserves seats for 15 minutes, verifies the checkout signature and captured payment, and confirms the booking. Closing checkout releases the reservation. Expired reservations are also released when events/bookings are requested; a scheduled run of `python manage.py expire_pending_payments` can clean them up in the background.

Only switch to live mode after completing the gateway's account onboarding and replacing all three Razorpay values with the corresponding **live** Key ID, Key Secret, and webhook secret. Test mode does not charge real money; live mode does. Canceled, late-captured payments are sent for refund; inspect the booking payment status if a refund is still processing.

### Environment configuration

Backend settings are read from `backend\.env`; see [backend/.env.example](./backend/.env.example). SQLite is the default. To use PostgreSQL, set:

```dotenv
DB_ENGINE=django.db.backends.postgresql
DB_NAME=eventify
DB_USER=eventify
DB_PASSWORD=your-local-database-password
DB_HOST=localhost
DB_PORT=5432
```

The project includes `psycopg[binary]`. Create the database and PostgreSQL user separately before running Django migrations. Do not commit `.env` files or real credentials.

## API

All routes are prefixed with `/api/`. Authenticated requests use:

```http
Authorization: Bearer <access-token>
```

### Authentication

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register/` | Public | Create a customer account |
| `POST` | `/api/auth/token/` | Public | Obtain access and refresh tokens with email/password |
| `POST` | `/api/auth/token/refresh/` | Public | Refresh an access token |
| `POST` | `/api/auth/logout/` | Authenticated | Blacklist the supplied refresh token |
| `GET` | `/api/auth/me/` | Authenticated | Get the current profile |

Registration body:

```json
{
  "full_name": "Taylor Morgan",
  "email": "taylor@example.com",
  "password": "a-strong-password",
  "confirm_password": "a-strong-password"
}
```

The registration endpoint does not expose a role field. Login takes `email` and `password`; logout takes `refresh`.

### Events

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/events/` | Public | List upcoming events |
| `GET` | `/api/events/search/` | Public | Search/filter upcoming events |
| `GET` | `/api/events/{id}/` | Public | Get event details |
| `POST` | `/api/events/` | Admin | Create an event |
| `PUT`, `PATCH` | `/api/events/{id}/` | Admin | Update an event |
| `DELETE` | `/api/events/{id}/` | Admin | Delete an event without bookings |
| `POST` | `/api/events/{id}/add-seats/` | Admin | Add seats with `{"seats": 25}` |
| `POST` | `/api/events/{id}/book/` | Authenticated | Create a Razorpay order and reserve tickets |

Search query parameters:

- `search`: event name or venue.
- `category`: one of Concert, Conference, Sports, Theatre, Workshop, Technology, Entertainment.
- `start_date`, `end_date`: inclusive date bounds (`YYYY-MM-DD`).
- `min_price`, `max_price`: inclusive ticket price bounds.

Administrators may request `GET /api/events/?include_past=true` for event management; public event listings remain upcoming-only.

An event body uses `event_code`, `name`, `description`, `venue`, `category`, `date`, `time`, `ticket_price`, `available_seats`, and optional `image_url`.

### Bookings

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/bookings/` | Authenticated | List the current user's bookings; admins can review all bookings |
| `POST` | `/api/bookings/{id}/cancel/` | Owner | Cancel before the event starts and restore seats |
| `POST` | `/api/bookings/payments/verify/` | Booking owner | Verify checkout signature and confirm captured payment |
| `POST` | `/api/bookings/payments/{booking_id}/cancel/` | Booking owner | Release a pending checkout reservation |
| `POST` | `/api/bookings/payments/webhook/` | Razorpay signature | Reconcile authorization, capture, and paid events |

Booking body:

```json
{
  "tickets": 2
}
```

Creating a booking starts a Razorpay order and temporarily reserves the requested seats. The browser sends the checkout result to `/api/bookings/payments/verify/`; the backend validates its signature, captures authorized payments, and confirms tickets only after capture. Signed `payment.authorized`, `payment.captured`, and `order.paid` webhooks reconcile payments if the browser callback is interrupted. Payment attempts expire after 15 minutes. Invalid ticket quantities return `400`; insufficient inventory returns `409`. Cancellation rejects non-owners, already-cancelled bookings, and bookings for events that have started. Refunds that the gateway reports as pending or that fail to start require review in the Razorpay dashboard.

## Tests and verification

Run the backend suite and checks from `backend`:

```cmd
python -m pytest -q
python manage.py check
python manage.py makemigrations --check --dry-run
```

Run frontend checks from `frontend` (or `D:\eventify\frontend`):

```cmd
npm run lint
npm run build
```

**Latest recorded verification:** 39 backend tests passed; Django system checks reported no issues; no model migrations were pending; Oxlint completed cleanly; the Vite production build succeeded. Browser-based full-stack smoke testing also exercised registration, login, booking, cancellation, seat restoration, protected routes, and the admin dashboard. These are observed results, not estimates; rerun the commands above after making changes.

### Test coverage

The backend tests cover registration and password validation, JWT authentication, protected profile access, admin-only event writes, event filtering, booking validation and inventory changes, price snapshots, insufficient seats, past-event restrictions, concurrent booking protection, cancellation ownership/timing/idempotency, seat restoration, and admin booking visibility.

## Screenshots

Captured from the running application with an empty local event catalog:

![EVENTIFY landing page](./docs/screenshots/landing-page.png)

![EVENTIFY sign-in page](./docs/screenshots/sign-in.png)

## Git workflow

The project is initialized as a Git repository. The development phases were committed with descriptive conventional commit messages:

```text
1cb48c7 feat: establish backend and frontend foundations
64a9af5 feat: add email-based JWT authentication
6e6907b feat: add event management APIs
19d67a1 feat: add transactional ticket booking
2e0b561 feat: add booking cancellation and history
a7b50c8 feat: build responsive event booking frontend
```

For future work, add focused tests before the corresponding behavior, run relevant checks, and commit related changes separately. AI-assisted commits in this repository include a Copilot co-author trailer. Do not claim that AI tools were not used.

## AI usage

This assessment was developed with an AI assistant using Copilot SDK in VS Code. It assisted with translating the supplied requirements into phased work, drafting backend models/services/API views and tests, building the React pages and styles, and running/fixing targeted checks. The assistant also helped run a browser-based integration flow.

The implementation was reviewed and validated against the repository's tests and local browser behavior. The developer should still review the code, security assumptions, and assessment requirements before submission. AI assistance does not replace understanding or ownership of the submitted work.

### Prompt history

The original user-provided assessment brief is preserved verbatim in [prompts/assessment-brief.txt](./prompts/assessment-brief.txt). A complete exported transcript of the interactive Copilot session was not supplied as a file, and no transcript has been invented or reconstructed. Add the original export for each assessment session to `prompts/` if the assessment environment provides one.
