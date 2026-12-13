# BoltBike

BoltBike is a peer-to-peer bike rental and tracking system. Owners list bikes and approve bookings. Renters find bikes on a map, pay through Razorpay, and choose whether to share their phone’s location during a ride.

[Local setup](#local-setup) · [First rental](#first-rental) · [GPS tracking](#gps-tracking) · [QR booking](#qr-booking) · [Testing](#testing) · [Screenshots](#screenshots)
## Features
| Area | What you can do |
| --- | --- |
| Discovery | Search and filter listings, save favorites, read reviews, and find bikes within 5, 10, or 25 km. |
| Listings | Manage photos, specifications, rates, pickup locations, availability, refundable deposits, and maintenance tickets. |
| Bookings | Accept requests, arrange early pickup, verify pickup and return codes, and filter paginated booking history. |
| Rental management | View the countdown, extend a rental, calculate overtime, and upload before-and-after photos. |
| Payments | Pay through Razorpay, review deposit deductions and cancellation refunds, and download PDF invoices. |
| Communication | Chat with the other party, see unread messages and notifications, and request SOS assistance. |
| Tracking | Share live GPS, record a private ride route, and receive geofence alerts. |
| Accounts | Sign in with email or Google, change or reset a password, and submit verification documents. |
| Administration | Review listings, manage roles, and handle maintenance and verification requests. |

Live battery and fuel telemetry and a dedicated dispute resolution workflow are pending.

## Local setup

Use Python 3.11, Node.js 22 with npm, and a running PostgreSQL server. The commands below use a macOS or Linux shell and start from the repository root.

### 1. Set up Django

Create a database using a PostgreSQL role with database creation privileges. Replace `postgres` with your local role if needed. Skip the first command if the database already exists.

```bash
createdb -h localhost -U postgres ebike_rent
cd backend
python3.11 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Create `backend/.env` with the generated key and your database credentials. Keep this file private. If it already exists, retain its secret key.

```dotenv
DJANGO_SECRET_KEY='replace-with-the-generated-key'
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=ebike_rent
DB_USER=postgres
DB_PASSWORD=replace-with-your-local-password
DB_HOST=localhost
DB_PORT=5432
FRONTEND_URL=http://localhost:3000
CORS_ALLOWED_ORIGINS=http://localhost:3000
DESIGNATED_SUPERADMIN_EMAIL=admin@example.com
```

Apply the migrations, create a superuser for listing approval, and start the API. Use your own administrator email in the environment file and at the prompt.

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 8001
```

### 2. Start React

Open a second terminal at the repository root.

```bash
cd frontend
npm ci
npm run dev
```

Open [BoltBike](http://localhost:3000), [Swagger UI](http://localhost:8001/swagger/), or [ReDoc](http://localhost:8001/redoc/). The frontend defaults to the API at `http://localhost:8001/api/v1/`.

### 3. Configure integrations

Restart the affected server after changing its environment. Only put public values in `VITE_*` variables because Vite includes them in the client bundle.

| Integration | File | Configuration |
| --- | --- | --- |
| Razorpay checkout | `backend/.env` | Set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` to a matching test key pair before trying payments or refunds. |
| Google sign-in | Both | Set `GOOGLE_CLIENT_ID` in `backend/.env` and the same value in `VITE_GOOGLE_CLIENT_ID` in `frontend/.env.local`. Register the frontend origin with Google. |
| Email | `backend/.env` | Without SMTP credentials, development emails appear in the Django terminal. For delivery, configure `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, and `EMAIL_HOST_PASSWORD`. |
| API location | `frontend/.env.local` | Set `VITE_API_URL` to the backend origin only, for example `http://localhost:8001`. The client appends `/api/v1`. |
| QR links | `frontend/.env.local` | Set `VITE_PUBLIC_APP_URL` to the frontend origin people can open on their phones. It defaults to the current site. |

## First rental

Use separate browser profiles for the owner and renter. The same **Bookings** page has two tabs, and each tab has different actions.

1. **Owner** — Create a listing at [List Bike](http://localhost:3000/list-bike). Set the pickup coordinates so the bike can appear on the map.
2. **Administrator** — Review and approve the listing in the admin portal. Listing approval makes the bike available for discovery.
3. **Renter** — Open [Explore Bikes](http://localhost:3000/bikes) or the [map](http://localhost:3000/map), select a bike and rental dates, and complete checkout using Razorpay test mode.
4. **Owner** — Go to [Bookings](http://localhost:3000/bookings) → **My Bike Bookings** → **Accept Booking**. A booking marked **Paid** and **Requested** still needs owner approval.
5. **Pickup** — The renter opens **My Rentals** → **Get pickup code**. The owner enters the six-digit code at handover. Codes expire after 10 minutes. For an earlier pickup, the renter chooses **Request early start** and the owner selects **Start rental early**. The price and return deadline stay the same.
6. **Return** — The renter selects **Get return code**. The owner enters it when completing the rental. Review any overtime charges and settle the deposit.

To change an account password, open [Profile Settings](http://localhost:3000/dashboard?tab=profile) → **Change password**.

### Cancellation policy

For new approved bookings, renters receive a full rental refund when cancelling at least 24 hours before pickup and 50% inside that window. Owner cancellations and unapproved requests qualify for a full rental refund. Review the quoted amount before confirming. Security deposits are handled separately.

## GPS tracking

The location source is the renter’s device. A bike’s pickup marker on the discovery map is separate from its live ride location.

- **Renter** — During an active rental, open **Bookings → My Rentals → Live GPS**. Choose **Share live only** or **Share and record ride**, allow location access, and keep the page open. Choose **Stop sharing** to end sharing.
- **Owner** — Open **Bookings → My Bike Bookings → Track ride**. If the map is waiting, check that the renter has started sharing and that the booking is still within its active period. Live points expire from the map after 45 seconds without an update.
- **Ride history** — Only the renter can view or delete a saved route. Live-only sharing leaves no route to replay.

## QR booking

1. Open [My Bikes](http://localhost:3000/my-bikes) → **QR code** on an approved bike and download the image.
2. Open **Explore Bikes → Scan QR** and use the camera or **Upload QR image**.
3. Confirm the bike details, sign in if prompted, and choose dates. Scanning opens the booking page. Payment and owner approval are still required.

For a single-computer demo, upload the downloaded image. On a phone, `localhost` points to the phone itself. Use reachable HTTPS origins for the frontend and API, set the frontend variables above, and update Django’s allowed hosts, frontend URL, and CORS origins. Regenerate QR images after changing the public origin. Camera and GPS access require browser permission and a secure context such as HTTPS or localhost.

## Architecture and API

The React 18 frontend uses TypeScript, Vite, Tailwind CSS, TanStack Query, and Leaflet. Django 5.0 and Django REST Framework expose a PostgreSQL-backed API. Authenticated requests use `Authorization: Bearer <access-token>`. The client polls for updates to bookings, chat, and live locations.

| Module | Responsibilities |
| --- | --- |
| [frontend/src](frontend/src) | Pages, reusable components, API hooks, and QR scanning |
| [backend/users](backend/users) | Authentication, profiles, and permissions |
| [backend/bikes](backend/bikes) | Listings, discovery, and approval |
| [backend/bookings](backend/bookings) | Rental lifecycle, GPS, chat, evidence, and billing |
| [backend/payments](backend/payments) | Razorpay orders, signature verification, deposits, and refunds |

Common routes use the prefix `/api/v1/`. See the [API URL configuration](backend/backend/urls.py) for all modules.

| Method | Relative path | Purpose |
| --- | --- | --- |
| GET | `bikes/`, `bikes/nearby/` | Browse listings or find nearby bikes |
| POST | `bikes/create/`, `bookings/create/` | Create a listing or request a booking |
| GET | `bookings/my-bookings/`, `bookings/bike-bookings/` | View renter or owner bookings with optional `page` and `status` filters |
| PATCH | `bookings/{id}/update-status/` | Update a booking request |
| POST | `bookings/{id}/handover-code/`, `bookings/{id}/start/`, `bookings/{id}/complete/` | Verify pickup and return |
| GET | `bookings/{id}/tracking/`, `bookings/{id}/history/` | Read live points or a saved route with the appropriate permissions |
| POST | `payments/create-order/`, `payments/verify/` | Create and verify a Razorpay payment |

## Testing

From `backend/` with the virtual environment active, run the following checks. Use a development PostgreSQL role that can create a separate test database. The pytest override below runs migrations and avoids reusing an earlier test database.

```bash
python -m pip install -r requirements-test.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pytest -o addopts= --strict-markers --strict-config -q
```

From `frontend/`, run the static checks and production build.

```bash
npm run lint
npx tsc --noEmit -p tsconfig.app.json
npm run build
```

The frontend has no `npm test` script. Use the [first rental](#first-rental) walkthrough for end-to-end checks. Verify camera access, location sharing, test payments, and email delivery separately with the intended devices and services.

## Operations

- `python manage.py update_booking_statuses` reports pickups and returns awaiting verification. It leaves booking statuses unchanged.
- `python manage.py reconcile_refunds` contacts Razorpay to recheck outstanding cancellations and deposits. It can process refunds. Check the configured account and environment before running it.
- Before deployment, set `DJANGO_DEBUG=False`, restrict `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS`, configure HTTPS and persistent media storage, and run `python manage.py check --deploy`.

## Screenshots

<details>
<summary>View the listing, booking, and dashboard screenshots</summary>

### Home Page
![Home Page](screenshots/home.png)

### Bike Details & Booking
![Bike Details](screenshots/bike-details.png)
![Booking Process](screenshots/booking-process.png)

### Dashboard & Management
![My Rentals](screenshots/my-rentals.png)
![Edit Bike](screenshots/edit-bike.png)
![My Favorites](screenshots/my-favorites.png)

### Bookings & Reviews
![Booking Details](screenshots/booking-details.png)
![Accept Booking](screenshots/accept-booking-as-owner.png)
![Reviews and Ratings](screenshots/reviews-and-ratings.png)

</details>

## Contributing

Create a feature branch, include tests for changed behavior, and run the checks above. In your pull request, describe how to verify the change and include screenshots for visible UI updates.
