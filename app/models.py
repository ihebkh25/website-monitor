from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.scan import ScanResult


class Base(DeclarativeBase):
    pass


class Website(Base):
    __tablename__ = "websites"

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(2048), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Check(Base):
    __tablename__ = "checks"
    # (website_id, id) covers both "history of one site" and "latest check per site"
    __table_args__ = (Index("ix_checks_website_id_id", "website_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    website_id: Mapped[int] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # tls_valid is None when the url got rejected and nothing ran
    tls_valid: Mapped[bool | None]
    tls_days_left: Mapped[int | None]
    tls_error: Mapped[str | None] = mapped_column(Text)
    # status_code is None when the page could not be loaded
    status_code: Mapped[int | None]
    hsts: Mapped[str | None] = mapped_column(Text)
    csp: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)

    @classmethod
    def from_scan(cls, website_id: int, r: ScanResult) -> "Check":
        tls, h = r.tls, r.headers
        return cls(
            website_id=website_id,
            tls_valid=tls and tls.valid,
            tls_days_left=tls and tls.days_left,
            tls_error=tls and tls.error,
            status_code=h and h.status_code,
            hsts=h and h.found["strict-transport-security"],
            csp=h and h.found["content-security-policy"],
            error=r.error or r.headers_error,
        )
