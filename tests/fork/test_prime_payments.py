"""Fork-local tests (docs/FORK.md): refunds and non-payment rows in the Prime payment history."""

import logging
from pathlib import Path
from typing import Any

import pytest
import responses
from amazonorders.prime import AmazonPrime
from bs4 import BeautifulSoup
from mcp.types import CallToolResult

from tests.unittestcase import UnitTestCase

PAGE = Path(__file__).parent / "resources" / "prime-payments.html"
SITE = "https://www.amazon.com"


def _page(*rows: str) -> str:
    """The fixture page with only the given rows."""
    page = BeautifulSoup(PAGE.read_text(encoding="utf-8"), "html.parser")
    cards = page.select("[data-row]")
    assert set(rows) <= {str(card["data-row"]) for card in cards}
    for card in cards:
        if card["data-row"] not in rows:
            card.decompose()
    return str(page)


def _charge(payment_date: str, grand_total: float, order_number: str) -> dict[str, Any]:
    return {
        "payment_date": payment_date,
        "grand_total": grand_total,
        "order_number": order_number,
        "order_details_link": f"{SITE}/gp/your-account/order-details?orderID={order_number}",
        "receipt_link": f"{SITE}/gp/digital/your-account/order-summary.html/ref=primecentral"
        f"?ie=UTF8&orderID={order_number}&print=1",
    }


YEARLY = _charge("2021-03-03", 100.0, "D01-0000000-0000001")
MONTHLY = _charge("2020-02-03", 5.0, "D01-0000000-0000004")


class TestPrimePayments(UnitTestCase):
    @pytest.fixture(autouse=True)
    def _caplog(self, caplog: pytest.LogCaptureFixture) -> None:
        self.caplog = caplog

    def setUp(self) -> None:
        super().setUp()
        self.given_saved_session()

    async def _get(self, *rows: str) -> CallToolResult:
        self.responses.add(responses.GET, self.test_config.constants.PRIME_PAYMENTS_URL, body=_page(*rows))
        return await self.call_tool("get_prime_payments")

    async def test_normal_history_is_unchanged(self) -> None:
        result = await self._get("yearly", "monthly")

        assert result.structured_content == {"items": [YEARLY, MONTHLY]}
        upstream = AmazonPrime.parse_prime_payments(_page("yearly", "monthly"), self.test_config)
        assert result.structured_content == {"items": [payment.to_dict(exclude_none=True) for payment in upstream]}

    async def test_empty_history_is_an_empty_list(self) -> None:
        assert (await self._get()).structured_content == {"items": []}

    async def test_refund_is_returned_as_a_negative_amount(self) -> None:
        result = await self._get("yearly", "refund", "monthly")

        # Its number isn't an Order's, so there is no Order details link to give.
        refund = {
            "payment_date": "2020-03-03",
            "grand_total": -5.0,
            "order_number": "1234567890123",
            "is_refund": True,
        }
        assert result.structured_content == {"items": [YEARLY, refund, MONTHLY]}

    async def test_row_without_amount_or_order_number_is_skipped_and_logged(self) -> None:
        with self.caplog.at_level(logging.WARNING, logger="amazonorders_mcp"):
            result = await self._get("yearly", "blank", "monthly")

        assert result.structured_content == {"items": [YEARLY, MONTHLY]}
        assert "March 2, 2020" in self.caplog.text

    async def test_order_number_without_a_readable_amount_is_an_error(self) -> None:
        for row in ("no-amount", "unreadable-amount", "unreadable-refund"):
            with self.subTest(row=row):
                result = await self._get("yearly", row, "monthly")
                self.assert_tool_error(result, "PrimePayment.grand_total could not be parsed")
                self.responses.reset()

    async def test_charge_with_an_unknown_order_number_format_is_an_error(self) -> None:
        self.assert_tool_error(
            await self._get("yearly", "bad-order-number"), "PrimePayment.order_number could not be parsed"
        )

    async def test_every_row_without_an_amount_is_an_error(self) -> None:
        self.assert_tool_error(await self._get("blank"), "None of the 1 rows", "Check if Amazon changed the HTML")
