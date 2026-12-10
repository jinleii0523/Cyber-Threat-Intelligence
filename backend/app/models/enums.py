from enum import StrEnum


class IndicatorType(StrEnum):
    IP = "ip"
    DOMAIN = "domain"
    URL = "url"
    HASH = "hash"
    EMAIL = "email"
    CVE = "cve"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class IncidentStatus(StrEnum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    CONTAINED = "contained"
    CLOSED = "closed"


class ReportStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


ROLE_ADMIN = "Administrator"
ROLE_SECURITY_ENGINEER = "Security Engineer"
ROLE_INCIDENT_RESPONDER = "Incident Responder"
ROLE_THREAT_HUNTER = "Threat Hunter"
ROLE_SOC_ANALYST = "SOC Analyst"
ROLE_EXECUTIVE = "Executive"

ALL_ROLES = [
    ROLE_ADMIN,
    ROLE_SECURITY_ENGINEER,
    ROLE_INCIDENT_RESPONDER,
    ROLE_THREAT_HUNTER,
    ROLE_SOC_ANALYST,
    ROLE_EXECUTIVE,
]
