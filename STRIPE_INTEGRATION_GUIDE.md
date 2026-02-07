# Stripe Payment Integration Guide

## Overview
This Django application now includes complete Stripe payment integration for processing plan subscriptions. The implementation includes:

- Payment intent creation and management
- Customer and payment tracking
- Webhook handling for real-time payment updates
- Refund support
- Multiple plan management

## Setup Instructions

### 1. Install Dependencies

The `stripe` package has been added to `requirements.txt`. Install it:

```bash
pip install -r requirements.txt
```

Or manually install Stripe:

```bash
pip install stripe==9.11.0
```

### 2. Configure Stripe Keys

Add the following environment variables to your `.env` file:

```env
# Stripe Configuration
STRIPE_API_KEY=sk_test_YOUR_SECRET_KEY_HERE  # From Stripe Dashboard > Developers > API Keys
STRIPE_PUBLISHABLE_KEY=pk_test_YOUR_PUBLISHABLE_KEY_HERE
STRIPE_WEBHOOK_SECRET=whsec_YOUR_WEBHOOK_SECRET_HERE
STRIPE_CURRENCY=USD  # Optional, defaults to USD
```

### 3. Setup Stripe Dashboard

1. Go to [Stripe Dashboard](https://dashboard.stripe.com)
2. Navigate to **Developers** > **API keys**
3. Copy your **Secret Key** and **Publishable Key**
4. Add them to `.env` file

### 4. Setup Webhook Endpoint

1. In Stripe Dashboard, go to **Developers** > **Webhooks**
2. Click **Add endpoint**
3. Enter your webhook URL: `https://yoursite.com/api/webhooks/stripe/`
4. Select these events to listen to:
   - `payment_intent.succeeded`
   - `payment_intent.payment_failed`
   - `payment_intent.canceled`
   - `customer.subscription.created`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
5. Copy the **Signing Secret** and add to `.env` as `STRIPE_WEBHOOK_SECRET`

### 5. Run Migrations

Create migration for new Stripe models:

```bash
python manage.py makemigrations
python manage.py migrate
```

## Database Models

### StripeCustomer
Stores Stripe customer IDs for users
```python
- user: OneToOneField(User)
- stripe_customer_id: CharField (unique)
- created_at, updated_at: DateTimeField
```

### StripePlan
Links Plans to Stripe products and prices
```python
- plan: OneToOneField(Plans)
- stripe_product_id: CharField
- stripe_price_id: CharField
- created_at, updated_at: DateTimeField
```

### StripePaymentIntent
Tracks payment intents for transactions
```python
- user: ForeignKey(User)
- user_plan: ForeignKey(UserPlans, nullable)
- stripe_payment_intent_id: CharField (unique)
- stripe_client_secret: CharField
- amount: DecimalField
- currency: CharField
- status: CharField (with choices)
- created_at, updated_at: DateTimeField
```

### StripeWebhookEvent
Logs all webhook events for debugging
```python
- stripe_event_id: CharField (unique)
- event_type: CharField
- payload: JSONField
- processed: BooleanField
- created_at: DateTimeField
```

## API Endpoints

### 1. Create Payment Intent
**POST** `/api/payments/create-intent/`

Create a payment intent for purchasing a plan.

**Authentication:** Required (Token)

**Request Body:**
```json
{
    "plan_id": 1
}
```

**Response:**
```json
{
    "message": "Payment intent created successfully",
    "status": true,
    "status_code": 200,
    "response": {
        "client_secret": "pi_xyz_secret_xyz",
        "payment_intent_id": "pi_xyz",
        "public_key": "pk_test_xyz",
        "amount": 99.99,
        "currency": "USD"
    }
}
```

### 2. Confirm Payment
**POST** `/api/payments/confirm/`

Confirm a payment after client-side Stripe processing.

**Authentication:** Required (Token)

**Request Body:**
```json
{
    "payment_intent_id": "pi_xyz"
}
```

**Response:**
```json
{
    "message": "Payment confirmed successfully",
    "status": true,
    "status_code": 200,
    "response": {
        "payment_intent_id": "pi_xyz",
        "status": "succeeded",
        "user_plan_id": 5
    }
}
```

### 3. Check Payment Status
**GET** `/api/payments/status/?payment_intent_id=pi_xyz`

Get real-time status of a payment intent.

**Authentication:** Required (Token)

**Response:**
```json
{
    "message": "Payment intent status retrieved",
    "status": true,
    "status_code": 200,
    "response": {
        "payment_intent_id": "pi_xyz",
        "status": "succeeded",
        "amount": 99.99,
        "currency": "USD",
        "created_at": "2026-02-07T10:30:00Z"
    }
}
```

### 4. Cancel Payment
**POST** `/api/payments/cancel/`

Cancel a pending payment intent.

**Authentication:** Required (Token)

**Request Body:**
```json
{
    "payment_intent_id": "pi_xyz"
}
```

**Response:**
```json
{
    "message": "Payment canceled successfully",
    "status": true,
    "status_code": 200,
    "response": {
        "payment_intent_id": "pi_xyz"
    }
}
```

### 5. Refund Payment
**POST** `/api/payments/refund/`

Refund a successful payment.

**Authentication:** Required (Token)

**Request Body:**
```json
{
    "payment_intent_id": "pi_xyz"
}
```

**Response:**
```json
{
    "message": "Payment refunded successfully",
    "status": true,
    "status_code": 200,
    "response": {
        "payment_intent_id": "pi_xyz"
    }
}
```

### 6. Get All Plans
**GET** `/api/payments/plans/`

Get list of all available subscription plans.

**Response:**
```json
{
    "message": "Plans retrieved successfully",
    "status": true,
    "status_code": 200,
    "response": [
        {
            "id": 1,
            "name": "Basic",
            "description": "Basic plan description",
            "price": "29.99",
            "duration": "1M",
            "created_at": "2026-02-07T10:00:00Z"
        },
        {
            "id": 2,
            "name": "Premium",
            "description": "Premium plan description",
            "price": "99.99",
            "duration": "1M",
            "created_at": "2026-02-07T10:00:00Z"
        }
    ]
}
```

### 7. Get User Plans
**GET** `/api/payments/user-plans/`

Get all subscription plans for the authenticated user.

**Authentication:** Required (Token)

**Response:**
```json
{
    "message": "User plans retrieved successfully",
    "status": true,
    "status_code": 200,
    "response": [
        {
            "id": 5,
            "plan__name": "Basic",
            "plan__price": "29.99",
            "plan__duration": "1M",
            "start_date": "2026-02-07T10:30:00Z",
            "end_date": "2026-03-07T10:30:00Z",
            "is_active": true,
            "is_cancelled": false,
            "created_at": "2026-02-07T10:30:00Z"
        }
    ]
}
```

### 8. Stripe Webhook
**POST** `/api/webhooks/stripe/`

Receive and process Stripe webhook events. This endpoint is **unauthenticated** and uses Stripe signature verification.

**Handled Events:**
- `payment_intent.succeeded` - Updates payment status and activates user plan
- `payment_intent.payment_failed` - Updates payment status
- `customer.subscription.updated` - Syncs subscription changes
- `customer.subscription.deleted` - Handles subscription cancellation

## Frontend Integration

### Using Stripe.js

```html
<!-- Include Stripe.js -->
<script src="https://js.stripe.com/v3/"></script>

<script>
// 1. Create Stripe instance
const stripe = Stripe('pk_test_YOUR_PUBLISHABLE_KEY');
const elements = stripe.elements();
const cardElement = elements.create('card');
cardElement.mount('#card-element');

// 2. Get payment intent
const response = await fetch('/api/payments/create-intent/', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Token YOUR_USER_TOKEN'
    },
    body: JSON.stringify({ plan_id: 1 })
});

const data = await response.json();
const clientSecret = data.response.client_secret;

// 3. Confirm payment on client
const result = await stripe.confirmCardPayment(clientSecret, {
    payment_method: {
        card: cardElement,
        billing_details: { name: 'John Doe' }
    }
});

if (result.paymentIntent.status === 'succeeded') {
    // 4. Confirm on backend
    await fetch('/api/payments/confirm/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Token YOUR_USER_TOKEN'
        },
        body: JSON.stringify({
            payment_intent_id: result.paymentIntent.id
        })
    });
    console.log('Payment successful!');
}
</script>
```

## Testing

### Test Cards
Use these cards for testing in Stripe test mode:

- **Success:** `4242 4242 4242 4242`
- **Decline:** `4000 0000 0000 0002`
- **Requires Auth:** `4000 0025 0000 3155`

### Test Webhook
Use Stripe CLI to test webhooks locally:

```bash
# Install Stripe CLI
# https://stripe.com/docs/stripe-cli

# Listen for events
stripe listen --forward-to localhost:8000/api/webhooks/stripe/

# Trigger test event
stripe trigger payment_intent.succeeded
```

## Logging

All Stripe operations are logged using the project's logger. Check logs in:
- Development: Console output
- Production: `app.log`

Log examples:
```
INFO: Created Stripe customer for user user@example.com: cus_xyz
INFO: Created payment intent for user user@example.com: pi_xyz
ERROR: Error creating Stripe customer: [error message]
```

## Error Handling

The integration handles various error scenarios:

- **Invalid Plan**: Returns 404 with error message
- **Stripe API Errors**: Returns 500 with error details
- **Invalid Signatures**: Webhook returns 400
- **Payment Failures**: Logged and user notified via webhook

## Security Considerations

1. **Secret Key**: Keep `STRIPE_API_KEY` confidential, store in `.env` only
2. **Webhook Verification**: All webhooks are signature-verified
3. **CSRF Exempt**: Webhook endpoint is exempt from CSRF (intentional for webhook handling)
4. **Token Auth**: All payment endpoints require authentication
5. **HTTPS**: Always use HTTPS in production for webhook endpoints

## Production Checklist

- [ ] Obtain live Stripe API keys
- [ ] Update `.env` with production keys
- [ ] Verify webhook endpoint in Stripe dashboard
- [ ] Test full payment flow with live cards
- [ ] Set up error monitoring/logging
- [ ] Configure email notifications for failed payments
- [ ] Test refund process
- [ ] Document customer support procedures

## Troubleshooting

### Webhook Not Receiving Events
1. Check Stripe webhook configuration in dashboard
2. Verify webhook URL is publicly accessible
3. Confirm STRIPE_WEBHOOK_SECRET is correct in `.env`
4. Check logs for signature verification errors

### Payment Intent Creation Fails
1. Verify STRIPE_API_KEY is correct
2. Ensure plan exists in database
3. Check Stripe account has sufficient permissions
4. Review error message in logs

### Customer Creation Fails
1. Check user email is valid
2. Verify STRIPE_API_KEY and customer permissions
3. Check for duplicate customer creation (should be idempotent)

## File Structure

```
authapp/
├── models.py                  # StripeCustomer, StripePlan, StripePaymentIntent, StripeWebhookEvent
├── stripe_service.py          # Core Stripe operations
├── stripe_views.py            # Payment endpoints
├── stripe_webhooks.py         # Webhook handler
└── urls.py                    # URL routing (updated)
```

## Environment Variables (.env)

```env
# Stripe
STRIPE_API_KEY=sk_test_...
STRIPE_PUBLISHABLE_KEY=pk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_CURRENCY=USD
```

## Additional Resources

- [Stripe Documentation](https://stripe.com/docs)
- [Stripe API Reference](https://stripe.com/docs/api)
- [Stripe Testing](https://stripe.com/docs/testing)
- [Stripe Webhooks](https://stripe.com/docs/webhooks)
- [Stripe Django Integration](https://stripe.com/docs/web/accept-a-payment)

## Support

For issues or questions:
1. Check Stripe API error messages
2. Review application logs
3. Verify webhook signature and payload
4. Test with Stripe CLI locally

---

**Last Updated:** February 7, 2026