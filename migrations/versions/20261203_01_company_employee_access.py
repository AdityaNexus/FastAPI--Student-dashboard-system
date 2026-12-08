"""Add company roles and employee profile tables."""

from alembic import op
import sqlalchemy as sa


revision = "20261203_01"
down_revision = None
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def upgrade() -> None:
    inspector = _inspector()
    tables = set(inspector.get_table_names())

    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("username", sa.String(50), nullable=False),
            sa.Column("email", sa.String(254), nullable=True),
            sa.Column("full_name", sa.String(100), nullable=True),
            sa.Column("hashed_password", sa.String(512), nullable=False),
            sa.Column(
                "disabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
            sa.Column(
                "role",
                sa.String(20),
                nullable=False,
                server_default="employee",
            ),
            sa.UniqueConstraint("username"),
            sa.UniqueConstraint("email"),
            sa.CheckConstraint(
                "role IN ('employee', 'admin', 'ceo')",
                name="ck_users_role",
            ),
        )
        op.create_index("ix_users_username", "users", ["username"], unique=True)
    else:
        user_columns = {column["name"] for column in _inspector().get_columns("users")}
        if "role" not in user_columns:
            op.add_column(
                "users",
                sa.Column(
                    "role",
                    sa.String(20),
                    nullable=False,
                    server_default="employee",
                ),
            )

        user_constraints = {
            constraint["name"]
            for constraint in _inspector().get_check_constraints("users")
        }
        if "ck_users_role" not in user_constraints:
            with op.batch_alter_table("users") as batch_op:
                batch_op.create_check_constraint(
                    "ck_users_role",
                    "role IN ('employee', 'admin', 'ceo')",
                )

    tables = set(_inspector().get_table_names())
    if "employee_profiles" not in tables:
        op.create_table(
            "employee_profiles",
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column("job_title", sa.String(100), nullable=False),
            sa.Column("department", sa.String(100), nullable=False),
            sa.Column("work_phone", sa.String(30), nullable=True),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column(
                "manager_user_id",
                sa.Integer(),
                sa.ForeignKey(
                    "employee_profiles.user_id",
                    ondelete="SET NULL",
                ),
                nullable=True,
            ),
            sa.Column("work_location", sa.String(100), nullable=False),
        )

    tables = set(_inspector().get_table_names())
    if "employee_skills" not in tables:
        op.create_table(
            "employee_skills",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "employee_user_id",
                sa.Integer(),
                sa.ForeignKey("employee_profiles.user_id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("name", sa.String(100), nullable=False),
            sa.UniqueConstraint(
                "employee_user_id",
                "name",
                name="uq_employee_skill",
            ),
        )
    skill_indexes = {
        index["name"] for index in _inspector().get_indexes("employee_skills")
    }
    if "ix_employee_skills_employee_user_id" not in skill_indexes:
        op.create_index(
            "ix_employee_skills_employee_user_id",
            "employee_skills",
            ["employee_user_id"],
        )

    tables = set(_inspector().get_table_names())
    if "employee_education" not in tables:
        op.create_table(
            "employee_education",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "employee_user_id",
                sa.Integer(),
                sa.ForeignKey("employee_profiles.user_id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("institution", sa.String(150), nullable=False),
            sa.Column("qualification", sa.String(100), nullable=False),
            sa.Column("field_of_study", sa.String(100), nullable=True),
            sa.Column("start_year", sa.Integer(), nullable=False),
            sa.Column("end_year", sa.Integer(), nullable=True),
        )
    education_indexes = {
        index["name"] for index in _inspector().get_indexes("employee_education")
    }
    if "ix_employee_education_employee_user_id" not in education_indexes:
        op.create_index(
            "ix_employee_education_employee_user_id",
            "employee_education",
            ["employee_user_id"],
        )


def downgrade() -> None:
    tables = set(_inspector().get_table_names())
    if "employee_education" in tables:
        op.drop_table("employee_education")
    if "employee_skills" in tables:
        op.drop_table("employee_skills")
    if "employee_profiles" in tables:
        op.drop_table("employee_profiles")

    if "users" in set(_inspector().get_table_names()):
        constraints = {
            constraint["name"]
            for constraint in _inspector().get_check_constraints("users")
        }
        columns = {column["name"] for column in _inspector().get_columns("users")}
        if "ck_users_role" in constraints or "role" in columns:
            with op.batch_alter_table("users") as batch_op:
                if "ck_users_role" in constraints:
                    batch_op.drop_constraint("ck_users_role", type_="check")
                if "role" in columns:
                    batch_op.drop_column("role")
