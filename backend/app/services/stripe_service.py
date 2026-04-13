import stripe
from app.core.config import settings
from app.models.cart import Cart
from typing import List, Dict, Any

stripe.api_key = settings.STRIPE_SECRET_KEY

class StripeService:
    @staticmethod
    def create_checkout_session(cart: Cart, user_email: str) -> Dict[str, Any]:
        line_items = []
        for item in cart.items:
            # Note: In a real app, we would fetch the product details from the DB
            # but for this demo, we'll use the item information
            line_items.append({
                'price_data': {
                    'currency': 'usd',
                    'product_data': {
                        'name': f"Product {item.product_id}", # Ideally fetch name
                    },
                    'unit_amount': int(100.00 * 100), # Dummy price, replace with real price
                },
                'quantity': item.quantity,
            })

        session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=line_items,
            mode='payment',
            success_url=f"{settings.ALLOWED_ORIGINS}/checkout/success?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{settings.ALLOWED_ORIGINS}/cart",
            customer_email=user_email,
            metadata={
                'user_id': str(cart.user_id),
                'cart_id': str(cart.id)
            }
        )
        return {
            "checkout_url": session.url,
            "session_id": session.id
        }

    @staticmethod
    def verify_webhook(payload: bytes, sig_header: str) -> Dict[str, Any]:
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
            return event
        except Exception as e:
            raise e
