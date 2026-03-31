import random
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import resend
import firebase_admin
from firebase_admin import credentials, firestore

# Initialize Firebase
cred = credentials.Certificate("firebase-key.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

app = FastAPI()

# Allow frontend to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For development only, restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RESEND_API_KEY = "re_NYGEzokB_MrvCKR7xDNWFjraeAeJ1VwkX"  
resend.api_key = RESEND_API_KEY

# In-memory storage for OTPs (in production, use Redis or database)
otp_storage = {}


# Request Models
class LoginRequest(BaseModel):
    email: str
    password: str


class VerifyRequest(BaseModel):
    email: str
    otp_code: str


# Root endpoint
@app.get("/")
async def root():
    return {
        "status": "Server is running",
        "documentation": "Visit http://127.0.0.1:8000/docs to test the API"
    }


# Login endpoint
@app.post("/login")
async def login(request: LoginRequest):
    # Search for user in Firebase by email and password
    users_ref = db.collection("users")
    query = users_ref.where("email", "==", request.email).where("password", "==", request.password).get()
    
    users = list(query)
    
    if not users:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Generate 6-digit OTP
    otp = str(random.randint(100000, 999999))
    otp_storage[request.email] = otp
    
    # Send OTP via Resend
    try:
        resend.Emails.send({
            "from": "onboarding@resend.dev",
            "to": request.email,
            "subject": "Your Login OTP",
            "html": f"<strong>Hello, your login OTP is: {otp}</strong><p>This code expires in 5 minutes.</p>"
        })
        print(f"OTP sent to {request.email}: {otp}")
    except Exception as e:
        print(f"Error sending email: {e}")
        print(f"DEBUG OTP for {request.email}: {otp}")
    
    return {"message": "User found. OTP sent to your email (Check console if email fails)."}


# Verify OTP endpoint
@app.post("/verify-otp")
async def verify_otp(request: VerifyRequest):
    stored_otp = otp_storage.get(request.email)
    
    if stored_otp and stored_otp == request.otp_code:
        del otp_storage[request.email]
        return {"message": "Login Successful!", "status": "success"}
    
    raise HTTPException(status_code=400, detail="Invalid or expired OTP")