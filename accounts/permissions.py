"""Helpers for the Groups page: which permissions are shown, and the
View / Add / Change / Delete table built from them."""

from django.contrib.auth.models import Permission

# Only these apps are shown on the Groups page. auth, admin, contenttypes and
# sessions stay hidden. A new app's permissions appear here once it is added.
PERMISSION_APPS = ("students", "academics", "fees", "exams", "core")
ACTIONS = ("view", "add", "change", "delete")

APP_TITLES = {
    "students": "Students",
    "academics": "Classes (academics)",
    "fees": "Fees",
    "exams": "Exams",
    "core": "School (core)",
}


def allowed_permissions():
    """Permissions the Groups page may show and change."""
    return Permission.objects.filter(content_type__app_label__in=PERMISSION_APPS)


def build_matrix(selected_ids):
    """One block per app: a row per model with its View/Add/Change/Delete
    permissions, plus a "Special" list for any other (custom) permission."""
    selected_ids = set(selected_ids)
    perms = allowed_permissions().select_related("content_type").order_by(
        "content_type__app_label", "content_type__model", "codename"
    )

    apps = {label: {"label": label, "title": APP_TITLES.get(label, label.title()), "models": {}, "special": []}
            for label in PERMISSION_APPS}

    for perm in perms:
        ct = perm.content_type
        app = apps[ct.app_label]
        row = app["models"].setdefault(
            ct.pk, {"name": ct.name, "cells": {action: None for action in ACTIONS}}
        )
        item = {"perm": perm, "checked": perm.pk in selected_ids}
        action, _, model = perm.codename.partition("_")
        if action in ACTIONS and model == ct.model:
            row["cells"][action] = item
        else:
            item["label"] = f"{perm.name} ({ct.name})"
            app["special"].append(item)

    result = []
    for label in PERMISSION_APPS:
        app = apps[label]
        if not app["models"]:
            continue  # nothing to show (e.g. migrations not run yet)
        rows = sorted(app["models"].values(), key=lambda r: str(r["name"]).lower())
        for row in rows:
            row["cells"] = [row["cells"][action] for action in ACTIONS]
        result.append({"label": label, "title": app["title"], "rows": rows, "special": app["special"]})
    return result
