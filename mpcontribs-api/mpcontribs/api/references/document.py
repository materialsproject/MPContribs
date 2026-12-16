# -*- coding: utf-8 -*-
from mongoengine import Document, ValidationError
from mongoengine.fields import StringField, ListField
from mongoengine.queryset.manager import queryset_manager
from pymatgen.core import Element

# lenient DOI pattern (e.g. 10.1038/nphys1170); prefixes are stripped first
DOI_REGEX = r"^10\.\d{4,9}/\S+$"
# lenient MP identifier pattern (mp-149, mvc-123, mol-45, ...)
MPID_REGEX = r"^(mp|mvc|mol|mp-cif)-\w+$"


def normalize_doi(doi):
    """Strip common prefixes so a bare DOI is stored (e.g. 10.xxxx/yyyy)."""
    doi = (doi or "").strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi.org/", "doi:"):
        if doi.lower().startswith(prefix):
            doi = doi[len(prefix):]
            break
    return doi.strip()


def normalize_chemical_system(chemsys):
    """Canonicalize a chemical system: validate elements, sort, dash-join.

    "Si-O" -> "O-Si". Raises ValidationError on an invalid element.
    """
    tokens = [t for t in (chemsys or "").strip().split("-") if t]
    if not tokens:
        raise ValidationError(f"empty chemical system ({chemsys!r})")

    elements = []
    for token in tokens:
        try:
            el = Element(token)
        except Exception:
            raise ValidationError(f"{token} is not a valid element ({chemsys!r})")
        elements.append(el.symbol)

    return "-".join(sorted(set(elements)))


class References(Document):
    doi = StringField(
        required=True,
        unique=True,
        regex=DOI_REGEX,
        help_text="DOI of the reference (bare, e.g. 10.1038/nphys1170)",
    )
    contributed_by = StringField(
        required=True, help_text="username of the contributor (from auth)"
    )
    mp_ids = ListField(
        StringField(regex=MPID_REGEX),
        default=list,
        help_text="associated MP identifiers (e.g. mp-149)",
    )
    chemical_systems = ListField(
        StringField(),
        default=list,
        help_text="associated chemical systems (canonical, e.g. O-Si)",
    )
    meta = {
        "collection": "references",
        "indexes": ["doi", "contributed_by", "mp_ids", "chemical_systems"],
    }

    @queryset_manager
    def objects(doc_cls, queryset):
        return queryset.only("doi", "contributed_by", "mp_ids", "chemical_systems")

    def clean(self):
        # normalize DOI
        self.doi = normalize_doi(self.doi)

        # normalize + dedupe mp_ids
        self.mp_ids = sorted(set(v for v in (self.mp_ids or []) if v))

        # normalize (validate/canonicalize) + dedupe chemical_systems
        self.chemical_systems = sorted(
            set(normalize_chemical_system(cs) for cs in (self.chemical_systems or []))
        )

        # a reference must point at something
        if not self.mp_ids and not self.chemical_systems:
            raise ValidationError(
                "reference must include at least one of mp_ids or chemical_systems"
            )
