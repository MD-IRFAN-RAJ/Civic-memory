"""generalized knowledge model

Revision ID: 20260705_0001
Revises:
Create Date: 2026-07-05

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260705_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_organizations_id", "organizations", ["id"], unique=False)
    op.create_index("ix_organizations_name", "organizations", ["name"], unique=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_id", "users", ["id"], unique=False)
    op.create_index("ix_users_organization_id", "users", ["organization_id"], unique=False)
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    op.create_table(
        "community_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("uploaded_by_user_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_path", sa.String(length=512), nullable=False),
        sa.Column("storage_url", sa.String(length=1024), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("record_date", sa.Date(), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_community_records_created_at", "community_records", ["created_at"], unique=False)
    op.create_index("ix_community_records_id", "community_records", ["id"], unique=False)
    op.create_index("ix_community_records_is_public", "community_records", ["is_public"], unique=False)
    op.create_index("ix_community_records_org_created", "community_records", ["organization_id", "created_at"], unique=False)
    op.create_index("ix_community_records_organization_id", "community_records", ["organization_id"], unique=False)
    op.create_index("ix_community_records_uploaded_by_user_id", "community_records", ["uploaded_by_user_id"], unique=False)

    op.create_table(
        "knowledge_objects",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("community_record_id", sa.Integer(), nullable=False),
        sa.Column("object_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("stakeholders", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("source_snippet", sa.Text(), nullable=False),
        sa.Column("is_public", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["community_record_id"], ["community_records.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_objects_community_record_id", "knowledge_objects", ["community_record_id"], unique=False)
    op.create_index("ix_knowledge_objects_id", "knowledge_objects", ["id"], unique=False)
    op.create_index("ix_knowledge_objects_is_public", "knowledge_objects", ["is_public"], unique=False)
    op.create_index("ix_knowledge_objects_object_type", "knowledge_objects", ["object_type"], unique=False)
    op.create_index("ix_knowledge_objects_organization_id", "knowledge_objects", ["organization_id"], unique=False)
    op.create_index("ix_knowledge_objects_org_created", "knowledge_objects", ["organization_id", "created_at"], unique=False)
    op.create_index("ix_knowledge_objects_public_date", "knowledge_objects", ["is_public", "event_date"], unique=False)
    op.create_index("ix_knowledge_objects_type_status", "knowledge_objects", ["object_type", "status"], unique=False)

    op.create_table(
        "insights",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("citations", sa.JSON(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_insights_id", "insights", ["id"], unique=False)
    op.create_index("ix_insights_org_created", "insights", ["organization_id", "created_at"], unique=False)
    op.create_index("ix_insights_organization_id", "insights", ["organization_id"], unique=False)
    op.create_index("ix_insights_created_by_user_id", "insights", ["created_by_user_id"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=128), nullable=True),
        sa.Column("request_id", sa.String(length=128), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_id", "audit_logs", ["id"], unique=False)
    op.create_index("ix_audit_logs_org_created", "audit_logs", ["organization_id", "created_at"], unique=False)
    op.create_index("ix_audit_logs_resource", "audit_logs", ["resource_type", "resource_id"], unique=False)
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"], unique=False)
    op.create_index("ix_audit_logs_organization_id", "audit_logs", ["organization_id"], unique=False)
    op.create_index("ix_audit_logs_request_id", "audit_logs", ["request_id"], unique=False)
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"], unique=False)

    op.create_table(
        "embeddings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("community_record_id", sa.Integer(), nullable=True),
        sa.Column("knowledge_object_id", sa.Integer(), nullable=True),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("embedding_vector", sa.JSON(), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["community_record_id"], ["community_records.id"]),
        sa.ForeignKeyConstraint(["knowledge_object_id"], ["knowledge_objects.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_embeddings_id", "embeddings", ["id"], unique=False)
    op.create_index("ix_embeddings_community_record_id", "embeddings", ["community_record_id"], unique=False)
    op.create_index("ix_embeddings_knowledge_object_id", "embeddings", ["knowledge_object_id"], unique=False)
    op.create_index("ix_embeddings_organization_id", "embeddings", ["organization_id"], unique=False)
    op.create_index("ix_embeddings_object_chunk", "embeddings", ["knowledge_object_id", "chunk_index"], unique=False)
    op.create_index("ix_embeddings_record_chunk", "embeddings", ["community_record_id", "chunk_index"], unique=False)

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE INDEX IF NOT EXISTS ix_knowledge_objects_title_tsv ON knowledge_objects USING gin (to_tsvector('english', coalesce(title, '') || ' ' || coalesce(summary, '')))")
        op.execute("CREATE INDEX IF NOT EXISTS ix_community_records_text_tsv ON community_records USING gin (to_tsvector('english', coalesce(extracted_text, '')))")


def downgrade() -> None:
    op.drop_table("embeddings")
    op.drop_table("audit_logs")
    op.drop_table("insights")
    op.drop_table("knowledge_objects")
    op.drop_table("community_records")
    op.drop_table("users")
    op.drop_table("organizations")
