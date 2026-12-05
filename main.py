from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import create_engine, ForeignKey
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker, Session,
)

# ---------- Database setup ----------
engine = create_engine("sqlite:///./shop.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class CategoryDB(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    products: Mapped[list["ProductDB"]] = relationship(back_populates="category")


class ProductDB(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    price: Mapped[float]
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    category: Mapped["CategoryDB"] = relationship(back_populates="products")


class UserDB(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)


class OrderDB(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int]
    total_price: Mapped[float]


Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------- Input / output models ----------
class CategoryIn(BaseModel):
    name: str = Field(min_length=2)


class CategoryOut(CategoryIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class ProductIn(BaseModel):
    name: str = Field(min_length=2)
    price: float = Field(gt=0)
    category_id: int


class ProductOut(ProductIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class UserIn(BaseModel):
    name: str = Field(min_length=2)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserOut(UserIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class OrderIn(BaseModel):
    user_id: int
    product_id: int
    quantity: int = Field(gt=0, le=100)


class OrderOut(OrderIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    total_price: float


app = FastAPI()


# ---------- Categories ----------
@app.get("/categories", response_model=list[CategoryOut])
def get_categories(db: Session = Depends(get_db)):
    return db.query(CategoryDB).all()


@app.get("/categories/{category_id}", response_model=CategoryOut)
def get_category(category_id: int, db: Session = Depends(get_db)):
    category = db.get(CategoryDB, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


@app.post("/categories", response_model=CategoryOut, status_code=201)
def add_category(data: CategoryIn, db: Session = Depends(get_db)):
    category = CategoryDB(name=data.name)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@app.put("/categories/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, data: CategoryIn, db: Session = Depends(get_db)):
    category = get_category(category_id, db)
    category.name = data.name
    db.commit()
    db.refresh(category)
    return category


@app.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    category = get_category(category_id, db)
    if category.products:
        raise HTTPException(status_code=400, detail="Category still has products")
    db.delete(category)
    db.commit()


# ---------- Products ----------
@app.get("/products", response_model=list[ProductOut])
def get_products(db: Session = Depends(get_db)):
    return db.query(ProductDB).all()


@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(ProductDB, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.post("/products", response_model=ProductOut, status_code=201)
def add_product(data: ProductIn, db: Session = Depends(get_db)):
    get_category(data.category_id, db)  # gives 404 if the category does not exist
    product = ProductDB(**data.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@app.put("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: int, data: ProductIn, db: Session = Depends(get_db)):
    product = get_product(product_id, db)
    get_category(data.category_id, db)
    product.name = data.name
    product.price = data.price
    product.category_id = data.category_id
    db.commit()
    db.refresh(product)
    return product


@app.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = get_product(product_id, db)
    db.delete(product)
    db.commit()


# ---------- Users ----------
@app.get("/users", response_model=list[UserOut])
def get_users(db: Session = Depends(get_db)):
    return db.query(UserDB).all()


@app.get("/users/{user_id}", response_model=UserOut)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(UserDB, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.post("/users", response_model=UserOut, status_code=201)
def add_user(data: UserIn, db: Session = Depends(get_db)):
    if db.query(UserDB).filter(UserDB.email == data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = UserDB(name=data.name, email=data.email)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.put("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserIn, db: Session = Depends(get_db)):
    user = get_user(user_id, db)
    user.name = data.name
    user.email = data.email
    db.commit()
    db.refresh(user)
    return user


@app.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    user = get_user(user_id, db)
    db.delete(user)
    db.commit()

# ---------- Orders ----------
@app.post("/orders", response_model=OrderOut, status_code=201)
def add_order(data: OrderIn, db: Session = Depends(get_db)):
    get_user(data.user_id, db)
    product = get_product(data.product_id, db)
    order = OrderDB(
        user_id=data.user_id,
        product_id=data.product_id,
        quantity=data.quantity,
        total_price=round(product.price * data.quantity, 2),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@app.get("/orders", response_model=list[OrderOut])
def get_orders(user_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(OrderDB)
    if user_id is not None:
        query = query.filter(OrderDB.user_id == user_id)
    return query.all()


@app.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.get(OrderDB, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@app.delete("/orders/{order_id}", status_code=204)
def delete_order(order_id: int, db: Session = Depends(get_db)):
    order = get_order(order_id, db)
    db.delete(order)
    db.commit()
