"""Reports page with 4 tabs (legacy ReportPanel)."""
from datetime import date

from flask import Blueprint, render_template, request

from app.services.report_service import parse_day
from app.web import run_action, services

bp = Blueprint("reports", __name__)

TABS = ("categories", "products", "transactions", "members")


@bp.route("/reports")
def reports():
    tab = request.args.get("tab", "categories")
    if tab not in TABS:
        tab = "categories"
    rep = services().reports
    data = {}
    start_text = request.args.get("start", date.today().isoformat())
    end_text = request.args.get("end", date.today().isoformat())

    if tab == "categories":
        data["rows"] = rep.categories_report()
    elif tab == "products":
        data["rows"] = rep.products_report()
    elif tab == "members":
        data["rows"] = rep.members_report()
    else:
        def load():
            return rep.transactions_report(parse_day(start_text, "Start Date"),
                                           parse_day(end_text, "End Date"))
        rows, _ = run_action(load)
        data["rows"] = rows or []
    return render_template("reports.html", tab=tab, tabs=TABS, start=start_text, end=end_text,
                           **data)
