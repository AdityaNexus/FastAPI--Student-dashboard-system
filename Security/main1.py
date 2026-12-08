from datetime import UTC, date, datetime, timedelta
from typing import Annotated , Iterator ,Literal
import os
from pathlib import Path
import jwt
from fastapi import Depends, FastAPI, HTTPException, status 
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt.exceptions import InvalidTokenError 
from sqlalchemy.exc import IntegrityError
from pwdlib import PasswordHash
from pydantic import (
    BaseModel,
    EmailStr,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
    func,
    or_,
    select,
)
from dotenv import load_dotenv
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

# to get a string like this run:
# openssl rand -hex 32

SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY environment variable is not set")

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not set")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass


class UserRecord(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('employee', 'admin', 'ceo')",
            name="ck_users_role",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(
        String(50), unique=True, index=True, nullable=False
    )
    email: Mapped[str | None] = mapped_column(
        String(254), unique=True, nullable=True
    )
    full_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(512), nullable=False)
    disabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="employee", nullable=False)

    profile: Mapped["EmployeeProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
    )


class EmployeeProfile(Base):
    __tablename__ = "employee_profiles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    job_title: Mapped[str] = mapped_column(String(100), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    work_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    manager_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("employee_profiles.user_id", ondelete="SET NULL"),
        nullable=True,
    )
    work_location: Mapped[str] = mapped_column(String(100), nullable=False)

    user: Mapped[UserRecord] = relationship(back_populates="profile")
    skills: Mapped[list["EmployeeSkill"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
    )
    education: Mapped[list["EmployeeEducation"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
    )


class EmployeeSkill(Base):
    __tablename__ = "employee_skills"
    __table_args__ = (
        UniqueConstraint("employee_user_id", "name", name="uq_employee_skill"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_user_id: Mapped[int] = mapped_column(
        ForeignKey("employee_profiles.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    profile: Mapped[EmployeeProfile] = relationship(back_populates="skills")


class EmployeeEducation(Base):
    __tablename__ = "employee_education"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_user_id: Mapped[int] = mapped_column(
        ForeignKey("employee_profiles.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    institution: Mapped[str] = mapped_column(String(150), nullable=False)
    qualification: Mapped[str] = mapped_column(String(100), nullable=False)
    field_of_study: Mapped[str | None] = mapped_column(String(100), nullable=True)
    start_year: Mapped[int] = mapped_column(Integer, nullable=False)
    end_year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    profile: Mapped[EmployeeProfile] = relationship(back_populates="education")



class PublicAccount(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr | None
    full_name: str | None
    role: Literal["employee", "admin", "ceo"]
    disabled: bool

class EmployeeProfileInput(BaseModel):
    job_title: str = Field(min_length=1, max_length=100)
    department: str = Field(min_length=1, max_length=100)
    work_phone: str | None = Field(default=None, max_length=30)
    start_date: date
    manager_user_id: int | None = None
    work_location: str = Field(min_length=1, max_length=100)

    @field_validator("job_title", "department", "work_location", mode="before")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("Field must not be blank")
        return value

    @field_validator("work_phone", mode="before")
    @classmethod
    def normalize_work_phone(cls, value: str | None) -> str | None:
        return value.strip() or None if isinstance(value, str) else value


class EmployeeProfileUpdate(BaseModel):
    company_email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    job_title: str | None = Field(default=None, min_length=1, max_length=100)
    department: str | None = Field(default=None, min_length=1, max_length=100)
    work_phone: str | None = Field(default=None, max_length=30)
    start_date: date | None = None
    manager_user_id: int | None = None
    work_location: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "EmployeeProfileUpdate":
        required_fields = {
            "company_email",
            "full_name",
            "job_title",
            "department",
            "start_date",
            "work_location",
        }
        for field in required_fields & self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self

    @field_validator("full_name", "job_title", "department", "work_location", mode="before")
    @classmethod
    def strip_update_text(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("Field must not be blank")
        return value

    @field_validator("work_phone", mode="before")
    @classmethod
    def normalize_work_phone(cls, value: str | None) -> str | None:
        return value.strip() or None if isinstance(value, str) else value

class EmployeeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(
        min_length=3,
        max_length=50,
        pattern=r"^[A-Za-z0-9_.-]+$",
    )
    company_email: EmailStr
    full_name: str = Field(min_length=1, max_length=100)
    temporary_password: str = Field(min_length=12, max_length=128)
    profile: EmployeeProfileInput

class EmployeeProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: PublicAccount
    job_title: str
    department: str
    work_phone: str | None
    start_date: date
    manager_user_id: int | None
    work_location: str

class SkillInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name", mode="before")
    @classmethod
    def strip_skill_name(cls, value: str) -> str:
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("Skill name must not be blank")
        return value


class SkillOut(SkillInput):
    model_config = ConfigDict(from_attributes=True)
    id: int


class EducationInput(BaseModel):
    institution: str = Field(min_length=1, max_length=150)
    qualification: str = Field(min_length=1, max_length=100)
    field_of_study: str | None = Field(default=None, max_length=100)
    start_year: int = Field(ge=1950, le=2100)
    end_year: int | None = Field(default=None, ge=1950, le=2100)


class EducationOut(EducationInput):
    model_config = ConfigDict(from_attributes=True)
    id: int

def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


DatabaseSession = Annotated[Session, Depends(get_db)]
app = FastAPI(title="Thakur Company Employee Portal")
STATIC_DIR = Path(__file__).parent / "static"

app.mount(
    "/portal-assets",
    StaticFiles(directory=STATIC_DIR),
    name="portal-assets",
)


@app.get("/", include_in_schema=False)
def employee_portal() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


class TokenData(BaseModel):
    user_id: int




class Token(BaseModel):
    access_token: str
    token_type: str


password_hasher = PasswordHash.recommended()

DUMMY_HASH = password_hasher.hash("dummy-password-used-for-timing")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


def verify_password(plain_password, hashed_password):
    return password_hasher.verify(plain_password, hashed_password)

def get_password_hash(password):
    return password_hasher.hash(password)

def get_user(db : Session , username : str):
    return db.scalar(select(UserRecord).where(UserRecord.username == username))
    

def authenticate_user(
        db : Session,
        username : str,
        password : str,
)-> UserRecord | None:
    user = get_user(db , username)
    if not user :
        verify_password(password, DUMMY_HASH)
        return None

    if not verify_password(password , user.hashed_password):
        return None 

    return user



def create_access_token(
        data : dict[str,str],
        expires : timedelta | None = None,
)->str:
    to_encode : dict[str,str | datetime] = data.copy()
    duration = expires if expires is not None else timedelta(minutes=15)
    to_encode["exp"] = datetime.now(UTC) + duration
    return jwt.encode(to_encode , SECRET_KEY , algorithm=ALGORITHM)


def get_current_user(token : Annotated[str , Depends(oauth2_scheme)],db : DatabaseSession)->UserRecord:

    credential_expectations = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token , SECRET_KEY , algorithms = [ALGORITHM])
        subject = payload.get("sub")

        if not isinstance(subject ,str):
            raise credential_expectations

        token_data = TokenData(user_id = int(subject))
    except (InvalidTokenError , ValueError):
        raise credential_expectations

    user = db.get(UserRecord , token_data.user_id)

    if not user:
        raise credential_expectations

    return user




def get_current_active_user(
        current_user : Annotated[UserRecord , Depends(get_current_user)],
)->UserRecord:
    if current_user.disabled:
        raise HTTPException(status_code=403, detail="Inactive user")
    return current_user

def require_roles(*allowed_roles: str):
    def check_role(
        current_user: Annotated[
            UserRecord,
            Depends(get_current_active_user),
        ],
    ) -> UserRecord:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions",
            )
        return current_user

    return check_role

CurrentUser = Annotated[UserRecord, Depends(get_current_active_user)]
EmployeeUser = Annotated[UserRecord, Depends(require_roles("employee"))]
AdminUser = Annotated[UserRecord, Depends(require_roles("admin"))]
CEOUser = Annotated[UserRecord, Depends(require_roles("ceo"))]


def validate_manager(db: Session, manager_user_id: int | None) -> None:
    if manager_user_id is None:
        return
    manager = db.get(UserRecord, manager_user_id)
    if (
        manager is None
        or manager.disabled
        or manager.role != "employee"
        or db.get(EmployeeProfile, manager_user_id) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Manager must be an active employee with a profile",
        )


def get_employee_profile_or_404(db: Session, user_id: int) -> EmployeeProfile:
    account = db.get(UserRecord, user_id)
    profile = db.get(EmployeeProfile, user_id)
    if account is None or account.role != "employee" or profile is None:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    return profile


@app.post(
    "/admin/employees",
    response_model=EmployeeProfileOut,
    status_code=status.HTTP_201_CREATED,
)
def create_employee(
    employee_data: EmployeeCreate,
    _admin: AdminUser,
    db: DatabaseSession,
) -> EmployeeProfile:
    username = employee_data.username.casefold()
    email = str(employee_data.company_email).casefold()

    duplicate = db.scalar(
        select(UserRecord).where(
            or_(
                UserRecord.username == username,
                UserRecord.email == email,
            )
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or company email already exists",
        )

    validate_manager(db, employee_data.profile.manager_user_id)

    account = UserRecord(
        username=username,
        email=email,
        full_name=employee_data.full_name,
        hashed_password=get_password_hash(employee_data.temporary_password),
        disabled=False,
        role="employee",  # Never take this from the request.
    )
    db.add(account)

    try:
        db.flush()  # Assign account.id before creating its profile.
        profile = EmployeeProfile(
            user_id=account.id,
            **employee_data.profile.model_dump(),
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or company email already exists",
        )

    return profile


@app.get("/employees/me", response_model=EmployeeProfileOut)
def read_my_profile(
    current_user: EmployeeUser,
    db: DatabaseSession,
) -> EmployeeProfile:
    profile = db.get(EmployeeProfile, current_user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    return profile


@app.get("/admin/employees", response_model=list[EmployeeProfileOut])
def list_employees(
    _admin: AdminUser,
    db: DatabaseSession,
) -> list[EmployeeProfile]:
    return list(
        db.scalars(
            select(EmployeeProfile)
            .join(UserRecord, UserRecord.id == EmployeeProfile.user_id)
            .where(UserRecord.role == "employee")
            .order_by(EmployeeProfile.user_id)
        ).all()
    )


@app.get("/admin/accounts/unprofiled", response_model=list[PublicAccount])
def list_unprofiled_employee_accounts(
    _admin: AdminUser,
    db: DatabaseSession,
) -> list[UserRecord]:
    return list(
        db.scalars(
            select(UserRecord)
            .outerjoin(EmployeeProfile)
            .where(
                UserRecord.role == "employee",
                EmployeeProfile.user_id.is_(None),
            )
            .order_by(UserRecord.id)
        ).all()
    )


@app.post(
    "/admin/employees/{user_id}/profile",
    response_model=EmployeeProfileOut,
    status_code=status.HTTP_201_CREATED,
)
def create_profile_for_existing_employee(
    user_id: int,
    profile_data: EmployeeProfileInput,
    _admin: AdminUser,
    db: DatabaseSession,
) -> EmployeeProfile:
    account = db.get(UserRecord, user_id)
    if account is None or account.role != "employee":
        raise HTTPException(status_code=404, detail="Employee account not found")
    if db.get(EmployeeProfile, user_id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee profile already exists",
        )

    validate_manager(db, profile_data.manager_user_id)
    profile = EmployeeProfile(user_id=user_id, **profile_data.model_dump())
    db.add(profile)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee profile creation conflicts with existing data",
        )
    db.refresh(profile)
    return profile


@app.patch(
    "/admin/employees/{user_id}",
    response_model=EmployeeProfileOut,
)
def update_employee_profile(
    user_id: int,
    changes: EmployeeProfileUpdate,
    _admin: AdminUser,
    db: DatabaseSession,
) -> EmployeeProfile:
    profile = get_employee_profile_or_404(db, user_id)
    account = profile.user

    updates = changes.model_dump(exclude_unset=True)
    if "manager_user_id" in updates:
        if updates["manager_user_id"] == user_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="An employee cannot be their own manager",
            )
        validate_manager(db, updates["manager_user_id"])

    if "company_email" in updates:
        new_email = str(updates.pop("company_email")).casefold()
        duplicate_email = db.scalar(
            select(UserRecord).where(
                UserRecord.email == new_email,
                UserRecord.id != user_id,
            )
        )
        if duplicate_email is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Company email is already in use",
            )
        account.email = new_email

    if "full_name" in updates:
        account.full_name = updates.pop("full_name")

    for field, value in updates.items():
        setattr(profile, field, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee update conflicts with existing data",
        )
    db.refresh(profile)
    return profile


@app.post("/admin/employees/{user_id}/disable", status_code=204)
def disable_employee(
    user_id: int,
    _admin: AdminUser,
    db: DatabaseSession,
) -> None:
    account = db.get(UserRecord, user_id)
    if account is None or account.role != "employee":
        raise HTTPException(status_code=404, detail="Employee not found")

    account.disabled = True
    db.commit()


@app.get("/employees/me/skills", response_model=list[SkillOut])
def read_my_skills(
    current_user: EmployeeUser,
    db: DatabaseSession,
) -> list[EmployeeSkill]:
    return list(
        db.scalars(
            select(EmployeeSkill)
            .where(EmployeeSkill.employee_user_id == current_user.id)
            .order_by(EmployeeSkill.name)
        ).all()
    )


@app.post(
    "/employees/me/skills",
    response_model=SkillOut,
    status_code=status.HTTP_201_CREATED,
)
def add_my_skill(
    skill_data: SkillInput,
    current_user: EmployeeUser,
    db: DatabaseSession,
) -> EmployeeSkill:
    if db.get(EmployeeProfile, current_user.id) is None:
        raise HTTPException(status_code=404, detail="Employee profile not found")

    skill = EmployeeSkill(
        employee_user_id=current_user.id,
        name=skill_data.name.strip(),
    )
    db.add(skill)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This skill is already listed",
        )
    db.refresh(skill)
    return skill


@app.get(
    "/employees/me/education",
    response_model=list[EducationOut],
)
def read_my_education(
    current_user: EmployeeUser,
    db: DatabaseSession,
) -> list[EmployeeEducation]:
    return list(
        db.scalars(
            select(EmployeeEducation)
            .where(EmployeeEducation.employee_user_id == current_user.id)
            .order_by(EmployeeEducation.start_year.desc())
        ).all()
    )


@app.post(
    "/employees/me/education",
    response_model=EducationOut,
    status_code=status.HTTP_201_CREATED,
)
def add_my_education(
    education_data: EducationInput,
    current_user: EmployeeUser,
    db: DatabaseSession,
) -> EmployeeEducation:
    if db.get(EmployeeProfile, current_user.id) is None:
        raise HTTPException(status_code=404, detail="Employee profile not found")

    if (
        education_data.end_year is not None
        and education_data.end_year < education_data.start_year
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_year must be on or after start_year",
        )

    education = EmployeeEducation(
        employee_user_id=current_user.id,
        **education_data.model_dump(),
    )
    db.add(education)
    db.commit()
    db.refresh(education)
    return education


@app.get("/ceo/dashboard")
def ceo_dashboard(
    _ceo: CEOUser,
    db: DatabaseSession,
) -> dict:
    active_headcount = db.scalar(
        select(func.count(UserRecord.id)).where(
            UserRecord.role == "employee",
            UserRecord.disabled.is_(False),
        )
    )

    department_counts = db.execute(
        select(
            EmployeeProfile.department,
            func.count(EmployeeProfile.user_id),
        )
        .join(UserRecord, UserRecord.id == EmployeeProfile.user_id)
        .where(
            UserRecord.role == "employee",
            UserRecord.disabled.is_(False),
        )
        .group_by(EmployeeProfile.department)
        .order_by(EmployeeProfile.department)
    ).all()

    return {
        "active_headcount": active_headcount or 0,
        "employees_by_department": [
            {"department": department, "count": count}
            for department, count in department_counts
        ],
    }

@app.post("/login",response_model = Token)
def login(
    form_data : Annotated[OAuth2PasswordRequestForm,Depends()],
    db : DatabaseSession,
)->Token:
    username = form_data.username.casefold()
    user = authenticate_user(db , username , form_data.password)
    if user is None or user.disabled:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    acess_token = create_access_token(data = {"sub" : str(user.id)} , expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    return Token(access_token = acess_token , token_type = "bearer")


@app.get("/users/me/")
def read_users_me(
    current_user: CurrentUser,
) -> PublicAccount:
    return current_user

@app.get("/users/me/items/")
def read_own_items(
    current_user: CurrentUser,
):
    return [{"item_id": "Foo", "owner": current_user.username}]