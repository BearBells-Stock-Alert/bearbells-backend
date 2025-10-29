from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from . import database, models, auth
import requests, os
from dotenv import load_dotenv
from urllib.parse import urlencode

# Load environment variables
load_dotenv()

router = APIRouter(prefix="/api/users", tags=["Users"])

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")


@router.get("/google-auth")
def google_auth(code: str, db: Session = Depends(database.get_db)):
    """
    Exchange Google auth code for tokens, fetch user info,
    store in DB if new, and redirect to frontend with JWT token.
    """

    # 1. Exchange code for access token
    token_url = "https://oauth2.googleapis.com/token"
    token_data = {
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code"
    }

    token_res = requests.post(token_url, data=token_data)
    if not token_res.ok:
        print(token_res.text)  # log Google's error
        error_params = urlencode({
            "error": "google_auth_failed",
            "message": "Failed to get token from Google"
        })
        return RedirectResponse(url=f"{FRONTEND_URL}/login?{error_params}")

    tokens = token_res.json()
    access_token = tokens.get("access_token")

    # 2. Fetch user info
    user_info_res = requests.get(
        "https://www.googleapis.com/oauth2/v2/userinfo",
        headers={"Authorization": f"Bearer {access_token}"}
    )
    if not user_info_res.ok:
        error_params = urlencode({
            "error": "user_info_failed",
            "message": "Failed to fetch user info"
        })
        return RedirectResponse(url=f"{FRONTEND_URL}/login?{error_params}")

    user_info = user_info_res.json()
    email = user_info.get("email")
    name = user_info.get("name")
    google_id = user_info.get("id")

    # 3. Check if user exists, else create
    user = db.query(models.User).filter(models.User.email == email).first()
    if not user:
        user = models.User(google_id=google_id, email=email, name=name)
        db.add(user)
        db.commit()
        db.refresh(user)

    # 4. Generate JWT token
    token = auth.create_access_token({"sub": str(user.id), "email": user.email})

    # 5. Redirect to frontend with token + user info
    success_params = urlencode({
        "token": token,
        "user_id": user.id,
        "email": user.email,
        "name": user.name
    })
    return RedirectResponse(url=f"{FRONTEND_URL}/auth/callback?{success_params}")


@router.get("/login-url")
def get_google_login_url():
    """
    Returns the Google OAuth login URL.
    """
    base_url = "https://accounts.google.com/o/oauth2/v2/auth"
    scope = "email profile"
    response_type = "code"
    prompt = "consent"
    login_url = (
        f"{base_url}?client_id={GOOGLE_CLIENT_ID}"
        f"&redirect_uri={GOOGLE_REDIRECT_URI}"
        f"&response_type={response_type}"
        f"&scope={scope}"
        f"&access_type=offline"
        f"&prompt={prompt}"
    )
    return {"login_url": login_url}


@router.get("/me")
def get_me(current_user: models.User = Depends(auth.get_current_user)):
    """
    Get details of the currently logged-in user.
    """
    return {
        "id": current_user.id,
        "email": current_user.email,
        "name": current_user.name,
        "google_id": current_user.google_id
    }
