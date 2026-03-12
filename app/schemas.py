from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime, date


# ---------- AUTH ----------
class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = "user"  # optional (user/admin)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    is_approved: bool
    status: str  # pending/approved/rejected

    class Config:
        from_attributes = True


# ---------- FOOD ----------
class FoodCreate(BaseModel):
    name: str
    quantity: str
    added_by: EmailStr

    # existing
    expiry: Optional[date] = None

    # ✅ NEW fields
    pickup_address: str
    contact_number: str
    preferred_pickup_time: str
    food_type: str               # Veg / Non-Veg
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

    # ✅ NEW fields
    pickup_address: Optional[str] = None
    contact_number: Optional[str] = None
    preferred_pickup_time: Optional[str] = None
    food_type: Optional[str] = None
    serves_people: Optional[int] = None
    delivery_available: Optional[bool] = None

    class Config:
        from_attributes = True
# ---------- DONATION ----------
class DonationCreate(BaseModel):
    donor_name: str
    amount: float
    message: Optional[str] = None
    created_by: EmailStr  # email of logged-in user


class DonationOut(BaseModel):
    id: int
    donor_name: str
    amount: float
    message: Optional[str] = None
    created_at: Optional[datetime] = None
    created_by: Optional[int] = None

    class Config:
        from_attributes = True


# ---------- REQUESTS (NEW) ----------
class RequestCreate(BaseModel):
    food_id: int
    quantity: str
    requested_by: EmailStr  # email of logged-in user


class RequestOut(BaseModel):
    id: int
    food_id: int
    requested_by: int
    quantity: str
    status: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ---------- ANALYTICS ----------
class AnalyticsOut(BaseModel):
    total_users: int
    approved_users: int
    pending_users: int

    total_foods: int
    approved_foods: int
    pending_foods: int

    total_donations: int
    total_donation_amount: float