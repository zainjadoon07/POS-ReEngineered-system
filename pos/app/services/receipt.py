"""Text receipt + receipt printer listener.

Legacy: ReceiptDialog.getReceiptText() built the text and ReceiptPrinter
printed it with System.out.println. The layout was written twice, once for
the screen and once for the text (CS-10). Now there is one function that
builds the text, and the web page shows the same data.

ReceiptPrinter is an Observer: it listens for "sale_completed" events.
"""
import logging

from app.domain.money import format_dollar


def receipt_text(sale, breakdown, point_value, dollars_per_point, member=None) -> str:
    row = "{:<6.6} {:<7.7} {:<30.30} {:<10.10}"
    total_row = "{:<30.30} {:<14.14}"  # legacy used 10, which cut 12-char member IDs
    out = [f"********* Transaction ID: {sale.id} **************",
           f"Issue Date: {sale.sold_at:%m/%d/%Y %H:%M:%S}", "",
           row.format("Qty", "ID", "Description", "Unit Price")]
    for item in sale.items:
        out.append(row.format(str(item.quantity), item.product.code,
                              item.product.description, format_dollar(item.unit_price)))
    out.append("")
    out.append(total_row.format("Subtotal:", format_dollar(breakdown.subtotal)))
    out.append(total_row.format(f"Discount ({breakdown.discount_percent}%):",
                                format_dollar(breakdown.discount_amount)))
    if member is not None:
        out.append(total_row.format("Redeem Value:", format_dollar(breakdown.redeem_value)))
    out.append(total_row.format("Cash:", format_dollar(breakdown.amount_paid)))
    out.append(total_row.format("Change:", format_dollar(breakdown.change)))
    if member is not None:
        out.append(total_row.format(f"Redeemed (1 point = ${point_value}):", str(breakdown.points_redeemed)))
        out.append(total_row.format(f"Credited (${dollars_per_point} = 1 point):", str(breakdown.points_earned)))
        out.append(total_row.format("Point Balance:", str(member.loyalty_points)))
        out.append(total_row.format("Membership ID:", member.id))
    return "\n".join(out)


class ReceiptPrinter:
    """Sends every finished receipt to the 'printer' (here: the log)."""

    def __init__(self, point_value, dollars_per_point, logger=None):
        self.point_value = point_value
        self.dollars_per_point = dollars_per_point
        self.log = logger or logging.getLogger("pos.receipt")
        self.printed = []  # handy for tests

    def __call__(self, sale, breakdown):
        text = receipt_text(sale, breakdown, self.point_value, self.dollars_per_point, sale.member)
        self.printed.append(text)
        self.log.info("\n%s", text)
