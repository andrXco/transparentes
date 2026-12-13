"""Transactional store. SQLite for a laptop, PostgreSQL for the multi-user stack."""
import os
import secrets
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    text,
)

BASE = Path(__file__).resolve().parent.parent
CENU_BASELINE = BASE / "data" / "processed" / "cenu-2024.json"
meta = MetaData()


def key():
    return Column("id", String(64), primary_key=True)


def link(name, target, nullable=False):
    return Column(name, String(64), ForeignKey(f"{target}.id"), nullable=nullable)


def field(name, nullable=False):
    return Column(name, Text, nullable=nullable)


def number(name, nullable=False):
    return Column(name, Integer, nullable=nullable)


def cop(name):
    return Column(name, BigInteger, nullable=False)


institutions = Table("institutions", meta, key(), field("name"), field("kind"))
programs = Table("programs", meta, key(), link("institution_id", "institutions"),
                 field("eligibility"), cop("budget"), cop("reserved"),
                 CheckConstraint("reserved >= 0 AND reserved <= budget"))
zones = Table("zones", meta, key(), field("divipola"), field("name"), field("geometry"))
sources = Table("evidence_sources", meta, key(), field("publisher"), field("url"),
                field("retrieved_at"), field("content_hash"))
beneficiaries = Table("beneficiaries", meta, key(),
                      Column("identity_token", String(64), nullable=False, unique=True),
                      field("verification_status"))
units = Table("economic_units", meta, key(), link("beneficiary_id", "beneficiaries"),
              link("zone_id", "zones"), field("sector"), field("ciiu"),
              UniqueConstraint("beneficiary_id"))  # One unit per synthetic profile in this pilot.
observations = Table("observations", meta, key(), link("unit_id", "economic_units"),
                     link("source_id", "evidence_sources"), field("observed_at"), field("method"),
                     UniqueConstraint("unit_id", "source_id"))
damage = Table("damage_assessments", meta, key(), link("unit_id", "economic_units"),
               field("episode"), field("loss"), cop("estimated_loss"), number("damage"),
               number("vulnerability"), number("criticality"), number("unmet"), field("evidence"))
claims = Table("aid_claims", meta, key(), link("unit_id", "economic_units"),
               link("program_id", "programs"), link("damage_id", "damage_assessments"),
               field("status"), field("channel"), field("created_at"), field("updated_at"),
               number("priority_tenths"), number("evidence_score"), number("risk"),
               link("related_id", "aid_claims", True), number("version"),
               CheckConstraint("priority_tenths BETWEEN 0 AND 1000"),
               CheckConstraint("risk BETWEEN 0 AND 100 AND evidence_score BETWEEN 0 AND 100"))
# A full reservation per unit, episode and type of loss, independent of who pays.
allocations = Table("allocations", meta, key(), link("claim_id", "aid_claims"),
                    link("unit_id", "economic_units"), field("episode"), field("loss"),
                    cop("amount"), field("channel"), field("reason"), field("created_at"),
                    UniqueConstraint("claim_id"), UniqueConstraint("unit_id", "episode", "loss"),
                    CheckConstraint("amount > 0"))
payments = Table("payment_events", meta, key(), link("allocation_id", "allocations"),
                 field("provider_token"), field("status"), cop("amount"), field("at"),
                 UniqueConstraint("provider_token"))
receipts = Table("receipts", meta, key(), link("claim_id", "aid_claims"), field("verified_at"),
                 field("confirmation"), field("digest"), UniqueConstraint("claim_id"))
alerts = Table("integrity_alerts", meta, key(), link("claim_id", "aid_claims"), field("kind"),
               number("score"), field("model_version"), field("review_status"), field("at"))
impacts = Table("impact_observations", meta, key(), link("unit_id", "economic_units"),
                link("claim_id", "aid_claims"), number("day"), field("operating"),
                number("jobs"), field("revenue"), field("needs"), field("at"),
                UniqueConstraint("claim_id", "day"))
audit = Table("audit_events", meta, key(), link("claim_id", "aid_claims"), number("sequence"),
              field("actor"), field("action"), field("at"), field("reason"), field("payload"),
              field("previous"), field("digest"), UniqueConstraint("claim_id", "sequence"))
requests = Table("request_keys", meta, key(), field("payload_hash"), field("response"), field("created_at"))


def make_engine(url=None):
    url = url or os.getenv("DATABASE_URL") or f"sqlite:///{BASE}/.local/demo.sqlite"
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    opts = {"timeout": 20, "check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=opts, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def configure(dbapi, _):
            dbapi.execute("PRAGMA foreign_keys=ON")
            dbapi.execute("PRAGMA journal_mode=WAL")
    return engine


@contextmanager
def write(engine):
    """Serialize demo writes, including idempotency and budget checks, across workers."""
    with engine.connect() as conn:
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        else:
            conn.execute(text("SELECT pg_advisory_xact_lock(760016600117001)"))
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def secret():
    value = os.getenv("MATCH_SECRET")
    if value:
        if len(value.encode()) < 32:
            raise ValueError("MATCH_SECRET must contain at least 32 bytes")
        return value.encode()
    folder = BASE / ".local"
    folder.mkdir(exist_ok=True)
    path = folder / "match.key"
    try:
        with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
            f.write(secrets.token_bytes(32))
    except FileExistsError:
        pass
    result = path.read_bytes()
    if len(result) != 32:
        raise ValueError("Invalid demo key file")
    return result
