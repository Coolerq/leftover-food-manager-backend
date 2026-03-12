from __future__ import annotations

from datetime import datetime, timedelta, date
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel, EmailStr
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Date,
    Float,
    ForeignKey,
    text
)
from sqlalchemy.orm import sessionmaker, declarative_base, Session, relationship

from passlib.context import CryptContext
from jose import jwt

# =========================
# CONFIG
# =========================
DATABASE_URL = "sqlite:///./app.db"

SECRET_KEY = "CHANGE_ME_TO_A_RANDOM_LONG_SECRET"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 1 day

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# =========================
# DATABASE MODELS
# =========================
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)

    role = Column(String, default="user")
    is_approved = Column(Boolean, default=False)
    status = Column(String, default="pending")  # pending/approved/rejected

    created_at = Column(DateTime, default=datetime.utcnow)

    foods = relationship("Food", back_populates="creator")
    donations = relationship("Donation", back_populates="creator")
    requests = relationship("Request", back_populates="requester")


class Food(Base):
    __tablename__ = "foods"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    quantity = Column(String, nullable=False)

    status = Column(String, default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)

    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    expiry = Column(Date, nullable=True)

    pickup_address = Column(String, nullable=True)
    contact_number = Column(String, nullable=True)
    preferred_pickup_time = Column(String, nullable=True)
    food_type = Column(String, nullable=True)
    serves_people = Column(Integer, nullable=True)
    delivery_available = Column(Boolean, default=False)

    creator = relationship("User", back_populates="foods")
    requests = relationship("Request", back_populates="food")


class Donation(Base):
    __tablename__ = "donations"

    id = Column(Integer, primary_key=True, index=True)
    donor_name = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    message = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    creator = relationship("User", back_populates="donations")


class Request(Base):
    __tablename__ = "requests"

    id = Column(Integer, primary_key=True, index=True)
    food_id = Column(Integer, ForeignKey("foods.id"), nullable=False)
    requested_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    quantity = Column(String, nullable=False)
    status = Column(String, default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)

    food = relationship("Food", back_populates="requests")
    requester = relationship("User", back_populates="requests")


# =========================
# Pydantic Schemas
# =========================
class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: int
    name: str
    email: EmailStr


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    is_approved: bool
    status: str

    class Config:
        from_attributes = True


class StatusOut(BaseModel):
    email: EmailStr
    is_approved: bool
    status: str


class FoodCreate(BaseModel):
    name: str
    quantity: str
    added_by: EmailStr
    expiry: Optional[date] = None
    expiry_date: Optional[date] = None  # alias Flutter also sends

    pickup_address: str
    contact_number: str
    preferred_pickup_time: str
    food_type: str
    serves_people: int
    delivery_available: bool


class FoodOut(BaseModel):
    id: int
    name: str
    quantity: str
    status: str
    created_at: Optional[datetime] = None
    created_by: Optional[int] = None
    expiry: Optional[date] = None

    pickup_address: Optional[str] = None
    contact_number: Optional[str] = None
    preferred_pickup_time: Optional[str] = None
    food_type: Optional[str] = None
    serves_people: Optional[int] = None
    delivery_available: Optional[bool] = None

    class Config:
        from_attributes = True


class DonationCreate(BaseModel):
    donor_name: str
    amount: float
    message: Optional[str] = None
    created_by: EmailStr


class DonationOut(BaseModel):
    id: int
    donor_name: str
    amount: float
    message: Optional[str] = None
    created_at: Optional[datetime] = None
    created_by: Optional[int] = None

    class Config:
        from_attributes = True


class RequestCreate(BaseModel):
    food_id: int
    quantity: str
    requested_by: EmailStr


class RequestOut(BaseModel):
    id: int
    food_id: int
    requested_by: int
    quantity: str
    status: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AnalyticsOut(BaseModel):
    total_users: int
    approved_users: int
    pending_users: int

    total_foods: int
    approved_foods: int
    pending_foods: int

    total_donations: int
    total_donation_amount: float


# NEW: per-user analytics schema
class MyFoodItem(BaseModel):
    id: int
    name: str
    quantity: str
    status: str
    expiry: Optional[str] = None
    days_left: Optional[int] = None

    class Config:
        from_attributes = True


class MyAnalyticsOut(BaseModel):
    total_foods: int
    approved_foods: int
    pending_foods: int
    rejected_foods: int

    approved_list: List[dict]
    pending_list: List[dict]
    expiring_soon_list: List[dict]
    expired_list: List[dict]


