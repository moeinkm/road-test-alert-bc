# Stripe Payment Gateway Setup Guide

## Overview
This project has Stripe payment integration set up! Here's what has been implemented and what you need to do to complete the setup.

### 1. Set Up Stripe Account
1. Go to [Stripe Dashboard](https://dashboard.stripe.com/)
2. Create an account or log in
3. Get your API keys from the Developers section

### 2. Environment Variables

#### Backend (.env file)
Add these to your backend `.env` file:
```env
# Stripe configuration
STRIPE_SECRET_KEY=sk_test_your_stripe_secret_key_here
STRIPE_PUBLISHABLE_KEY=pk_test_your_stripe_publishable_key_here
STRIPE_WEBHOOK_SECRET=whsec_your_webhook_secret_here
```

#### Frontend (.env file)
Add this to your frontend `.env` file:
```env
VITE_STRIPE_PUBLIC_KEY=pk_test_your_stripe_publishable_key_here
```

### 4. Database Migration
Run the migration to create subscription tables:
```bash
cd backend
pipenv run alembic upgrade head
```

### 5. Create Stripe Products and Prices
1. In Stripe Dashboard, go to Products
2. Create products for your subscription packages
3. Note the Price IDs (price_xxx) for each package
4. Update your packages in the database with the Stripe Price IDs

### 6. Set Up Webhooks
1. In Stripe Dashboard, go to Webhooks
2. Add endpoint: `https://yourdomain.com/api/v1/webhooks/stripe`
3. Select these events:
   - `invoice.payment_succeeded`
   - `invoice.payment_failed`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
4. Copy the webhook secret to your environment variables

## API Endpoints

### Subscription Management
- `POST /api/v1/subscriptions/` - Create subscription
- `GET /api/v1/subscriptions/active` - Get active subscription
- `GET /api/v1/subscriptions/` - Get all user subscriptions
- `POST /api/v1/subscriptions/cancel` - Cancel subscription
- `GET /api/v1/subscriptions/packages` - Get available packages

### Webhooks
- `POST /api/v1/webhooks/stripe` - Stripe webhook handler

## Testing

### Test Cards
Use these Stripe test cards:
- Success: `4242 4242 4242 4242`
- Decline: `4000 0000 0000 0002`
- Requires 3D Secure: `4000 0025 0000 3155`

### Test Flow
1. Start your backend and frontend
2. Create a user account
3. Navigate to subscription page
4. Select a package
5. Use test card to complete payment
6. Check Stripe Dashboard for successful payment

## Security Notes

1. **Never commit API keys** to version control
2. **Use environment variables** for all sensitive data
3. **Verify webhook signatures** (already implemented)
4. **Use HTTPS** in production
5. **Validate all webhook events** (already implemented)

## Production Checklist

- [ ] Switch to live Stripe keys
- [ ] Update webhook endpoint to production URL
- [ ] Set up proper error monitoring
- [ ] Test all payment flows
- [ ] Set up Stripe Radar for fraud detection
- [ ] Configure proper CORS settings
- [ ] Set up database backups

## Support

- [Stripe Documentation](https://stripe.com/docs)
- [Stripe React Components](https://stripe.com/docs/stripe-js/react)
- [FastAPI Stripe Integration](https://stripe.com/docs/api/python)
