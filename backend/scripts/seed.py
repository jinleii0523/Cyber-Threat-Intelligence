"""Seed the local database with roles, demo users, feeds, indicators, events and incidents.

Idempotent: safe to re-run. Usage: `python -m scripts.seed`
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.enums import ALL_ROLES
from app.models.incidents import Incident, IncidentTimeline, SecurityEvent
from app.models.indicators import AttackTechnique, Feed, Indicator, Tag
from app.models.users import Permission, Role, User
from app.services.ingestion import ingest_records, synthetic_records

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("seed")

PERMISSIONS = [
    ("indicators:read", "View indicators"),
    ("indicators:write", "Create/update indicators"),
    ("indicators:delete", "Delete indicators"),
    ("feeds:read", "View feeds"),
    ("feeds:write", "Poll/toggle feeds"),
    ("alerts:read", "View alerts"),
    ("alerts:write", "Update alerts"),
    ("incidents:read", "View incidents"),
    ("incidents:write", "Create/update incidents"),
    ("reports:read", "View reports"),
    ("reports:write", "Generate reports"),
    ("export:read", "Export STIX/CSV"),
    ("admin:users", "Manage users"),
]

ROLE_PERMISSIONS = {
    "Administrator": [p[0] for p in PERMISSIONS],
    "Security Engineer": [
        "indicators:read",
        "indicators:write",
        "feeds:read",
        "feeds:write",
        "alerts:read",
        "alerts:write",
        "incidents:read",
        "incidents:write",
        "reports:read",
        "reports:write",
        "export:read",
    ],
    "Incident Responder": [
        "indicators:read",
        "alerts:read",
        "alerts:write",
        "incidents:read",
        "incidents:write",
        "reports:read",
        "reports:write",
        "export:read",
    ],
    "Threat Hunter": [
        "indicators:read",
        "indicators:write",
        "alerts:read",
        "incidents:read",
        "reports:read",
        "export:read",
    ],
    "SOC Analyst": ["indicators:read", "alerts:read", "alerts:write", "incidents:read"],
    "Executive": ["indicators:read", "reports:read"],
}

DEMO_USERS = [
    ("admin@threatlens.io", "Admin123!", "Ada Admin", "Administrator"),
    ("engineer@threatlens.io", "Engineer123!", "Eve Engineer", "Security Engineer"),
    ("responder@threatlens.io", "Responder123!", "Rita Responder", "Incident Responder"),
    ("hunter@threatlens.io", "Hunter123!", "Hank Hunter", "Threat Hunter"),
    ("analyst@threatlens.io", "Analyst123!", "Sam Analyst", "SOC Analyst"),
    ("executive@threatlens.io", "Executive123!", "Erin Executive", "Executive"),
]

FEEDS = [
    {
        "name": "AlienVault OTX",
        "feed_type": "otx",
        "url": "https://otx.alienvault.com/api/v1/pulses/subscribed",
        "api_key_env": "OTX_API_KEY",
        "auth_header": False,
        "interval_minutes": 15,
    },
    {
        "name": "AbuseIPDB",
        "feed_type": "abuseipdb",
        "url": "https://api.abuseipdb.com/api/v2/blacklist",
        "api_key_env": "ABUSEIPDB_API_KEY",
        "auth_header": False,
        "interval_minutes": 15,
    },
    {
        "name": "URLhaus",
        "feed_type": "urlhaus",
        "url": "https://urlhaus-api.abuse.ch/v1/urls/recent/",
        "api_key_env": "ABUSECH_AUTH_KEY",
        "auth_header": True,
        "interval_minutes": 15,
    },
    {
        "name": "MalwareBazaar",
        "feed_type": "malwarebazaar",
        "url": "https://mb-api.abuse.ch/api/v1/",
        "api_key_env": "ABUSECH_AUTH_KEY",
        "auth_header": True,
        "interval_minutes": 30,
    },
    {
        "name": "ThreatFox",
        "feed_type": "threatfox",
        "url": "https://threatfox-api.abuse.ch/api/v1/",
        "api_key_env": "ABUSECH_AUTH_KEY",
        "auth_header": True,
        "interval_minutes": 15,
    },
    {
        "name": "Feodo Tracker",
        "feed_type": "feodo",
        "url": "https://feodotracker.abuse.ch/downloads/ipblocklist.json",
        "api_key_env": "ABUSECH_AUTH_KEY",
        "auth_header": True,
        "interval_minutes": 30,
    },
]

ATTACK_TECHNIQUES = [
    ("T1071", "Application Layer Protocol", "command-and-control"),
    ("T1566", "Phishing", "initial-access"),
    ("T1588", "Obtain Capabilities", "resource-development"),
    ("T1105", "Ingress Tool Transfer", "command-and-control"),
    ("T1204", "User Execution", "execution"),
]


def _get_or_create(db, model, defaults: dict | None = None, **kwargs):
    obj = db.scalar(select(model).filter_by(**kwargs))
    if obj is not None:
        return obj, False
    params = {**kwargs, **(defaults or {})}
    obj = model(**params)
    db.add(obj)
    db.flush()
    return obj, True


def seed() -> dict:
    db = SessionLocal()
    try:
        # --- permissions & roles ---
        permissions = {}
        for name, description in PERMISSIONS:
            perm, _ = _get_or_create(
                db, Permission, name=name, defaults={"description": description}
            )
            permissions[name] = perm
        db.flush()

        roles = {}
        for role_name in ALL_ROLES:
            role, _ = _get_or_create(
                db, Role, name=role_name, defaults={"description": f"{role_name} role"}
            )
            role.permissions = [permissions[p] for p in ROLE_PERMISSIONS[role_name]]
            roles[role_name] = role
        db.flush()

        # --- demo users (one per role) ---
        for email, password, full_name, role_name in DEMO_USERS:
            user, _ = _get_or_create(
                db,
                User,
                email=email,
                defaults={
                    "hashed_password": hash_password(password),
                    "full_name": full_name,
                    "is_active": True,
                },
            )
            user.roles = [roles[role_name]]
        db.flush()

        # --- feeds ---
        feeds = []
        for spec in FEEDS:
            feed, _ = _get_or_create(db, Feed, name=spec["name"], defaults=spec)
            feeds.append(feed)
        db.commit()

        # --- demo indicators through the real ingest pipeline ---
        totals = {"received": 0, "created": 0, "merged": 0, "alerts": 0, "errors": 0}
        for feed in feeds:
            stats = ingest_records(db, feed, synthetic_records(feed, count=40))
            for key in totals:
                totals[key] += stats.get(key, 0)
        logger.info("demo ingestion: %s", totals)

        # --- ATT&CK techniques + tags on the top indicators ---
        techniques = []
        for technique_id, name, tactic in ATTACK_TECHNIQUES:
            tech, _ = _get_or_create(
                db,
                AttackTechnique,
                technique_id=technique_id,
                defaults={"name": name, "tactic": tactic},
            )
            techniques.append(tech)
        top = db.scalars(
            select(Indicator).order_by(Indicator.severity_score.desc()).limit(20)
        ).all()
        for i, indicator in enumerate(top):
            indicator.attack_techniques = [techniques[i % len(techniques)]]
            tag, _ = _get_or_create(db, Tag, name=["malware", "c2", "phishing", "scanner"][i % 4])
            if tag not in indicator.tags:
                indicator.tags.append(tag)

        # --- security events for correlation ---
        ip_indicators = [i for i in top if i.type == "ip"][:5]
        for i, indicator in enumerate(ip_indicators):
            exists = db.scalar(
                select(SecurityEvent).where(SecurityEvent.source_ip == indicator.value).limit(1)
            )
            if exists:
                continue
            db.add(
                SecurityEvent(
                    event_type="firewall.deny",
                    source_ip=indicator.value,
                    destination_ip="10.0.0.10",
                    hostname=f"ws-{i + 1}.corp.local",
                    username=f"user{i + 1}",
                    raw_data={"rule": "block-outbound"},
                    occurred_at=datetime.now(UTC) - timedelta(hours=i),
                )
            )
        db.flush()

        # --- demo incidents ---
        admin = db.scalar(select(User).where(User.email == "admin@threatlens.io"))
        for title, severity in [
            ("Suspicious C2 beaconing", "critical"),
            ("Phishing wave against finance", "high"),
        ]:
            incident, created = _get_or_create(
                db,
                Incident,
                title=title,
                defaults={
                    "description": f"Demo incident: {title}",
                    "severity": severity,
                    "status": "investigating",
                    "created_by": admin.id if admin else None,
                },
            )
            if created:
                db.add(
                    IncidentTimeline(
                        incident_id=incident.id,
                        entry_type="note",
                        content="Auto-created by seed script",
                        actor_id=admin.id if admin else None,
                    )
                )
        db.commit()

        summary = {
            "roles": len(roles),
            "users": len(DEMO_USERS),
            "feeds": len(feeds),
            "indicators": db.scalar(select(Indicator.id).limit(1)) is not None
            and db.query(Indicator).count(),
        }
        logger.info("seed complete: %s", summary)
        logger.info(
            "demo logins: admin@threatlens.io / Admin123! · analyst@threatlens.io / Analyst123! "
            "· executive@threatlens.io / Executive123!"
        )
        return summary
    finally:
        db.close()


if __name__ == "__main__":
    seed()
