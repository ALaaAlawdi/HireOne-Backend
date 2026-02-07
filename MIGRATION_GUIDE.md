# Migration Guide for Stripe Integration

## Overview
This guide walks through creating and running Django migrations for the Stripe payment models.

## Step 1: Create Migrations

Run the following command to create migration files for the new Stripe models:

```bash
python manage.py makemigrations
```

Django will detect the new models and create migration files in `authapp/migrations/`:
- `StripeCustomer`
- `StripePlan`
- `StripePaymentIntent`
- `StripeWebhookEvent`

## Step 2: Review Generated Migrations

Check the generated migration files to ensure they look correct:

```bash
ls -la authapp/migrations/000*.py  # View recent migrations
cat authapp/migrations/000X_*.py   # View migration content
```

## Step 3: Apply Migrations

Apply the migrations to your database:

### Development (SQLite/Local)
```bash
python manage.py migrate --settings=authapi.settings.local
```

### Production (PostgreSQL)
```bash
python manage.py migrate --settings=authapi.settings.production
```

## Step 4: Verify Migrations

Verify that migrations were applied successfully:

```bash
python manage.py showmigrations authapp
```

You should see checkmarks (✓) next to the new migrations:
```
[✓] 0001_initial
[✓] 0002_rename_useraccounts_userlinkedinaccountcredentials
...
[✓] XXXX_add_stripe_models
```

## Step 5: Create Superuser (if needed)

```bash
python manage.py createsuperuser --settings=authapi.settings.local
```

## Step 6: Access Django Admin

1. Start the development server:
```bash
python manage.py runserver --settings=authapi.settings.local
```

2. Go to `http://localhost:8000/admin/`

3. You can now manage Stripe models through the admin interface

## Database Schema Created

The migrations will create the following tables:

### authapp_stripecustomer
```sql
CREATE TABLE authapp_stripecustomer (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL,
    stripe_customer_id VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    FOREIGN KEY (user_id) REFERENCES auth_user(id)
);
```

### authapp_stripeplan
```sql
CREATE TABLE authapp_stripeplan (
    id SERIAL PRIMARY KEY,
    plan_id INTEGER UNIQUE NOT NULL,
    stripe_product_id VARCHAR(255) NOT NULL,
    stripe_price_id VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    FOREIGN KEY (plan_id) REFERENCES authapp_plans(id)
);
```

### authapp_stripepaymentintent
```sql
CREATE TABLE authapp_stripepaymentintent (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    user_plan_id INTEGER NULL,
    stripe_payment_intent_id VARCHAR(255) UNIQUE NOT NULL,
    stripe_client_secret VARCHAR(255) NOT NULL,
    amount DECIMAL(10, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    FOREIGN KEY (user_id) REFERENCES auth_user(id),
    FOREIGN KEY (user_plan_id) REFERENCES authapp_userplans(id)
);
```

### authapp_stripewebhookenvent
```sql
CREATE TABLE authapp_stripewebhookenvent (
    id SERIAL PRIMARY KEY,
    stripe_event_id VARCHAR(255) UNIQUE NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSON NOT NULL,
    processed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL
);
```

## Rollback (if needed)

If you need to rollback migrations:

```bash
# Show migration history
python manage.py showmigrations authapp

# Rollback specific migration
python manage.py migrate authapp XXXX  # where XXXX is the migration to rollback to

# Or rollback to zero
python manage.py migrate authapp zero
```

## Troubleshooting

### Migration Conflicts
If you have migration conflicts:
```bash
python manage.py makemigrations --merge
python manage.py migrate
```

### Foreign Key Constraint Error
Ensure the `Plans` table exists before running migrations:
```bash
python manage.py migrate authapp 0001_initial  # Or another migration that creates Plans
```

### Permission Denied
Make sure your database user has CREATE TABLE permissions:
```sql
GRANT ALL PRIVILEGES ON DATABASE hireone_db TO postgres;
```

### Already Exists Error
If table already exists, check your migrations:
```bash
python manage.py showmigrations
python manage.py sqlmigrate authapp XXXX  # View SQL
```

## Testing Migrations

Run tests to ensure everything works:

```bash
python manage.py test authapp --settings=authapi.settings.local
```

Or test specific models:

```bash
python manage.py test authapp.tests.StripeCustomerTest --settings=authapi.settings.local
```

## Production Deployment

1. **Backup database first:**
```bash
pg_dump -U postgres hireone_db > backup_$(date +%s).sql
```

2. **Apply migrations:**
```bash
python manage.py migrate --settings=authapi.settings.production
```

3. **Verify:**
```bash
python manage.py showmigrations --settings=authapi.settings.production
```

4. **Monitor logs:**
```bash
tail -f app.log
```

## Creation Date
Generated: February 7, 2026

## Files Modified
- `authapp/models.py` - Added Stripe models
- `authapi/settings/base.py` - Added Stripe configuration
- `authapp/urls.py` - Added Stripe endpoints
- `requirements.txt` - Added stripe package
