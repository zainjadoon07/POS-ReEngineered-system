"""Presentation layer (the "V" and "C" of MVC).

- Controllers = the Flask blueprints in this package. They read the form,
  call ONE service method, and pick a page to show.
- Views = the Jinja templates in templates/.
- Model = the services + entities. Controllers never touch repositories or
  SQL (tests/test_architecture.py checks this).

Legacy problem (CS-04): rules were hidden inside Swing dialogs. Here the
controllers have no business rules at all.
"""
import secrets
from functools import wraps

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from app.domain.money import format_dollar
from app.errors import PosError
from app.services import Services

PUBLIC_ENDPOINTS = {"auth.login", "auth.favicon", "static"}


def services() -> Services:
    """One Services object (and one DB session) per web request."""
    if "pos_services" not in g:
        db = current_app.extensions["pos_db"]
        g.pos_services = Services(db.new_session(), current_app.config["POS_CONFIG"],
                                  events=current_app.extensions["pos_events"])
    return g.pos_services


def run_action(action, success_message=None):
    """Run a service call. Show its error on the page if a rule is broken."""
    try:
        result = action()
    except PosError as error:
        services().session.rollback()
        flash(str(error), "error")
        return None, False
    if success_message:
        flash(success_message, "success")
    return result, True


def csrf_token() -> str:
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def register_web(app):
    from app.web import auth, catalog, checkout, discounts, inventory, members, reports

    for module in (auth, catalog, checkout, discounts, inventory, members, reports):
        app.register_blueprint(module.bp)

    app.jinja_env.filters["money"] = format_dollar
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def require_login_and_csrf():
        if request.endpoint not in PUBLIC_ENDPOINTS and "user" not in session:
            return redirect(url_for("auth.login", next=request.path))
        if request.method == "POST":
            sent = request.form.get("_csrf", "")
            if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
                abort(400, "Form expired. Please go back and try again.")

    @app.after_request
    def commit_unit_of_work(response):
        svc = g.pop("pos_services", None)
        if svc is not None:
            try:
                if response.status_code < 400:
                    svc.session.commit()
                else:
                    svc.session.rollback()
            finally:
                svc.session.close()
        return response

    @app.teardown_request
    def close_on_crash(_exc):
        svc = g.pop("pos_services", None)
        if svc is not None:  # only left here if after_request did not run
            svc.session.rollback()
            svc.session.close()


def login_user(username):
    session.clear()
    session["user"] = username
    csrf_token()


def require_post(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if request.method != "POST":
            abort(405)
        return view(*args, **kwargs)
    return wrapper
