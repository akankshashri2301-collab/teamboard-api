# TeamBoard API

Backend for TeamBoard, a B2B knowledge base API. Companies register, receive an API key and a JWT, and search a curated set of technical Q&A entries. Every search is logged, and the platform admin can view usage statistics.

**Stack:** Django 5.2, Django REST Framework, SimpleJWT, PostgreSQL 16 (Docker)

## Endpoints

| Method | URL | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | Public | Create a company, return its API key and JWT |
| POST | `/api/auth/login/` | Public | Return a fresh JWT, company name and API key |
| POST | `/api/kb/query/` | Any valid JWT | Search the knowledge base and log the query |
| GET | `/api/admin/usage-summary/` | Admin role only | Total queries, active companies, top 5 search terms |

Protected endpoints expect the header `Authorization: Bearer <access token>`. Tokens last one hour.

## Setup

You need Python 3.10 or newer and Docker Desktop.

### 1. Install dependencies

```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

### 2. Create the .env file

Copy `.env.example` to `.env`, then set `SECRET_KEY` and `DB_PASSWORD`. To generate a secret key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

### 3. Start the database

```bash
docker compose up -d
```

If port 5432 is already in use, set `DB_PORT` in `.env` to another port, such as 5433, and run the command again.

To view the tables in PGAdmin, register a server with host `localhost` and the port, database, user and password from `.env`.

### 4. Apply migrations

```bash
python manage.py migrate
```

### 5. Seed the knowledge base

```bash
python manage.py seed_kb
```

This adds 15 entries and is safe to run again.

### 6. Run the server

```bash
python manage.py runserver
```

The API is now at `http://localhost:8000`.

## Creating an admin

Nobody can register as an admin: any `role` in the request body is ignored. Register an account normally, then change its role in the database. In PGAdmin, open the `api_company` table and set `role` to `admin`, or run this in the Query Tool:

```sql
UPDATE api_company SET role = 'admin'
WHERE user_id = (SELECT id FROM auth_user WHERE username = 'teamboard_admin');
```

## Testing

Automated tests (the database must be running):

```bash
python manage.py test
```

Postman:

1. Import `postman/TeamBoard.postman_collection.json`.
2. Send the **Setup** request once. It registers `teamboard_admin`.
3. Promote that account with the SQL above.
4. Run the whole collection. It can be run repeatedly.

### Required scenarios

| # | Scenario | Request in the collection |
|---|---|---|
| 1 | Register a new company | 01 |
| 2 | Register with duplicate username | 02 |
| 3 | Login with valid credentials | 04 |
| 4 | Login with wrong password | 05 |
| 5 | Query KB, no token | 10 |
| 6 | Query KB, keyword with results | 06 |
| 7 | Query KB, no matching results | 07 |
| 8 | Query KB, missing search field | 08 |
| 9 | Usage summary, CLIENT token | 11 |
| 10 | Usage summary, admin token | 14 |
| 11 | QueryLog row created | PGAdmin check below |

For scenario 11, run this in the PGAdmin Query Tool after requests 06 and 07. Django names the table `api_querylog`.

```sql
SELECT id, company_id, search_term, results_count, queried_at
FROM api_querylog
ORDER BY id DESC
LIMIT 2;
```

Expect two rows: `zzz-no-such-topic` with a `results_count` of 0, and `select_related` with a `results_count` above 0.

## Design notes

- **Signal:** `api/signals.py` creates the `Company` and its API key in `post_save` when a `User` is first saved. `instance._state.adding` is read in `pre_save`, because Django has already set it to `False` by the time `post_save` runs.
- **Identity:** the company always comes from `request.user.company`, never from the request body.
- **Logging:** the search and its `QueryLog` row share one `transaction.atomic()` block. Searches with no results are logged too, because billing counts queries made.
- **Search:** the whole search phrase is matched, ignoring case, against the question and the answer.
- **Permissions:** `IsAdminUser` checks `company.role`, not `is_staff` or `is_superuser`. No token gives 401, and a client token gives 403.
