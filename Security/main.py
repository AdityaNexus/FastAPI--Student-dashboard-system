from typing import Annotated

from fastapi import Depends, FastAPI , HTTPException
from fastapi.security import OAuth2PasswordBearer , OAuth2PasswordRequestForm
from pydantic import BaseModel

fake_users_db = {
    "johndoe": {
        "username": "johndoe",
        "full_name": "John Doe",
        "email": "johndoe@example.com",
        "hashed_password": "fakehashedsecret",
        "disabled": False,
    },
    "alice": {
        "username": "alice",
        "full_name": "Alice Wonderson",
        "email": "alice@example.com",
        "hashed_password": "fakehashedsecret2",
        "disabled": True,
    },
}

app = FastAPI()

def fake_hash_passsword(password:str):
    return "fakehashed" + password



oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")




class User(BaseModel):
    username: str
    email: str | None = None
    full_name: str | None = None
    disabled: bool | None = None

class UserInDB(User):
    hashed_password: str


def get_user(db , username:str):
    if username in db:
        user_dict = db[username]
        return UserInDB(**user_dict)


def fake_decode_token(token):
    # This doesn't provide any security at all
    # Check the next version
    user = get_user(fake_users_db, token)
    return user






def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]):
    user = fake_decode_token(token)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user

def get_current_active_user(
        current_user : Annotated[User , Depends(get_current_user)],
):
    if current_user.disabled:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user

@app.post("/token")
def login(form_data: Annotated[OAuth2PasswordRequestForm,Depends()]): #OAuth2PasswordRequestForm is a class that provides a way to handle form data for OAuth2 password flow. It is used to extract the username and password from the request body when a user attempts to log in.
    user_dict = fake_users_db.get(form_data.username)
    if not user_dict:
        raise  HTTPException(status_code = 404 , detail = "Incorrect username or password")
    user = UserInDB(**user_dict)
    hashed_password =  fake_hash_passsword(form_data.password)
    if not hashed_password == user.hashed_password:
        raise HTTPException(status_code=404, detail="Incorrect username or password")
    return {"access_token": user.username, "token_type": "bearer"}

    
@app.get("/users/me")
async def read_users_me(current_user: Annotated[User, Depends(get_current_active_user)]):
    return current_user