"""Content service: seeds and serves blog/FAQ/pricing/features/docs/about from
the DB (ContentBlock rows) so the frontend renders whatever the API returns."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.db.models import ContentBlock
from app.services.content.seed_content import (
    ABOUT_MD,
    BLOG_POSTS,
    DOCS_MD,
    FAQS,
    FEATURES,
    PRIVACY_MD,
    PRICING,
    TERMS_MD,
)

SEEDS: list[dict] = [
    {"slug": "blog", "kind": "blog_list", "title": "Blog", "meta": json.dumps(BLOG_POSTS)},
    {"slug": "faq", "kind": "faq_list", "title": "FAQ", "meta": json.dumps(FAQS)},
    {"slug": "pricing", "kind": "pricing_list", "title": "Pricing", "meta": json.dumps(PRICING)},
    {"slug": "features", "kind": "feature_list", "title": "Features", "meta": json.dumps(FEATURES)},
    {"slug": "docs", "kind": "markdown", "title": "Docs", "body_md": DOCS_MD},
    {"slug": "about", "kind": "markdown", "title": "About", "body_md": ABOUT_MD},
    {"slug": "privacy", "kind": "markdown", "title": "Privacy Policy", "body_md": PRIVACY_MD},
    {"slug": "terms", "kind": "markdown", "title": "Terms of Service", "body_md": TERMS_MD},
]


def seed_if_empty(db: Session) -> int:
    created = 0
    for seed in SEEDS:
        existing = db.query(ContentBlock).filter(ContentBlock.slug == seed["slug"]).first()
        if existing:
            continue
        db.add(
            ContentBlock(
                slug=seed["slug"],
                kind=seed["kind"],
                title=seed.get("title", seed["slug"]),
                body_md=seed.get("body_md"),
                meta_json=json.loads(seed["meta"]) if seed.get("meta") else None,
            )
        )
        created += 1
    return created


def get_block(db: Session, slug: str) -> ContentBlock | None:
    return db.query(ContentBlock).filter(ContentBlock.slug == slug).first()


def all_blocks(db: Session) -> list[ContentBlock]:
    return db.query(ContentBlock).all()


def upsert_block(db, slug: str, kind: str, title: str, body_md: str) -> ContentBlock:
    """Create or update a content block — used by the literature scout."""
    from datetime import datetime, timezone

    block = get_block(db, slug)
    if block:
        block.title = title[:200]
        block.body_md = body_md
        block.kind = kind
        block.updated_at = datetime.now(timezone.utc)
    else:
        block = ContentBlock(slug=slug[:60], kind=kind, title=title[:200], body_md=body_md)
        db.add(block)
    db.add(block)
    return block
