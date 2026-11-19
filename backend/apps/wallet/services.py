"""
wid — Servizi wallet: addebito commissioni e accredito depositi (atomici e idempotenti).
"""
import logging
from decimal import Decimal

from django.db import IntegrityError, transaction

from .models import MerchantWallet, WalletTransaction

logger = logging.getLogger("apps")


@transaction.atomic
def charge_commission(merchant_user, commission: Decimal, coupon, receipt_value: Decimal) -> dict:
    wallet = MerchantWallet.objects.select_for_update().filter(merchant=merchant_user).first()
    if not wallet:
        return {"success": False, "error": "Wallet non configurato."}
    if not wallet.is_active or wallet.balance < commission:
        return {"success": False, "error": "Saldo wallet insufficiente: ricarica per validare i coupon."}
    before = wallet.balance
    wallet.balance -= commission
    wallet.total_commissions_paid += commission
    wallet.save(update_fields=["balance", "total_commissions_paid", "updated_at"])
    WalletTransaction.objects.create(
        wallet=wallet,
        transaction_type="commission",
        amount=-commission,
        balance_before=before,
        balance_after=wallet.balance,
        coupon_id=coupon.id,
        coupon_value=receipt_value,
        notes=f"Commissione {coupon.coupon_category}",
    )
    return {
        "success": True,
        "new_balance": str(wallet.balance),
        "low_balance": wallet.is_low_balance,
        "wallet_active": wallet.is_active,
    }


@transaction.atomic
def admin_refund(merchant_user, amount: Decimal, notes: str = "") -> dict:
    """Rimborso manuale dal back-office (motivazione obbligatoria, loggata in AdminAuditLog)."""
    wallet = MerchantWallet.objects.select_for_update().filter(merchant=merchant_user).first()
    if not wallet:
        return {"success": False, "error": "Wallet non configurato."}
    before = wallet.balance
    wallet.balance += amount
    wallet.total_commissions_paid = max(Decimal("0.00"), wallet.total_commissions_paid - amount)
    wallet.save(update_fields=["balance", "total_commissions_paid", "updated_at"])
    WalletTransaction.objects.create(
        wallet=wallet,
        transaction_type="refund",
        amount=amount,
        balance_before=before,
        balance_after=wallet.balance,
        notes=notes,
    )
    return {"success": True, "new_balance": str(wallet.balance)}


def credit_deposit(user_id: str, amount_eur: Decimal, stripe_intent_id: str) -> bool:
    """Accredita un deposito. Restituisce False se l'intent era già stato accreditato."""
    from apps.users.models import User

    try:
        with transaction.atomic():
            user = User.objects.get(id=user_id, is_merchant=True)
            wallet, _ = MerchantWallet.objects.select_for_update().get_or_create(merchant=user)
            before = wallet.balance
            wallet.balance += amount_eur
            wallet.total_deposited += amount_eur
            wallet.save(update_fields=["balance", "total_deposited", "updated_at"])
            WalletTransaction.objects.create(
                wallet=wallet,
                transaction_type="deposit",
                amount=amount_eur,
                balance_before=before,
                balance_after=wallet.balance,
                stripe_payment_intent_id=stripe_intent_id,
            )
        return True
    except IntegrityError:
        logger.info("Webhook Stripe duplicato ignorato (%s)", stripe_intent_id[-6:])
        return False
    except User.DoesNotExist:
        logger.warning("Deposito Stripe per utente non merchant ignorato")
        return False