# NEW: recipe schema
class RecipeOut(BaseModel):
    id: int
    title: str
    desc: str

    class Config:
        from_attributes = True


# =========================
# UTILS
# =========================
def create_access_token(data: dict, expires_minutes: int = ACCESS_TOKEN_EXPIRE_MINUTES) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=expires_minutes)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _food_to_dict(f: Food) -> dict:
    expiry_str = f.expiry.isoformat() if f.expiry else None
    days_left = None
    if f.expiry:
        today = date.today()
        days_left = (f.expiry - today).days
    return {
        "id": f.id,
        "name": f.name,
        "quantity": f.quantity,
        "status": f.status,
        "expiry": expiry_str,
        "days_left": days_left,
        "food_type": f.food_type,
        "serves_people": f.serves_people,
        "delivery_available": f.delivery_available,
        "pickup_address": f.pickup_address,
        "contact_number": f.contact_number,
        "preferred_pickup_time": f.preferred_pickup_time,
    }


# =========================
# APP
# =========================
app = FastAPI(title="Leftover Food Manager API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)


# =========================
# SEED
# =========================
def seed_admin(db: Session):
    admin_email = "admin@gmail.com"
    exists = db.query(User).filter(User.email == admin_email).first()
    if exists:
        return
    admin = User(
        name="Admin",
        email=admin_email,
        password_hash=hash_password("Admin@123"),
        role="admin",
        is_approved=True,
        status="approved",
    )
    db.add(admin)
    db.commit()


def seed_recipes(db: Session):
    """Seed default recipes if table is empty."""
    from sqlalchemy import text
    # We store recipes as a simple in-memory list since there's no Recipe model.
    # The /recipes endpoint returns a hardcoded+extensible list.
    pass


@app.on_event("startup")
def on_startup():
    db = SessionLocal()
    try:
        seed_admin(db)
    finally:
        db.close()


# =========================
# AUTH ROUTES
# =========================
@app.post("/auth/register", response_model=UserOut)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role="user",
        is_approved=False,
        status="pending",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/login", response_model=TokenOut)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if user.role == "user":
        if user.status != "approved" or not user.is_approved:
            raise HTTPException(
                status_code=403,
                detail=f"User not approved yet (status: {user.status})",
            )

    token = create_access_token({"user_id": user.id, "role": user.role})
    return TokenOut(
        access_token=token,
        role=user.role,
        user_id=user.id,
        name=user.name,
        email=user.email,
    )


# Dedicated admin login endpoint (called by AdminLoginScreen)
@app.post("/auth/admin-login", response_model=TokenOut)
def admin_login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Not an admin account")

    token = create_access_token({"user_id": user.id, "role": user.role})
    return TokenOut(
        access_token=token,
        role=user.role,
        user_id=user.id,
        name=user.name,
        email=user.email,
    )


@app.get("/auth/status", response_model=StatusOut)
def auth_status(email: EmailStr, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return StatusOut(email=user.email, is_approved=user.is_approved, status=user.status)


# =========================
# ADMIN: USERS
# =========================
@app.get("/admin/users", response_model=List[UserOut])
def admin_list_users(db: Session = Depends(get_db)):
    return db.query(User).order_by(User.id.desc()).all()


@app.get("/admin/pending-users", response_model=List[UserOut])
def admin_pending_users(db: Session = Depends(get_db)):
    return (
        db.query(User)
        .filter(User.role == "user", User.status == "pending")
        .order_by(User.id.desc())
        .all()
    )


# Primary endpoints (used by AdminDashboardScreen via AdminService)
@app.put("/admin/approve-user/{user_id}", response_model=UserOut)
def admin_approve_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == "admin":
        return user
    user.is_approved = True
    user.status = "approved"
    db.commit()
    db.refresh(user)
    return user


@app.put("/admin/reject-user/{user_id}", response_model=UserOut)
def admin_reject_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == "admin":
        return user
    user.is_approved = False
    user.status = "rejected"
    db.commit()
    db.refresh(user)
    return user


# Alias endpoints with /users/{id}/approve style (kept for compatibility)
@app.put("/admin/users/{user_id}/approve", response_model=UserOut)
def admin_approve_user_v2(user_id: int, db: Session = Depends(get_db)):
    return admin_approve_user(user_id=user_id, db=db)


@app.put("/admin/users/{user_id}/reject", response_model=UserOut)
def admin_reject_user_v2(user_id: int, db: Session = Depends(get_db)):
    return admin_reject_user(user_id=user_id, db=db)


# =========================
# FOODS
# =========================
@app.post("/foods", response_model=FoodOut)
def create_food(payload: FoodCreate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.added_by).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == "user" and not user.is_approved:
        raise HTTPException(status_code=403, detail="User not approved yet")

    # Accept both expiry and expiry_date field names from Flutter
    expiry_val = payload.expiry or payload.expiry_date

    food = Food(
        name=payload.name,
        quantity=payload.quantity,
        created_by=user.id,
        expiry=expiry_val,
        pickup_address=payload.pickup_address,
        contact_number=payload.contact_number,
        preferred_pickup_time=payload.preferred_pickup_time,
        food_type=payload.food_type,
        serves_people=payload.serves_people,
        delivery_available=payload.delivery_available,
        status="pending",
    )
    db.add(food)
    db.commit()
    db.refresh(food)
    return food


# Flutter food_service calls POST /add-food — alias to /foods
@app.post("/add-food", response_model=FoodOut)
def create_food_alias(payload: FoodCreate, db: Session = Depends(get_db)):
    return create_food(payload=payload, db=db)


@app.get("/foods", response_model=List[FoodOut])
def list_all_foods(db: Session = Depends(get_db)):
    return db.query(Food).order_by(Food.id.desc()).all()


@app.get("/foods/approved", response_model=List[FoodOut])
def list_approved_foods(db: Session = Depends(get_db)):
    return db.query(Food).filter(Food.status == "approved").order_by(Food.id.desc()).all()


# =========================
# ADMIN: FOODS
# =========================
@app.get("/admin/foods", response_model=List[FoodOut])
def admin_list_foods(db: Session = Depends(get_db)):
    """All foods for admin panel — used by AdminFoodsScreen via AdminService."""
    return db.query(Food).order_by(Food.id.desc()).all()


# Primary endpoints used by AdminService / food_service
@app.put("/admin/foods/{food_id}/approve", response_model=FoodOut)
def admin_approve_food(food_id: int, db: Session = Depends(get_db)):
    food = db.query(Food).filter(Food.id == food_id).first()
    if not food:
        raise HTTPException(status_code=404, detail="Food not found")
    food.status = "approved"
    db.commit()
    db.refresh(food)
    return food


@app.put("/admin/foods/{food_id}/reject", response_model=FoodOut)
def admin_reject_food(food_id: int, db: Session = Depends(get_db)):
    food = db.query(Food).filter(Food.id == food_id).first()
    if not food:
        raise HTTPException(status_code=404, detail="Food not found")
    food.status = "rejected"
    db.commit()
    db.refresh(food)
    return food


# Alias paths that food_service.dart was calling
@app.put("/admin/approve-food/{food_id}", response_model=FoodOut)
def admin_approve_food_alias(food_id: int, db: Session = Depends(get_db)):
    return admin_approve_food(food_id=food_id, db=db)


@app.put("/admin/reject-food/{food_id}", response_model=FoodOut)
def admin_reject_food_alias(food_id: int, db: Session = Depends(get_db)):
    return admin_reject_food(food_id=food_id, db=db)


# =========================
# USER: MY FOODS
# =========================
@app.get("/my-foods", response_model=List[FoodOut])
def my_foods(email: EmailStr, db: Session = Depends(get_db)):
    """Returns all foods added by the given user email."""
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return (
        db.query(Food)
        .filter(Food.created_by == user.id)
        .order_by(Food.id.desc())
        .all()
    )


# =========================
# USER: MY ANALYTICS
# =========================
@app.get("/my-analytics")
def my_analytics(email: EmailStr, db: Session = Depends(get_db)):
    """Per-user analytics: food counts, expiry warnings, lists."""
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    foods = db.query(Food).filter(Food.created_by == user.id).all()

    today = date.today()

    approved_list = []
    pending_list = []
    expiring_soon_list = []
    expired_list = []

    approved_count = 0
    pending_count = 0
    rejected_count = 0

    for f in foods:
        item = _food_to_dict(f)

        if f.status == "approved":
            approved_count += 1
            approved_list.append(item)
        elif f.status == "pending":
            pending_count += 1
            pending_list.append(item)
        elif f.status == "rejected":
            rejected_count += 1

        if f.expiry:
            days = (f.expiry - today).days
            if days < 0:
                expired_list.append(item)
            elif days <= 2:
                expiring_soon_list.append(item)

    return {
        "total_foods": len(foods),
        "approved_foods": approved_count,
        "pending_foods": pending_count,
        "rejected_foods": rejected_count,
        "approved_list": approved_list,
        "pending_list": pending_list,
        "expiring_soon_list": expiring_soon_list,
        "expired_list": expired_list,
    }


# =========================
# REQUESTS
# =========================
@app.post("/requests", response_model=RequestOut)
def create_request(payload: RequestCreate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.requested_by).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == "user" and not user.is_approved:
        raise HTTPException(status_code=403, detail="User not approved yet")

    food = db.query(Food).filter(Food.id == payload.food_id).first()
    if not food:
        raise HTTPException(status_code=404, detail="Food not found")
    if food.status != "approved":
        raise HTTPException(status_code=400, detail="Food is not approved yet")

    req = Request(
        food_id=payload.food_id,
        requested_by=user.id,
        quantity=payload.quantity,
        status="pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@app.get("/requests", response_model=List[RequestOut])
def list_requests(db: Session = Depends(get_db)):
    return db.query(Request).order_by(Request.id.desc()).all()


# =========================
# ADMIN: REQUESTS
# =========================
@app.get("/admin/requests", response_model=List[RequestOut])
def admin_list_requests(db: Session = Depends(get_db)):
    """All requests for admin panel."""
    return db.query(Request).order_by(Request.id.desc()).all()


# Primary endpoints (used by AdminService)
@app.put("/admin/requests/{request_id}/approve", response_model=RequestOut)
def admin_approve_request(request_id: int, db: Session = Depends(get_db)):
    req = db.query(Request).filter(Request.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    req.status = "approved"
    db.commit()
    db.refresh(req)
    return req


@app.put("/admin/requests/{request_id}/reject", response_model=RequestOut)
def admin_reject_request(request_id: int, db: Session = Depends(get_db)):
    req = db.query(Request).filter(Request.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    req.status = "rejected"
    db.commit()
    db.refresh(req)
    return req


# Alias paths that AdminService was calling
@app.put("/admin/approve-request/{request_id}", response_model=RequestOut)
def admin_approve_request_alias(request_id: int, db: Session = Depends(get_db)):
    return admin_approve_request(request_id=request_id, db=db)


@app.put("/admin/reject-request/{request_id}", response_model=RequestOut)
def admin_reject_request_alias(request_id: int, db: Session = Depends(get_db)):
    return admin_reject_request(request_id=request_id, db=db)


# =========================
# DONATIONS
# =========================
@app.post("/donations", response_model=DonationOut)
def create_donation(payload: DonationCreate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.created_by).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    donation = Donation(
        donor_name=payload.donor_name,
        amount=payload.amount,
        message=payload.message,
        created_by=user.id,
    )
    db.add(donation)
    db.commit()
    db.refresh(donation)
    return donation


@app.get("/donations", response_model=List[DonationOut])
def list_donations(db: Session = Depends(get_db)):
    return db.query(Donation).order_by(Donation.id.desc()).all()


@app.get("/admin/donations", response_model=List[DonationOut])
def admin_list_donations(db: Session = Depends(get_db)):
    """All donations for admin panel."""
    return db.query(Donation).order_by(Donation.id.desc()).all()


@app.get("/my-donations", response_model=List[DonationOut])
def my_donations(email: EmailStr, db: Session = Depends(get_db)):
    """Donations made by a specific user."""
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return (
        db.query(Donation)
        .filter(Donation.created_by == user.id)
        .order_by(Donation.id.desc())
        .all()
    )


# =========================
# ANALYTICS (Admin global)
# =========================
@app.get("/analytics", response_model=AnalyticsOut)
def analytics(db: Session = Depends(get_db)):
    total_users = db.query(User).filter(User.role == "user").count()
    approved_users = db.query(User).filter(User.role == "user", User.status == "approved").count()
    pending_users = db.query(User).filter(User.role == "user", User.status == "pending").count()

    total_foods = db.query(Food).count()
    approved_foods = db.query(Food).filter(Food.status == "approved").count()
    pending_foods = db.query(Food).filter(Food.status == "pending").count()

    all_donations = db.query(Donation).all()
    total_donations = len(all_donations)
    total_donation_amount = float(sum(d.amount for d in all_donations)) if all_donations else 0.0

    return AnalyticsOut(
        total_users=total_users,
        approved_users=approved_users,
        pending_users=pending_users,
        total_foods=total_foods,
        approved_foods=approved_foods,
        pending_foods=pending_foods,
        total_donations=total_donations,
        total_donation_amount=total_donation_amount,
    )


# =========================
# RECIPES
# =========================
_RECIPES = [
    {"id": 1, "title": "Leftover Rice Fried Rice", "desc": "Use leftover rice with vegetables and soy sauce."},
    {"id": 2, "title": "Bread Upma", "desc": "Make tasty upma using leftover bread pieces."},
    {"id": 3, "title": "Roti Chips", "desc": "Cut leftover rotis and roast them with spices."},
    {"id": 4, "title": "Dal Soup", "desc": "Thin leftover dal with water and vegetables for a hearty soup."},
    {"id": 5, "title": "Vegetable Cutlets", "desc": "Mash leftover sabzi with boiled potato, shape and pan-fry."},
]


@app.get("/recipes")
def get_recipes():
    """Static recipe suggestions for reducing food waste."""
    return _RECIPES

# =============================================================
# NGO DATABASE  (Dharamshalas, Anath Ashrams, NGOs, Shelters)
# =============================================================

class NgoCreate(BaseModel):
    name: str
    type: str = "ngo"
    address: str
    city: str = "Mumbai"
    contact_name: str = ""
    contact_phone: str = ""
    email: str = ""
    capacity: str = ""
    timings: str = ""
    notes: str = ""
    is_active: int = 1
    lat: float = 0.0
    lon: float = 0.0


def _ensure_ngo_table(db: Session):
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS ngo_orgs (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            type          TEXT NOT NULL DEFAULT 'ngo',
            address       TEXT NOT NULL,
            city          TEXT NOT NULL DEFAULT 'Mumbai',
            contact_name  TEXT DEFAULT '',
            contact_phone TEXT DEFAULT '',
            email         TEXT DEFAULT '',
            capacity      TEXT DEFAULT '',
            timings       TEXT DEFAULT '',
            notes         TEXT DEFAULT '',
            is_active     INTEGER DEFAULT 1,
            lat           REAL    DEFAULT 0,
            lon           REAL    DEFAULT 0,
            created_at    TEXT DEFAULT (datetime('now'))
        )
    """))
    db.commit()
    count = db.execute(text("SELECT COUNT(*) FROM ngo_orgs")).scalar()
    if count == 0:
        seeds = [
            ("Shri Ram Dharamshala", "dharamshala",
             "Near Dadar Station, Dadar West", "Mumbai",
             "Ram Bhakt Sharma", "9820012345", "dharamshala.dadar@gmail.com",
             "80 meals/day", "6:00 AM - 10:00 PM",
             "Accepts cooked food and dry rations. No non-veg."),
            ("Mata Anand Bhawan Dharamshala", "dharamshala",
             "Matunga Road, Matunga East", "Mumbai",
             "Sita Devi", "9821098765", "",
             "50 meals/day", "7:00 AM - 9:00 PM",
             "Prefers packaged or freshly cooked meals only."),
            ("Bal Kalyan Anath Ashram", "anath_ashram",
             "Kurla East, Near Railway Colony", "Mumbai",
             "Mr. Dilip Patil", "9892345678", "balkalyan.ashram@gmail.com",
             "120 children", "All day",
             "Children aged 5-16. Requires nutritious meals, no spicy food."),
            ("Snehalaya Anath Ashram", "anath_ashram",
             "Jogeshwari West, SV Road", "Mumbai",
             "Sister Maria", "9867123456", "snehalaya@ngo.org",
             "60 children", "8:00 AM - 8:00 PM",
             "Accepts homemade and restaurant donations. Contact before visiting."),
            ("Robin Hood Army Mumbai", "ngo",
             "Bandra West, Linking Road Area", "Mumbai",
             "Volunteer Coordinator", "9987654321", "mumbai@robinhoodarmy.com",
             "500+ meals/week", "Weekends 6:00 PM - 9:00 PM",
             "Collects restaurant surplus on weekends and distributes directly."),
            ("Feeding India (Zomato Foundation)", "ngo",
             "Andheri East, MIDC", "Mumbai",
             "Program Manager", "1800-123-4567", "info@feedingindia.org",
             "1000+ meals/week", "9:00 AM - 6:00 PM",
             "Accepts bulk donations from restaurants and caterers only."),
            ("Asha Ek Hope Food Bank", "food_bank",
             "Chembur Colony, Chembur", "Mumbai",
             "Ashok Gupta", "9876543210", "ashafoodbank@gmail.com",
             "200 kg/week", "10:00 AM - 7:00 PM",
             "Dry rations and packaged food preferred. Cold storage available."),
            ("Mumbai Food Bank", "food_bank",
             "Lower Parel, Raghuvanshi Mills Compound", "Mumbai",
             "CEO Office", "9123456789", "info@mumbaifoodbank.org",
             "2000+ kg/month", "9:00 AM - 6:00 PM",
             "Accepts all food donations. Pickup available for bulk donors."),
            ("Apna Ghar Shelter Home", "shelter",
             "Dharavi, 90 Feet Road", "Mumbai",
             "Rajan More", "9765432109", "",
             "150 residents", "24 hours",
             "Homeless shelter. Needs regular meal donations, especially dinner."),
            ("Nirmala Niketan Shelter", "shelter",
             "Colaba, Arthur Bunder Road", "Mumbai",
             "Fr. Thomas", "9654321098", "nirmalaniketan@church.org",
             "80 residents", "7:00 AM - 10:00 PM",
             "Women and children shelter. Strict hygiene requirements."),
        ]
        for row in seeds:
            db.execute(text("""
                INSERT INTO ngo_orgs
                  (name,type,address,city,contact_name,contact_phone,
                   email,capacity,timings,notes)
                VALUES (:name,:type,:address,:city,:cn,:cp,:email,:cap,:tim,:notes)
            """), {"name": row[0], "type": row[1], "address": row[2],
                   "city": row[3], "cn": row[4], "cp": row[5],
                   "email": row[6], "cap": row[7], "tim": row[8], "notes": row[9]})
        db.commit()


@app.get("/ngos")
def list_ngos(db: Session = Depends(get_db)):
    _ensure_ngo_table(db)
    rows = db.execute(text(
        "SELECT id,name,type,address,city,contact_name,contact_phone,"
        "email,capacity,timings,notes,is_active,lat,lon FROM ngo_orgs ORDER BY name"
    )).fetchall()
    return [dict(r._mapping) for r in rows]


@app.post("/ngos", status_code=201)
def add_ngo(payload: NgoCreate, db: Session = Depends(get_db)):
    _ensure_ngo_table(db)
    db.execute(text("""
        INSERT INTO ngo_orgs
          (name,type,address,city,contact_name,contact_phone,
           email,capacity,timings,notes,is_active,lat,lon)
        VALUES (:name,:type,:address,:city,:contact_name,:contact_phone,
                :email,:capacity,:timings,:notes,:is_active,:lat,:lon)
    """), payload.dict())
    db.commit()
    return {"message": "NGO added"}


@app.put("/ngos/{ngo_id}")
def update_ngo(ngo_id: int, payload: NgoCreate, db: Session = Depends(get_db)):
    _ensure_ngo_table(db)
    db.execute(text("""
        UPDATE ngo_orgs SET name=:name, type=:type, address=:address,
          city=:city, contact_name=:contact_name, contact_phone=:contact_phone,
          email=:email, capacity=:capacity, timings=:timings,
          notes=:notes, is_active=:is_active, lat=:lat, lon=:lon
        WHERE id=:id
    """), {**payload.dict(), "id": ngo_id})
    db.commit()
    return {"message": "Updated"}


@app.delete("/ngos/{ngo_id}")
def delete_ngo(ngo_id: int, db: Session = Depends(get_db)):
    _ensure_ngo_table(db)
    db.execute(text("DELETE FROM ngo_orgs WHERE id=:id"), {"id": ngo_id})
    db.commit()
    return {"message": "Deleted"}


@app.get("/ngos/search")
def search_ngos(city: str = "", org_type: str = "", db: Session = Depends(get_db)):
    _ensure_ngo_table(db)
    query = "SELECT * FROM ngo_orgs WHERE is_active=1"
    params: dict = {}
    if city:
        query += " AND LOWER(city) LIKE :city"
        params["city"] = f"%{city.lower()}%"
    if org_type:
        query += " AND type=:type"
        params["type"] = org_type
    rows = db.execute(text(query + " ORDER BY name"), params).fetchall()
    return [dict(r._mapping) for r in rows]