from sqlalchemy import select
from ..models import Value, SpecSite, Site


def values(db, s):
    fields = {
        v.field_name: v.field_value
        for v in db.scalars(select(Value).filter_by(spec_id=s.id).order_by(Value.id))
    }
    sites = db.execute(
        select(Site.code, SpecSite)
        .join(SpecSite)
        .filter(SpecSite.spec_id == s.id)
        .order_by(Site.code)
    ).all()
    fields["sites"] = [code for code, x in sites]
    fields["site_parameters"] = {
        code: {**x.process_params_json, **x.site_overrides_json} for code, x in sites
    }
    return fields


def store(db, s, data):
    for key, val in data.items():
        if key not in ("sites", "site_parameters"):
            db.add(
                Value(
                    spec_id=s.id,
                    field_name=key,
                    field_value=val,
                    unit={"net_weight_g": "g", "sodium_mg": "mg/serving"}.get(key),
                )
            )
    for code in sorted(set(data["sites"])):
        site = db.scalar(select(Site).filter_by(code=code, active=True))
        if not site:
            from fastapi import HTTPException

            raise HTTPException(422, "Unknown or inactive site")
        db.add(
            SpecSite(
                spec_id=s.id,
                site_id=site.id,
                process_params_json=data.get("site_parameters", {}).get(
                    code, {"line": code + "-A"}
                ),
                site_overrides_json={},
            )
        )


def rows(old, new, issues):
    result = []
    for key in dict.fromkeys([*new, *(i["field_name"] for i in issues)]):
        a = old.get(key)
        b = new.get(key)
        notes = [i for i in issues if i["field_name"] == key]
        kind = (
            "blocking"
            if any(i["severity"] == "blocking" for i in notes)
            else "review"
            if notes
            else "changed"
            if a != b
            else "unchanged"
        )
        result.append(
            dict(
                field=key,
                old_value=a,
                new_value=b,
                change_type=kind,
                rule_code=", ".join(dict.fromkeys(i["rule_code"] for i in notes)),
                message=" ".join(i["message"] for i in notes),
            )
        )
    return result
