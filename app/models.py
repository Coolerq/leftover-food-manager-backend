# in models.py
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, Float, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from .database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)

    role = Column(String, default="user")
    is_approved = Column(Boolean, default=False)

    # ✅ NEW: status column
    status = Column(String, default="pending")  # pending/approved/rejected

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    foods = relationship("Food", back_populates="created_by_user", cascade="all,delete")
    donations = relationship("Donation", back_populates="created_by_user", cascade="all,delete")

    # ✅ NEW: requests relationship
    requests = relationship("FoodRequest", back_populates="requested_by_user", cascade="all,delete")


class Food(Base):
    __tablename__ = "foods"
    id = Column(Integer, primary_key=True, index=True)

    name = Column(String, nullable=False)
    quantity = Column(String, nullable=False)

    # ✅ NEW fields for NGO pickup/donation logistics
    pickup_address = Column(String, nullable=True)
    contact_number = Column(String, nullable=True)
    preferred_pickup_time = Column(String, nullable=True)  # e.g. "6:30 PM"
    food_type = Column(String, nullable=True)              # Veg / Non-Veg
    serves_people = Column(Integer, nullable=True)
    delivery_available = Column(Boolean, default=False)

    status = Column(String, default="pending")
    expiry = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by_user = relationship("User", back_populates="foods")

    # ✅ requests relationship
    requests = relationship("FoodRequest", back_populates="food", cascade="all,delete")


class Donation(Base):
    __tablename__ = "donations"
    id = Column(Integer, primary_key=True, index=True)
    donor_name = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    message = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by_user = relationship("User", back_populates="donations")


# ✅ NEW TABLE
class FoodRequest(Base):
    __tablename__ = "requests"

    id = Column(Integer, primary_key=True, index=True)

    food_id = Column(Integer, ForeignKey("foods.id"), nullable=False)
    requested_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    quantity = Column(String, nullable=False)     # e.g. "2 plates"
    status = Column(String, default="pending")    # pending/approved/rejected

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    food = relationship("Food", back_populates="requests")
    requested_by_user = relationship("User", back_populates="requests")