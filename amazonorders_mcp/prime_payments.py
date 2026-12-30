"""
Fork-local (docs/FORK.md): the Prime payment history, with the rows ``amazon-orders`` can't read.

A refund's card says ``$5.00 (Refund)`` and has a number that isn't an Order's. ``amazon-orders`` 6.0.5 can parse
neither, and one such card fails the whole history.
"""

import logging
import re
from typing import List, Optional, Union

from amazonauth.util import select, select_one
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.prime_payment import PrimePayment
from amazonorders.exception import AmazonOrdersError
from amazonorders.prime import AmazonPrime
from bs4 import Tag

logger = logging.getLogger(__name__)

REFUND_SUFFIX = re.compile(r"\s*\(Refund\)$", re.IGNORECASE)


class PrimePaymentOrRefund(PrimePayment):
    """
    A charge, parsed exactly as :class:`PrimePayment` does, or a refund, with a negative ``grand_total``.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        #: ``True`` for a refund, otherwise ``None``, which keeps it out of a charge's output.
        self.is_refund: Optional[bool] = self._refund_text() is not None or None

    def _refund_text(self) -> Optional[str]:
        """The amount's text without its ``(Refund)`` suffix, or ``None`` if the row isn't a refund."""
        text = self._parse_labeled_value(self.config.selectors.FIELD_PRIME_PAYMENT_TOTAL_LABEL_SELECTOR) or ""
        amount, suffixes = REFUND_SUFFIX.subn("", text)
        return amount if suffixes else None

    def _parse_grand_total(self) -> Union[float, int, None]:
        refund_text = self._refund_text()
        refund = self.to_currency(refund_text) if refund_text else None

        # An unreadable refund falls through to upstream's required-field error.
        return super()._parse_grand_total() if refund is None else -abs(refund)

    def _parse_order_number(self) -> Optional[str]:
        if self._refund_text() is None:
            return super()._parse_order_number()

        # Required here too, but in whatever format Amazon shows it.
        return (self._parse_labeled_value(self.config.selectors.FIELD_PRIME_PAYMENT_ORDER_NUMBER_LABEL_SELECTOR)
                or super()._parse_order_number())

    def _parse_order_details_link(self) -> Optional[str]:
        # A refund's number usually isn't an Order's, so there's no Order to link to.
        if not self.order_number or not self.config.constants.parse_order_number(self.order_number):
            return None

        return super()._parse_order_details_link()


class PrimePaymentHistory(AmazonPrime):
    """
    :class:`AmazonPrime`, but with refunds read, and rows that aren't payments skipped.
    """

    @classmethod
    def _parse_prime_payments(cls,
                              parsed: Tag,
                              config: AmazonOrdersConfig) -> List[PrimePayment]:
        widget_tag = select_one(parsed, config.selectors.PRIME_PAYMENTS_WIDGET_SELECTOR)

        if not widget_tag:
            raise AmazonOrdersError("Could not parse Prime payments. Check if Amazon changed the HTML.")

        rows = select(widget_tag, config.selectors.PRIME_PAYMENT_SELECTOR)
        payments: List[PrimePayment] = []
        for row in rows:
            if _has_amount_or_order_number(row, config):
                payments.append(PrimePaymentOrRefund(row, config))
            else:
                date_tag = select_one(row, config.selectors.FIELD_PRIME_PAYMENT_DATE_SELECTOR)
                logger.warning("Skipped a Prime payment history row with no amount and no order number, dated %s.",
                               date_tag.text.strip() if date_tag else "unknown")

        if rows and not payments:
            raise AmazonOrdersError(f"None of the {len(rows)} rows in the Prime payment history has an amount or an "
                                    f"order number. Check if Amazon changed the HTML.")

        return payments


def _has_amount_or_order_number(row: Tag,
                                config: AmazonOrdersConfig) -> bool:
    """Whether the row has either field, readable or not: one that can't be read is an error, not a row to skip."""
    for label_selector in (config.selectors.FIELD_PRIME_PAYMENT_TOTAL_LABEL_SELECTOR,
                           config.selectors.FIELD_PRIME_PAYMENT_ORDER_NUMBER_LABEL_SELECTOR):
        label_tag = select_one(row, label_selector)
        value_tag = select_one(label_tag.parent, config.selectors.FIELD_PRIME_PAYMENT_VALUE_SELECTOR) \
            if label_tag and label_tag.parent else None
        if value_tag and value_tag.text.strip():
            return True

    return False
