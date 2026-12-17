# -*- coding: utf-8 -*-
import os
import flask_mongorest

from flask import Blueprint, request
from flask_mongorest.resources import Resource
from flask_mongorest import operators as ops
from flask_mongorest.methods import Fetch, Create, Update, Delete, BulkFetch
from werkzeug.exceptions import Unauthorized

from mpcontribs.api import FILTERS
from mpcontribs.api.core import SwaggerView
from mpcontribs.api.references.document import References

templates = os.path.join(os.path.dirname(flask_mongorest.__file__), "templates")
references = Blueprint("references", __name__, template_folder=templates)

# reads are open to any user; only these groups may write (create/update/delete)
PERSSON_GROUP = "persson-group"


def allowed_groups():
    return {os.environ.get("ADMIN_GROUP", "admin"), PERSSON_GROUP}


class ReferencesResource(Resource):
    document = References
    filters = {
        "id": [ops.In, ops.Exact],
        "doi": [ops.In, ops.Exact] + FILTERS["LONG_STRINGS"],
        "contributed_by": FILTERS["STRINGS"],
        "mp_ids": [ops.In, ops.Exact, ops.Size],
        "chemical_systems": [ops.In, ops.Exact, ops.Size],
    }
    fields = ["id", "doi", "contributed_by", "mp_ids", "chemical_systems"]
    allowed_ordering = ["doi", "contributed_by"]
    paginate = True
    default_limit = 100
    max_limit = 500

    @staticmethod
    def get_optional_fields():
        return []


class ReferencesView(SwaggerView):
    resource = ReferencesResource
    methods = [Fetch, Create, Update, Delete, BulkFetch]

    def _dispatch_request(self, *args, **kwargs):
        """Hard group gate for writes: reject before any further processing
        unless the requesting user is in `admin` or `persson-group`. Reads
        (GET/HEAD) are open to any user."""
        if request.method not in ("GET", "HEAD") and not (
            self.get_groups(request) & allowed_groups()
        ):
            return {"error": "Forbidden"}, "403 Forbidden"

        return super()._dispatch_request(*args, **kwargs)

    def create_object(self, **kwargs):
        """Create a reference, forcing `contributed_by` from the authenticated
        user and upserting (union) when the DOI already exists."""
        # Inject the authenticated user as the contributor *before* validation:
        # `contributed_by` is a required field but is never supplied by the
        # client. Any client-supplied value is overwritten (authoritative).
        raw = dict(self._resource.raw_data)
        raw["contributed_by"] = request.headers.get("X-Consumer-Username")
        self._resource._raw_data = raw

        self._resource.validate_request()

        try:
            obj = self._resource.create_object(save=False)
        except Exception as e:
            self.handle_validation_error(e)

        if not self.has_add_permission(request, obj):
            raise Unauthorized

        # normalize (validate DOI/chemsys, dedupe) before dedup lookup
        obj.clean()

        existing = References.objects(doi=obj.doi).first()
        if existing is not None:
            existing.mp_ids = sorted(set(existing.mp_ids) | set(obj.mp_ids))
            existing.chemical_systems = sorted(
                set(existing.chemical_systems) | set(obj.chemical_systems)
            )
            existing.save()
            return self._resource.serialize(existing, params=request.args)

        self._resource.save_object(obj, force_insert=True, **kwargs)
        return self._resource.serialize(obj, params=request.args)

    # --- group-gated permissions (standalone collection: do NOT use the
    # --- project/contribution-based defaults from SwaggerView) ---

    def _in_allowed_group(self, request):
        return bool(self.get_groups(request) & allowed_groups())

    def has_read_permission(self, request, qs):
        # References are world-readable; writes remain group-gated.
        return qs

    def has_add_permission(self, request, obj):
        return self._in_allowed_group(request)

    def has_change_permission(self, request, obj):
        return self._in_allowed_group(request)

    def has_delete_permission(self, request, obj):
        return self._in_allowed_group(request)
