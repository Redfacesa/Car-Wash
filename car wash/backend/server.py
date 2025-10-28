from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import datetime, timedelta
from bson import ObjectId
import jwt
import bcrypt

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")
security = HTTPBearer()

# ===================== MODELS =====================

class UserRegister(BaseModel):
    email: EmailStr
    password: str
    name: str
    phone: str
    role: str  # "customer" or "washer"
    bio: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    phone: str
    role: str
    profile_image: Optional[str] = None
    rating: Optional[float] = None
    total_jobs: Optional[int] = 0
    verification_status: Optional[str] = "pending"
    bio: Optional[str] = None
    created_at: datetime

class ServiceResponse(BaseModel):
    id: str
    name: str
    description: str
    base_price: float
    duration_minutes: int
    vehicle_type_multipliers: dict

class BookingCreate(BaseModel):
    service_id: str
    vehicle_type: str
    vehicle_make: str
    vehicle_model: str
    vehicle_color: str
    location_address: str
    location_latitude: float
    location_longitude: float
    scheduled_time: datetime
    before_image: Optional[str] = None

class BookingUpdate(BaseModel):
    status: Optional[str] = None
    after_image: Optional[str] = None

class BookingResponse(BaseModel):
    id: str
    customer_id: str
    customer_name: str
    washer_id: Optional[str] = None
    washer_name: Optional[str] = None
    service_id: str
    service_name: str
    vehicle_type: str
    vehicle_make: str
    vehicle_model: str
    vehicle_color: str
    location_address: str
    location_latitude: float
    location_longitude: float
    status: str
    scheduled_time: datetime
    price: float
    before_image: Optional[str] = None
    after_image: Optional[str] = None
    payment_status: str
    created_at: datetime
    completed_at: Optional[datetime] = None

class ReviewCreate(BaseModel):
    booking_id: str
    rating: int
    comment: str

class ReviewResponse(BaseModel):
    id: str
    booking_id: str
    customer_id: str
    customer_name: str
    washer_id: str
    rating: int
    comment: str
    created_at: datetime

class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    bio: Optional[str] = None
    profile_image: Optional[str] = None

# ===================== HELPER FUNCTIONS =====================

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        
        user = await db.users.find_one({"_id": ObjectId(user_id)})
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")

# ===================== AUTH ROUTES =====================

@api_router.post("/auth/register")
async def register(user_data: UserRegister):
    # Check if user exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create user
    user_dict = {
        "email": user_data.email,
        "password_hash": hash_password(user_data.password),
        "name": user_data.name,
        "phone": user_data.phone,
        "role": user_data.role,
        "profile_image": None,
        "created_at": datetime.utcnow()
    }
    
    if user_data.role == "washer":
        user_dict.update({
            "rating": 0.0,
            "total_jobs": 0,
            "verification_status": "pending",
            "bio": user_data.bio or ""
        })
    
    result = await db.users.insert_one(user_dict)
    user_id = str(result.inserted_id)
    
    # Create token
    token = create_access_token({"sub": user_id, "role": user_data.role})
    
    return {
        "token": token,
        "user": {
            "id": user_id,
            "email": user_data.email,
            "name": user_data.name,
            "role": user_data.role
        }
    }

