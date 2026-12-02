from datetime import UTC, datetime, timedelta
from typing import Annotated , Iterator 
import os
import jwt
from fastapi import Depends, FastAPI, HTTPException, status 
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt.exceptions import InvalidTokenError 
from sqlalchemy.exc import IntegrityError
from pwdlib import PasswordHash
from pydantic import BaseModel , EmailStr, ConfigDict , Field
from contextlib import asynccontextmanager
from sqlalchemy import or_
from dotenv import load_dotenv
load_dotenv()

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

# database setup
from sqlalchemy import Boolean , String , create_engine , select
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    sessionmaker,
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

class UserRecord(Base):
    __tablename__ = "users"

    id : Mapped[int] = mapped_column(primary_key=True, index=True)
    username : Mapped[str] = mapped_column(String(50), unique=True, index=True , nullable=False)
    email: Mapped[str | None] = mapped_column(
        String(254), unique=True, nullable=True
    )
    full_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(512), nullable=False)
    disabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


    
def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


DatabaseSession = Annotated[Session, Depends(get_db)]

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title="My App", lifespan=lifespan)

class UserCreate(BaseModel):
    username: str = Field(
        min_length = 3 , 
        max_length = 50 ,
        pattern = r"^[A-Za-z0-9_.-]+$",
        description = "The username must be between 3 and 50 characters long and can only contain letters, numbers, underscores, dots, and hyphens."
    )

    email: EmailStr | None = None
    full_name: str | None = Field(None  , max_length=100)
    password: str = Field(... , min_length=8 , max_length=128)


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr | None = None
    full_name: str | None = None
    disabled: bool





class TokenData(BaseModel):
    user_id: int




class Token(BaseModel):
    access_token: str
    token_type: str


password_hasher = PasswordHash.recommended()

DUMMY_HASH = password_hasher.hash("dummy")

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
        verify_password("dummy" , DUMMY_HASH)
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
        current_user : Annotated[User , Depends(get_current_user)],
)->UserRecord:
    if current_user.disabled:
        raise HTTPException(status_code=403, detail="Inactive user")
    return current_user


@app.post("/register",response_model = User,status_code = status.HTTP_201_CREATED)
def register_user(user_data : UserCreate , db : DatabaseSession)->User:
    username = user_data.username.casefold()
    email = str(user_data.email).casefold() if user_data.email else None
    duplicate_conditions = [UserRecord.username == username]
    if email is not None:
        duplicate_conditions.append(UserRecord.email == email)

    existing_user = db.scalar(select(UserRecord).where(or_(*duplicate_conditions)))
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already registered",
        )

    user = UserRecord(
        username=username,
        email=email,
        full_name=user_data.full_name,
        hashed_password=get_password_hash(user_data.password),
        disabled=False,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register user",
        ) 
    db.refresh(user)
    return user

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
    current_user: Annotated[User, Depends(get_current_active_user)],
)->User:
    return current_user

@app.get("/users/me/items/")
def read_own_items(
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    return [{"item_id": "Foo", "owner": current_user.username}]