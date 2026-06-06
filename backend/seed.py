"""
Seed the database with sample channels and 32 confirmed decisions.
Run once before testing: python seed.py
"""
from datetime import datetime, timedelta
from uuid import uuid4

from database import init_db, SessionLocal
from models import Channel, Decision

DECISIONS = [
    # ── Technical / Architecture ────────────────────────────────────────────
    {
        "decision_text": "We will use PostgreSQL as our primary database",
        "context": "Needed a relational database that supports ACID transactions for payment and order flows",
        "alternatives": ["MongoDB", "MySQL", "DynamoDB"],
        "rationale": "PostgreSQL has mature transaction support, strong community, and the team already knows it. MongoDB's document model wasn't a natural fit for our relational data.",
        "owner": "priya",
        "tags": ["technical", "database"],
        "confidence": 0.95,
        "days_ago": 60,
    },
    {
        "decision_text": "We will build a monolith for the MVP instead of microservices",
        "context": "Architecture planning for v1 with a 4-person team and 3-month runway",
        "alternatives": ["microservices", "serverless functions"],
        "rationale": "Microservices add operational complexity we can't afford at this stage. We can extract services later once domain boundaries are clearer.",
        "owner": "alex",
        "tags": ["technical", "architecture"],
        "confidence": 0.91,
        "days_ago": 58,
    },
    {
        "decision_text": "We will use REST over GraphQL for our public API",
        "context": "Designing the external API that third-party integrators will consume",
        "alternatives": ["GraphQL", "gRPC"],
        "rationale": "REST is simpler to document, cache, and debug. Our integrators are non-technical and GraphQL's learning curve isn't worth it for our use case.",
        "owner": "sam",
        "tags": ["technical", "api"],
        "confidence": 0.88,
        "days_ago": 55,
    },
    {
        "decision_text": "We will use Redis for application-level caching",
        "context": "Dashboard queries were hitting the DB on every page load, causing latency spikes",
        "alternatives": ["Memcached", "in-process LRU cache", "CDN edge caching"],
        "rationale": "Redis supports rich data structures, pub/sub for cache invalidation, and has managed offerings on all major clouds. Memcached is simpler but lacks the features we'll need.",
        "owner": "jordan",
        "tags": ["technical", "infrastructure", "performance"],
        "confidence": 0.93,
        "days_ago": 50,
    },
    {
        "decision_text": "We will use RabbitMQ for async job processing instead of Kafka",
        "context": "Need a message queue for background email sending, webhook delivery, and report generation",
        "alternatives": ["Kafka", "AWS SQS", "Celery with Redis"],
        "rationale": "RabbitMQ is easier to operate at our scale. Kafka is overkill — we don't need event sourcing or replay. AWS SQS couples us to AWS.",
        "owner": "priya",
        "tags": ["technical", "infrastructure"],
        "confidence": 0.87,
        "days_ago": 48,
    },
    {
        "decision_text": "We will use TypeScript for all new frontend and backend Node code",
        "context": "Multiple runtime bugs caused by type errors slipped into production",
        "alternatives": ["plain JavaScript", "Flow"],
        "rationale": "TypeScript catches a class of bugs at compile time that have been costing us debugging time. The migration cost is worth it. Flow has a smaller ecosystem.",
        "owner": "taylor",
        "tags": ["technical", "frontend", "process"],
        "confidence": 0.92,
        "days_ago": 45,
    },
    {
        "decision_text": "We will use Docker and docker-compose for local development environments",
        "context": "Onboarding new engineers was taking a full day due to environment setup issues",
        "alternatives": ["nix", "Vagrant", "manual local setup"],
        "rationale": "Docker gives us reproducible environments with minimal overhead. docker-compose is the simplest way to run multi-service stacks locally. Nix is too steep a learning curve.",
        "owner": "alex",
        "tags": ["devops", "developer-experience"],
        "confidence": 0.94,
        "days_ago": 42,
    },
    {
        "decision_text": "We will use Nginx as our reverse proxy and TLS termination point",
        "context": "Need a reliable edge layer to handle SSL, load balancing, and static file serving",
        "alternatives": ["Caddy", "AWS ALB", "Traefik"],
        "rationale": "Nginx is battle-tested and our ops team knows it. Caddy is simpler but lacks some tuning options we need. We'll move to ALB if we hit scale limits.",
        "owner": "sam",
        "tags": ["infrastructure", "devops"],
        "confidence": 0.89,
        "days_ago": 40,
    },
    # ── Frontend / UI ────────────────────────────────────────────────────────
    {
        "decision_text": "We will use React as our frontend framework",
        "context": "Choosing a UI framework for the main customer-facing web app",
        "alternatives": ["Vue", "Svelte", "Angular"],
        "rationale": "React has the largest ecosystem, best hiring pool, and the team already has React experience. Vue is a close second but React wins on library availability.",
        "owner": "taylor",
        "tags": ["frontend", "technical"],
        "confidence": 0.9,
        "days_ago": 59,
    },
    {
        "decision_text": "We will use Tailwind CSS over CSS-in-JS solutions",
        "context": "Choosing a styling approach for the component library",
        "alternatives": ["styled-components", "CSS modules", "plain SCSS"],
        "rationale": "Tailwind's utility-first approach removes the need to name things and keeps styles co-located with markup. styled-components adds runtime overhead we want to avoid.",
        "owner": "taylor",
        "tags": ["frontend", "ui"],
        "confidence": 0.85,
        "days_ago": 54,
    },
    {
        "decision_text": "We will design mobile-first and adapt upwards to desktop",
        "context": "65% of our signup traffic comes from mobile browsers",
        "alternatives": ["desktop-first", "separate mobile app"],
        "rationale": "Responsive mobile-first is faster to ship than a native app and covers our primary audience. We can add desktop-optimised layouts incrementally.",
        "owner": "morgan",
        "tags": ["frontend", "product", "mobile"],
        "confidence": 0.91,
        "days_ago": 52,
    },
    {
        "decision_text": "We will not implement server-side rendering for v1",
        "context": "Evaluating SSR vs SPA for initial launch",
        "alternatives": ["Next.js SSR", "Nuxt.js"],
        "rationale": "Our content is behind authentication so SEO is not a priority. SSR adds build and deployment complexity we can't justify at this stage.",
        "owner": "alex",
        "tags": ["frontend", "architecture"],
        "confidence": 0.86,
        "days_ago": 50,
    },
    {
        "decision_text": "We will use Figma as the single source of truth for design",
        "context": "Design and engineering were working from different versions of mockups",
        "alternatives": ["Sketch", "Adobe XD", "Zeplin"],
        "rationale": "Figma is web-based so everyone can access it without extra software. Dev mode gives engineers direct CSS values and asset exports.",
        "owner": "morgan",
        "tags": ["process", "design"],
        "confidence": 0.96,
        "days_ago": 47,
    },
    # ── Backend / API ────────────────────────────────────────────────────────
    {
        "decision_text": "We will use JWT with short-lived access tokens and refresh tokens for authentication",
        "context": "Designing the auth system for our API",
        "alternatives": ["server-side sessions", "OAuth-only", "opaque tokens"],
        "rationale": "JWTs are stateless so they scale horizontally without a shared session store. Short expiry (15 min) with refresh tokens balances security and UX.",
        "owner": "priya",
        "tags": ["security", "backend", "api"],
        "confidence": 0.9,
        "days_ago": 56,
    },
    {
        "decision_text": "We will version all API endpoints from day one under /api/v1/",
        "context": "Discussing whether to add versioning before we have external consumers",
        "alternatives": ["no versioning", "header-based versioning", "date-based versioning"],
        "rationale": "Adding versioning later requires coordinating with all existing consumers simultaneously. Doing it from day one costs almost nothing and avoids the pain.",
        "owner": "sam",
        "tags": ["api", "technical"],
        "confidence": 0.93,
        "days_ago": 55,
    },
    {
        "decision_text": "We will rate limit the API at 1000 requests per minute per user",
        "context": "After a bug in a customer's integration caused an accidental flood of requests",
        "alternatives": ["no rate limiting", "500 rpm", "per-plan limits only"],
        "rationale": "1000 rpm is generous enough not to affect legitimate use but protects us from runaway clients. We'll move to per-plan limits in v2.",
        "owner": "jordan",
        "tags": ["api", "infrastructure", "security"],
        "confidence": 0.88,
        "days_ago": 35,
    },
    {
        "decision_text": "We will use soft deletes for all user-generated content",
        "context": "Deciding how to handle record deletion for users and data",
        "alternatives": ["hard deletes", "archiving to a separate table"],
        "rationale": "Soft deletes give us an audit trail and allow accidental-deletion recovery. Hard deletes are irreversible and create foreign key issues.",
        "owner": "priya",
        "tags": ["backend", "database"],
        "confidence": 0.87,
        "days_ago": 38,
    },
    # ── Database ─────────────────────────────────────────────────────────────
    {
        "decision_text": "We will add a read replica once we exceed 10,000 daily active users",
        "context": "Planning database scaling strategy ahead of anticipated growth",
        "alternatives": ["add read replica now", "shard immediately", "wait until query latency degrades"],
        "rationale": "Adding a replica now is premature optimisation. 10k DAU is a concrete signal that the load justifies the cost and operational complexity.",
        "owner": "jordan",
        "tags": ["database", "infrastructure", "scaling"],
        "confidence": 0.84,
        "days_ago": 44,
    },
    {
        "decision_text": "We will use row-level security for multi-tenant data isolation",
        "context": "Architecture review for our B2B multi-tenant setup",
        "alternatives": ["separate schemas per tenant", "separate databases per tenant", "application-level filtering"],
        "rationale": "RLS keeps multi-tenancy enforced at the database layer, so a bug in application filtering can't leak cross-tenant data. Separate schemas are operationally heavy.",
        "owner": "priya",
        "tags": ["database", "security", "architecture"],
        "confidence": 0.92,
        "days_ago": 41,
    },
    {
        "decision_text": "We will use UUIDs as primary keys instead of auto-incrementing integers",
        "context": "Database schema design decision during initial setup",
        "alternatives": ["auto-increment integers", "NanoID", "ULID"],
        "rationale": "UUIDs can be generated client-side without a DB round-trip and don't expose record count. The slight index performance cost is acceptable at our scale.",
        "owner": "sam",
        "tags": ["database", "technical"],
        "confidence": 0.86,
        "days_ago": 62,
    },
    {
        "decision_text": "We will retain soft-deleted records for 30 days before permanent deletion",
        "context": "Deciding the data retention policy for deleted content",
        "alternatives": ["90 days", "7 days", "indefinite"],
        "rationale": "30 days covers the support window for accidental deletion complaints. Longer retention increases storage costs and GDPR complexity.",
        "owner": "morgan",
        "tags": ["database", "compliance", "product"],
        "confidence": 0.83,
        "days_ago": 36,
    },
    # ── DevOps / Infrastructure ──────────────────────────────────────────────
    {
        "decision_text": "We will host on AWS instead of GCP or Azure",
        "context": "Choosing a cloud provider for initial deployment",
        "alternatives": ["GCP", "Azure", "DigitalOcean"],
        "rationale": "AWS has the broadest managed service coverage and most of the team has prior AWS experience. We can reconsider if the cost profile changes significantly.",
        "owner": "alex",
        "tags": ["infrastructure", "devops"],
        "confidence": 0.88,
        "days_ago": 63,
    },
    {
        "decision_text": "We will use GitHub Actions for CI/CD pipelines",
        "context": "Setting up automated testing and deployment",
        "alternatives": ["CircleCI", "Jenkins", "GitLab CI"],
        "rationale": "GitHub Actions is integrated directly into our repo with no extra tooling. Free tier is sufficient for now and migration cost is low if we outgrow it.",
        "owner": "jordan",
        "tags": ["devops", "ci-cd"],
        "confidence": 0.95,
        "days_ago": 60,
    },
    {
        "decision_text": "We will deploy to AWS ECS instead of Kubernetes for the MVP",
        "context": "Choosing a container orchestration platform",
        "alternatives": ["EKS (Kubernetes)", "EC2 with manual orchestration", "Heroku"],
        "rationale": "ECS is operationally simpler than Kubernetes for a small team. We'll evaluate migration to EKS if we need more advanced scheduling or multi-cluster features.",
        "owner": "alex",
        "tags": ["infrastructure", "devops"],
        "confidence": 0.89,
        "days_ago": 58,
    },
    {
        "decision_text": "We will use blue-green deployments to achieve zero-downtime releases",
        "context": "Post-incident review after a 4-minute outage caused by a rolling deploy gone wrong",
        "alternatives": ["rolling deployments", "canary releases", "maintenance windows"],
        "rationale": "Blue-green gives us an instant rollback path. Canary is better for gradual rollout but adds complexity we don't need yet.",
        "owner": "sam",
        "tags": ["devops", "reliability"],
        "confidence": 0.91,
        "days_ago": 25,
    },
    # ── Security ─────────────────────────────────────────────────────────────
    {
        "decision_text": "We will use bcrypt for password hashing with a cost factor of 12",
        "context": "Implementing the user authentication system",
        "alternatives": ["SHA-256", "Argon2", "PBKDF2"],
        "rationale": "bcrypt is widely supported, has a tunable cost factor, and is a well-understood standard. Argon2 is technically superior but bcrypt is sufficient and has better library support.",
        "owner": "priya",
        "tags": ["security", "backend"],
        "confidence": 0.94,
        "days_ago": 61,
    },
    {
        "decision_text": "We will enforce HTTPS everywhere and reject plain HTTP connections",
        "context": "Security hardening before public launch",
        "alternatives": ["HTTP with optional upgrade", "HTTP for internal traffic only"],
        "rationale": "There is no valid reason to allow unencrypted traffic in 2024. Mixed content and accidental HTTP requests are a liability.",
        "owner": "sam",
        "tags": ["security", "infrastructure"],
        "confidence": 0.98,
        "days_ago": 55,
    },
    {
        "decision_text": "We will require two-factor authentication for all admin and engineer accounts",
        "context": "Access control policy review following an industry breach involving stolen credentials",
        "alternatives": ["optional 2FA", "hardware keys only", "SSO-only"],
        "rationale": "Mandatory 2FA for privileged accounts is the single highest-ROI security control. SSO-only would leave us dependent on the SSO provider's security posture.",
        "owner": "morgan",
        "tags": ["security", "process"],
        "confidence": 0.97,
        "days_ago": 30,
    },
    # ── Process / Team ────────────────────────────────────────────────────────
    {
        "decision_text": "We will run two-week sprints",
        "context": "Deciding on iteration cadence during team kick-off",
        "alternatives": ["one-week sprints", "three-week sprints", "continuous flow with no sprints"],
        "rationale": "Two weeks gives enough time to complete meaningful features while staying responsive to feedback. One-week sprints create too much ceremony overhead for a small team.",
        "owner": "morgan",
        "tags": ["process", "team"],
        "confidence": 0.88,
        "days_ago": 65,
    },
    {
        "decision_text": "We will use feature flags for all user-facing feature rollouts",
        "context": "Planning the rollout strategy for a major new feature after a bad deploy last quarter",
        "alternatives": ["all-or-nothing deploys", "canary by user segment", "beta list"],
        "rationale": "Feature flags decouple deploy from release, letting us ship code without exposing users and roll back without a redeploy. The flag overhead is worth the control.",
        "owner": "alex",
        "tags": ["process", "devops", "reliability"],
        "confidence": 0.92,
        "days_ago": 28,
    },
    {
        "decision_text": "We will require a four-eyes review for any change to the production environment",
        "context": "Post-incident review after a misconfigured environment variable caused a data issue",
        "alternatives": ["single-approval for hotfixes", "time-delayed changes only", "no change control"],
        "rationale": "Four-eyes catches configuration errors before they cause incidents. Hotfix exceptions create a pressure valve that undermines the policy.",
        "owner": "jordan",
        "tags": ["process", "security", "devops"],
        "confidence": 0.93,
        "days_ago": 20,
    },
    {
        "decision_text": "We will hold a weekly 30-minute architecture review meeting",
        "context": "Addressing growing inconsistency in technical decisions being made in isolation across the team",
        "alternatives": ["async architecture RFC process", "ad-hoc reviews only", "monthly review"],
        "rationale": "Weekly sync keeps architectural drift in check without the overhead of a formal RFC process at this stage. We'll move to async RFCs when the team grows past 8 engineers.",
        "owner": "alex",
        "tags": ["process", "architecture", "team"],
        "confidence": 0.86,
        "days_ago": 15,
    },
]


def seed():
    init_db()
    db = SessionLocal()

    try:
        channel = db.query(Channel).filter(Channel.name == "engineering-general").first()
        if not channel:
            channel = Channel(id=str(uuid4()), name="engineering-general")
            db.add(channel)
            db.commit()
            db.refresh(channel)
            print(f"Created channel: {channel.name} ({channel.id})")
        else:
            print(f"Channel already exists: {channel.name} ({channel.id})")

        existing = db.query(Decision).filter(Decision.channel_id == channel.id).count()
        if existing > 0:
            print(f"Channel already has {existing} decisions — skipping seed.")
            return

        now = datetime.utcnow()
        for d in DECISIONS:
            days_ago = d.pop("days_ago")
            created = now - timedelta(days=days_ago)
            decision = Decision(
                id=str(uuid4()),
                channel_id=channel.id,
                status="confirmed",
                confirmed_at=created,
                created_at=created,
                source_messages=[],
                **d,
            )
            db.add(decision)

        db.commit()
        print(f"Seeded {len(DECISIONS)} decisions into '{channel.name}'.")
        print(f"\nChannel ID (use this in the UI): {channel.id}")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