@api_router.post("/auth/login")
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user or not verify_password(credentials.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    user_id = str(user["_id"])
    token = create_access_token({"sub": user_id, "role": user["role"]})
    
    return {
        "token": token,
        "user": {
            "id": user_id,
            "email": user["email"],
            "name": user["name"],
            "role": user["role"]
        }
    }

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(
        id=str(current_user["_id"]),
        email=current_user["email"],
        name=current_user["name"],
        phone=current_user["phone"],
        role=current_user["role"],
        profile_image=current_user.get("profile_image"),
        rating=current_user.get("rating"),
        total_jobs=current_user.get("total_jobs", 0),
        verification_status=current_user.get("verification_status"),
        bio=current_user.get("bio"),
        created_at=current_user["created_at"]
    )

# ===================== SERVICES ROUTES =====================

@api_router.get("/services", response_model=List[ServiceResponse])
async def get_services():
    services = await db.services.find().to_list(100)
    
    # If no services, create default ones
    if not services:
        default_services = [
            {
                "name": "Exterior Wash",
                "description": "Basic exterior wash with soap and rinse",
                "base_price": 80.0,
                "duration_minutes": 30,
                "vehicle_type_multipliers": {
                    "hatchback": 1.0,
                    "sedan": 1.2,
                    "suv": 1.5,
                    "bakkie": 1.4
                }
            },
            {
                "name": "Full Service",
                "description": "Exterior wash + interior vacuum and wipe down",
                "base_price": 150.0,
                "duration_minutes": 60,
                "vehicle_type_multipliers": {
                    "hatchback": 1.0,
                    "sedan": 1.2,
                    "suv": 1.5,
                    "bakkie": 1.4
                }
            },
            {
                "name": "Deep Clean",
                "description": "Full service + interior shampoo and polish",
                "base_price": 250.0,
                "duration_minutes": 90,
                "vehicle_type_multipliers": {
                    "hatchback": 1.0,
                    "sedan": 1.2,
                    "suv": 1.5,
                    "bakkie": 1.4
                }
            },
            {
                "name": "Premium Wax",
                "description": "Deep clean + wax and tire shine",
                "base_price": 350.0,
                "duration_minutes": 120,
                "vehicle_type_multipliers": {
                    "hatchback": 1.0,
                    "sedan": 1.2,
                    "suv": 1.5,
                    "bakkie": 1.4
                }
            }
        ]
        await db.services.insert_many(default_services)
        services = await db.services.find().to_list(100)
    
    return [
        ServiceResponse(
            id=str(service["_id"]),
            name=service["name"],
            description=service["description"],
            base_price=service["base_price"],
            duration_minutes=service["duration_minutes"],
            vehicle_type_multipliers=service["vehicle_type_multipliers"]
        )
        for service in services
    ]

# ===================== BOOKINGS ROUTES =====================

@api_router.post("/bookings", response_model=BookingResponse)
async def create_booking(booking_data: BookingCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "customer":
        raise HTTPException(status_code=403, detail="Only customers can create bookings")
    
    # Get service
    service = await db.services.find_one({"_id": ObjectId(booking_data.service_id)})
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    # Calculate price
    base_price = service["base_price"]
    multiplier = service["vehicle_type_multipliers"].get(booking_data.vehicle_type, 1.0)
    final_price = base_price * multiplier
    
    # Create booking
    booking_dict = {
        "customer_id": current_user["_id"],
        "customer_name": current_user["name"],
        "washer_id": None,
        "washer_name": None,
        "service_id": ObjectId(booking_data.service_id),
        "service_name": service["name"],
        "vehicle_type": booking_data.vehicle_type,
        "vehicle_make": booking_data.vehicle_make,
        "vehicle_model": booking_data.vehicle_model,
        "vehicle_color": booking_data.vehicle_color,
        "location_address": booking_data.location_address,
        "location_latitude": booking_data.location_latitude,
        "location_longitude": booking_data.location_longitude,
        "status": "pending",
        "scheduled_time": booking_data.scheduled_time,
        "price": final_price,
        "before_image": booking_data.before_image,
        "after_image": None,
        "payment_status": "pending",
        "created_at": datetime.utcnow(),
        "completed_at": None
    }
    
    result = await db.bookings.insert_one(booking_dict)
    booking_dict["_id"] = result.inserted_id
    
    return BookingResponse(
        id=str(booking_dict["_id"]),
        customer_id=str(booking_dict["customer_id"]),
        customer_name=booking_dict["customer_name"],
        washer_id=None,
        washer_name=None,
        service_id=str(booking_dict["service_id"]),
        service_name=booking_dict["service_name"],
        vehicle_type=booking_dict["vehicle_type"],
        vehicle_make=booking_dict["vehicle_make"],
        vehicle_model=booking_dict["vehicle_model"],
        vehicle_color=booking_dict["vehicle_color"],
        location_address=booking_dict["location_address"],
        location_latitude=booking_dict["location_latitude"],
        location_longitude=booking_dict["location_longitude"],
        status=booking_dict["status"],
        scheduled_time=booking_dict["scheduled_time"],
        price=booking_dict["price"],
        before_image=booking_dict["before_image"],
        after_image=None,
        payment_status=booking_dict["payment_status"],
        created_at=booking_dict["created_at"],
        completed_at=None
    )

@api_router.get("/bookings/my-bookings", response_model=List[BookingResponse])
async def get_my_bookings(current_user: dict = Depends(get_current_user)):
    query = {}
    if current_user["role"] == "customer":
        query["customer_id"] = current_user["_id"]
    elif current_user["role"] == "washer":
        query["washer_id"] = current_user["_id"]
    
    bookings = await db.bookings.find(query).sort("created_at", -1).to_list(100)
    
    return [
        BookingResponse(
            id=str(booking["_id"]),
            customer_id=str(booking["customer_id"]),
            customer_name=booking["customer_name"],
            washer_id=str(booking["washer_id"]) if booking.get("washer_id") else None,
            washer_name=booking.get("washer_name"),
            service_id=str(booking["service_id"]),
            service_name=booking["service_name"],
            vehicle_type=booking["vehicle_type"],
            vehicle_make=booking["vehicle_make"],
            vehicle_model=booking["vehicle_model"],
            vehicle_color=booking["vehicle_color"],
            location_address=booking["location_address"],
            location_latitude=booking["location_latitude"],
            location_longitude=booking["location_longitude"],
            status=booking["status"],
            scheduled_time=booking["scheduled_time"],
            price=booking["price"],
            before_image=booking.get("before_image"),
            after_image=booking.get("after_image"),
            payment_status=booking["payment_status"],
            created_at=booking["created_at"],
            completed_at=booking.get("completed_at")
        )
        for booking in bookings
    ]

@api_router.get("/bookings/available", response_model=List[BookingResponse])
async def get_available_bookings(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "washer":
        raise HTTPException(status_code=403, detail="Only washers can view available bookings")
    
    bookings = await db.bookings.find({"status": "pending"}).sort("created_at", -1).to_list(100)
    
    return [
        BookingResponse(
            id=str(booking["_id"]),
            customer_id=str(booking["customer_id"]),
            customer_name=booking["customer_name"],
            washer_id=None,
            washer_name=None,
            service_id=str(booking["service_id"]),
            service_name=booking["service_name"],
            vehicle_type=booking["vehicle_type"],
            vehicle_make=booking["vehicle_make"],
            vehicle_model=booking["vehicle_model"],
            vehicle_color=booking["vehicle_color"],
            location_address=booking["location_address"],
            location_latitude=booking["location_latitude"],
            location_longitude=booking["location_longitude"],
            status=booking["status"],
            scheduled_time=booking["scheduled_time"],
            price=booking["price"],
            before_image=booking.get("before_image"),
            after_image=None,
            payment_status=booking["payment_status"],
            created_at=booking["created_at"],
            completed_at=None
        )
        for booking in bookings
    ]

@api_router.get("/bookings/{booking_id}", response_model=BookingResponse)
async def get_booking(booking_id: str, current_user: dict = Depends(get_current_user)):
    booking = await db.bookings.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    # Check access
    if current_user["role"] == "customer" and str(booking["customer_id"]) != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")
    if current_user["role"] == "washer" and booking.get("washer_id") and str(booking["washer_id"]) != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")
    
    return BookingResponse(
        id=str(booking["_id"]),
        customer_id=str(booking["customer_id"]),
        customer_name=booking["customer_name"],
        washer_id=str(booking["washer_id"]) if booking.get("washer_id") else None,
        washer_name=booking.get("washer_name"),
        service_id=str(booking["service_id"]),
        service_name=booking["service_name"],
        vehicle_type=booking["vehicle_type"],
        vehicle_make=booking["vehicle_make"],
        vehicle_model=booking["vehicle_model"],
        vehicle_color=booking["vehicle_color"],
        location_address=booking["location_address"],
        location_latitude=booking["location_latitude"],
        location_longitude=booking["location_longitude"],
        status=booking["status"],
        scheduled_time=booking["scheduled_time"],
        price=booking["price"],
        before_image=booking.get("before_image"),
        after_image=booking.get("after_image"),
        payment_status=booking["payment_status"],
        created_at=booking["created_at"],
        completed_at=booking.get("completed_at")
    )

@api_router.put("/bookings/{booking_id}/accept")
async def accept_booking(booking_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "washer":
        raise HTTPException(status_code=403, detail="Only washers can accept bookings")
    
    booking = await db.bookings.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    if booking["status"] != "pending":
        raise HTTPException(status_code=400, detail="Booking is not available")
    
    await db.bookings.update_one(
        {"_id": ObjectId(booking_id)},
        {"$set": {
            "washer_id": current_user["_id"],
            "washer_name": current_user["name"],
            "status": "accepted"
        }}
    )
    
    return {"message": "Booking accepted successfully"}

@api_router.put("/bookings/{booking_id}/start")
async def start_booking(booking_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "washer":
        raise HTTPException(status_code=403, detail="Only washers can start bookings")
    
    booking = await db.bookings.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    if str(booking.get("washer_id")) != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Not your booking")
    
    if booking["status"] != "accepted":
        raise HTTPException(status_code=400, detail="Booking must be accepted first")
    
    await db.bookings.update_one(
        {"_id": ObjectId(booking_id)},
        {"$set": {"status": "in_progress"}}
    )
    
    return {"message": "Booking started successfully"}

@api_router.put("/bookings/{booking_id}/complete")
async def complete_booking(booking_id: str, update_data: BookingUpdate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "washer":
        raise HTTPException(status_code=403, detail="Only washers can complete bookings")
    
    booking = await db.bookings.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    if str(booking.get("washer_id")) != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Not your booking")
    
    if booking["status"] != "in_progress":
        raise HTTPException(status_code=400, detail="Booking must be in progress")
    
    await db.bookings.update_one(
        {"_id": ObjectId(booking_id)},
        {"$set": {
            "status": "completed",
            "after_image": update_data.after_image,
            "payment_status": "completed",
            "completed_at": datetime.utcnow()
        }}
    )
    
    # Update washer stats
    await db.users.update_one(
        {"_id": current_user["_id"]},
        {"$inc": {"total_jobs": 1}}
    )
    
    return {"message": "Booking completed successfully"}

@api_router.put("/bookings/{booking_id}/cancel")
async def cancel_booking(booking_id: str, current_user: dict = Depends(get_current_user)):
    booking = await db.bookings.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    # Only customer can cancel
    if current_user["role"] != "customer" or str(booking["customer_id"]) != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")
    
    if booking["status"] in ["completed", "cancelled"]:
        raise HTTPException(status_code=400, detail="Cannot cancel this booking")
    
    await db.bookings.update_one(
        {"_id": ObjectId(booking_id)},
        {"$set": {"status": "cancelled"}}
    )
    
    return {"message": "Booking cancelled successfully"}

# ===================== REVIEWS ROUTES =====================

@api_router.post("/reviews", response_model=ReviewResponse)
async def create_review(review_data: ReviewCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "customer":
        raise HTTPException(status_code=403, detail="Only customers can create reviews")
    
    # Check booking exists and is completed
    booking = await db.bookings.find_one({"_id": ObjectId(review_data.booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    if str(booking["customer_id"]) != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Not your booking")
    
    if booking["status"] != "completed":
        raise HTTPException(status_code=400, detail="Booking must be completed")
    
    # Check if review already exists
    existing_review = await db.reviews.find_one({"booking_id": ObjectId(review_data.booking_id)})
    if existing_review:
        raise HTTPException(status_code=400, detail="Review already exists for this booking")
    
    # Create review
    review_dict = {
        "booking_id": ObjectId(review_data.booking_id),
        "customer_id": current_user["_id"],
        "customer_name": current_user["name"],
        "washer_id": booking["washer_id"],
        "rating": review_data.rating,
        "comment": review_data.comment,
        "created_at": datetime.utcnow()
    }
    
    result = await db.reviews.insert_one(review_dict)
    
    # Update washer rating
    washer_reviews = await db.reviews.find({"washer_id": booking["washer_id"]}).to_list(1000)
    avg_rating = sum(r["rating"] for r in washer_reviews) / len(washer_reviews)
    await db.users.update_one(
        {"_id": booking["washer_id"]},
        {"$set": {"rating": round(avg_rating, 2)}}
    )
    
    review_dict["_id"] = result.inserted_id
    
    return ReviewResponse(
        id=str(review_dict["_id"]),
        booking_id=str(review_dict["booking_id"]),
        customer_id=str(review_dict["customer_id"]),
        customer_name=review_dict["customer_name"],
        washer_id=str(review_dict["washer_id"]),
        rating=review_dict["rating"],
        comment=review_dict["comment"],
        created_at=review_dict["created_at"]
    )

@api_router.get("/reviews/washer/{washer_id}", response_model=List[ReviewResponse])
async def get_washer_reviews(washer_id: str):
    reviews = await db.reviews.find({"washer_id": ObjectId(washer_id)}).sort("created_at", -1).to_list(100)
    
    return [
        ReviewResponse(
            id=str(review["_id"]),
            booking_id=str(review["booking_id"]),
            customer_id=str(review["customer_id"]),
            customer_name=review["customer_name"],
            washer_id=str(review["washer_id"]),
            rating=review["rating"],
            comment=review["comment"],
            created_at=review["created_at"]
        )
        for review in reviews
    ]

# ===================== PROFILE ROUTES =====================

@api_router.get("/users/{user_id}", response_model=UserResponse)
async def get_user_profile(user_id: str):
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return UserResponse(
        id=str(user["_id"]),
        email=user["email"],
        name=user["name"],
        phone=user["phone"],
        role=user["role"],
        profile_image=user.get("profile_image"),
        rating=user.get("rating"),
        total_jobs=user.get("total_jobs", 0),
        verification_status=user.get("verification_status"),
        bio=user.get("bio"),
        created_at=user["created_at"]
    )

@api_router.put("/users/profile")
async def update_profile(profile_data: ProfileUpdate, current_user: dict = Depends(get_current_user)):
    update_dict = {}
    if profile_data.name:
        update_dict["name"] = profile_data.name
    if profile_data.phone:
        update_dict["phone"] = profile_data.phone
    if profile_data.bio:
        update_dict["bio"] = profile_data.bio
    if profile_data.profile_image:
        update_dict["profile_image"] = profile_data.profile_image
    
    if update_dict:
        await db.users.update_one(
            {"_id": current_user["_id"]},
            {"$set": update_dict}
        )
    
    return {"message": "Profile updated successfully"}

# ===================== EARNINGS ROUTES (WASHER) =====================

@api_router.get("/earnings")
async def get_earnings(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "washer":
        raise HTTPException(status_code=403, detail="Only washers can view earnings")
    
    # Get completed bookings
    completed_bookings = await db.bookings.find({
        "washer_id": current_user["_id"],
        "status": "completed"
    }).to_list(1000)
    
    total_earnings = sum(booking["price"] for booking in completed_bookings)
    total_jobs = len(completed_bookings)
    
    # Calculate this week's earnings
    from datetime import timedelta
    week_ago = datetime.utcnow() - timedelta(days=7)
    week_bookings = [b for b in completed_bookings if b["completed_at"] and b["completed_at"] > week_ago]
    week_earnings = sum(booking["price"] for booking in week_bookings)
    
    return {
        "total_earnings": total_earnings,
        "total_jobs": total_jobs,
        "week_earnings": week_earnings,
        "week_jobs": len(week_bookings),
        "average_per_job": total_earnings / total_jobs if total_jobs > 0 else 0
    }

# Include router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
