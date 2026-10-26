"""Apply an explicit clinic profile to its tenant, without DDL or patient changes."""

import argparse
import hashlib
import json
import string
import sys
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class ClinicFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=160)
    assistant_name: str = Field(min_length=1, max_length=80)
    timezone: str
    language: str = Field(min_length=2, max_length=16)
    appointment_duration_minutes: int = Field(strict=True, ge=5, le=480)
    contact_email: str = Field(min_length=3, max_length=255)
    appointments_require_confirmation: bool
    initial_greeting: str = Field(min_length=1)
    appointment_farewell: str = Field(min_length=1)
    phone_appointment_farewell: str = Field(min_length=1)
    sms_appointment_template: str
    sms_cancellation_message: str
    whatsapp_appointment_template: str


class WeeklySchedule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    weekdays: list[int] = Field(min_length=1, max_length=7)
    intervals: list[tuple[time, time]] = Field(min_length=1)

    @model_validator(mode="after")
    def check_intervals(self):
        if len(set(self.weekdays)) != len(self.weekdays) or any(
            day not in range(7) for day in self.weekdays
        ):
            raise ValueError("Weekdays must be unique integers from 0 to 6")
        ordered = sorted(self.intervals)
        if any(start >= end for start, end in ordered) or any(
            previous[1] > current[0] for previous, current in zip(ordered, ordered[1:])
        ):
            raise ValueError(
                "Profile intervals must be ordered, disjoint daytime spans"
            )
        return self


class Resource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str
    path: str


class ClinicProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    clinic_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    clinic: ClinicFields
    weekly_schedule: WeeklySchedule
    resources: list[Resource] = Field(min_length=1)


def validate_profile(data, assets_dir):
    profile = ClinicProfile.model_validate(data)
    ZoneInfo(profile.clinic.timezone)
    root = Path(assets_dir).resolve(strict=True)
    resources = []
    prompt_count = 0
    seen = set()
    allowed_fields = {
        "clinic_name",
        "assistant_name",
        "current_datetime",
        "weekday",
        "schedule_context",
        "documents_context",
        "specific_instructions",
    }
    for resource in profile.resources:
        if resource.type not in {
            "system_prompt",
            "clinic_instructions",
            "context_document",
        }:
            raise ValueError(
                "Profile resources must be Markdown context or instructions"
            )
        path = Path(resource.path)
        target = (root / path).resolve(strict=True)
        if (
            path.is_absolute()
            or not target.is_relative_to(root)
            or target.suffix != ".md"
        ):
            raise ValueError(
                "Resource must be a relative Markdown file inside assets_dir"
            )
        if resource.path in seen:
            raise ValueError("Duplicate profile resource")
        seen.add(resource.path)
        raw = target.read_bytes()
        content = raw.decode("utf-8")
        if not content.strip():
            raise ValueError("Resource cannot be empty")
        if resource.type == "system_prompt":
            prompt_count += 1
            for _, field, spec, conversion in string.Formatter().parse(content):
                if field is not None and (
                    field not in allowed_fields or spec or conversion
                ):
                    raise ValueError("Invalid system prompt placeholder")
        resources.append((resource, hashlib.sha256(raw).hexdigest()))
    if prompt_count != 1:
        raise ValueError("Exactly one system prompt required")
    return profile, resources


def configure(data, assets_dir):
    from sqlalchemy import delete, select
    from alchify_clinics.config import Config
    from alchify_clinics.database.engine import get_db_session
    from alchify_clinics.database.models import (
        Clinic,
        ClinicResource,
        ClinicSchedulePeriod,
    )

    profile, resources = validate_profile(data, assets_dir)
    if profile.clinic_id != Config.CLINIC_ID:
        raise ValueError("Profile clinic_id must match the configured CLINIC_ID")
    with get_db_session() as db:
        clinic = db.scalar(
            select(Clinic).where(Clinic.id == Config.CLINIC_ID).with_for_update()
        )
        if clinic is None:
            raise ValueError("Run bootstrap_clinic.py for this tenant first")
        for key, value in profile.clinic.model_dump().items():
            setattr(clinic, key, value)
        # Explicit profile application replaces only weekly spans and resource entries.
        # Existing appointments, users and date exceptions are preserved.
        db.execute(
            delete(ClinicSchedulePeriod).where(
                ClinicSchedulePeriod.clinic_id == clinic.id
            )
        )
        db.execute(delete(ClinicResource).where(ClinicResource.clinic_id == clinic.id))
        for weekday in profile.weekly_schedule.weekdays:
            for kind in ("opening", "appointments"):
                for start, end in profile.weekly_schedule.intervals:
                    db.add(
                        ClinicSchedulePeriod(
                            clinic_id=clinic.id,
                            weekday=weekday,
                            period_type=kind,
                            start_time=start,
                            end_time=end,
                        )
                    )
        for order, (resource, checksum) in enumerate(resources):
            db.add(
                ClinicResource(
                    clinic_id=clinic.id,
                    resource_type=resource.type,
                    object_path=resource.path,
                    sha256=checksum,
                    content_type="text/markdown",
                    sort_order=order,
                    required=True,
                    enabled=True,
                )
            )
    print(f"Profile applied: {profile.clinic_id}; {len(resources)} verified resources")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--assets-dir", required=True, type=Path)
    args = parser.parse_args()
    configure(json.loads(args.profile.read_text(encoding="utf-8")), args.assets_dir)
